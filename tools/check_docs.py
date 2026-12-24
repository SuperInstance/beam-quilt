#!/usr/bin/env python3
"""Check the documents: in-repo links and #anchors resolve, code fences
close, and ```json blocks parse. Standard library only.

docs/proposed/ is raw conversation kept verbatim, so its JSON sketches
are not parsed (some carry comments and "..."); its links are checked.
External links are not fetched.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FENCE = re.compile(r"^\s*(```+|~~~+)\s*([\w-]*)")
LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


def split(text):
    """(prose, [(language, line, body)], line of an unclosed fence or None)."""
    prose, blocks, opened = [], [], None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if opened is None:
            if match:
                opened = (match.group(1), match.group(2), number, [])
            else:
                prose.append(line)
        elif (match and not match.group(2)
              and match.group(1).startswith(opened[0])):
            blocks.append((opened[1], opened[2], "\n".join(opened[3])))
            opened = None
        else:
            opened[3].append(line)
    return prose, blocks, opened[2] if opened else None


def anchors(path):
    """GitHub's heading slugs for one Markdown file."""
    seen, out = {}, set()
    for line in split(path.read_text(encoding="utf-8"))[0]:
        if not re.match(r"#{1,6}\s", line):
            continue
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line.lstrip("#").strip())
        slug = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        out.add(f"{slug}-{count}" if count else slug)
    return out


def main():
    problems, links, parsed = [], 0, 0
    files = sorted(p for p in ROOT.rglob("*.md") if ".git" not in p.parts)
    for path in files:
        name = path.relative_to(ROOT).as_posix()
        prose, blocks, unclosed = split(path.read_text(encoding="utf-8"))
        if unclosed:
            problems.append(f"{name}:{unclosed}: code fence never closed")
        for language, number, body in blocks:
            if language == "json" and not name.startswith("docs/proposed/"):
                parsed += 1
                try:
                    json.loads(body)
                except ValueError as error:
                    problems.append(f"{name}:{number}: bad JSON: {error}")
        text = re.sub(r"`[^`\n]*`", "", "\n".join(prose))
        for target in LINK.findall(text):
            if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I):
                continue
            links += 1
            file_part, _, anchor = target.partition("#")
            dest = (path.parent / file_part).resolve() if file_part else path
            if not dest.exists() or not dest.is_relative_to(ROOT):
                problems.append(f"{name}: broken link {target}")
            elif anchor and dest.suffix == ".md" and anchor not in anchors(dest):
                problems.append(f"{name}: no such heading {target}")
    for problem in problems:
        print(problem)
    print(f"{len(files)} files, {links} in-repo links, {parsed} JSON blocks, "
          f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
