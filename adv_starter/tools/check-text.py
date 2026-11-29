#!/usr/bin/env python3
"""Report likely UTF-8 decoded as Windows-1252 in design and translation files."""
import argparse
import re
import sys
from pathlib import Path

# Typical corrupted punctuation, accented letters and non-breaking spaces.
MOJIBAKE = re.compile(r"(?:\u00c3[\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc\u2013-\u201e\u2020-\u2022\u2026\u2030\u2039\u203a\u20ac\u2122]|\u00c2[\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc\u2013-\u201e\u2020-\u2022\u2026\u2030\u2039\u203a\u20ac\u2122]|\u00e2(?:\u20ac|\u0080|\u201e)|\u00f0\u0178)")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    files = sorted(set((args.project / 'design').rglob('*')) | set(args.project.rglob('*.trs')))
    issues = 0
    for path in files:
        if not path.is_file() or (path.suffix.lower() not in ('.md', '.json', '.txt', '.html', '.trs')):
            continue
        try:
            lines = path.read_text(encoding='utf-8-sig').splitlines()
        except UnicodeError as exc:
            print(f'{path}: invalid UTF-8: {exc}')
            issues += 1
            continue
        for number, line in enumerate(lines, 1):
            if MOJIBAKE.search(line):
                print(f'{path}:{number}: possible mojibake: {line[:160]}')
                issues += 1
    print(f'{issues} possible encoding issue(s).')
    return bool(issues)

if __name__ == '__main__':
    sys.exit(main())
