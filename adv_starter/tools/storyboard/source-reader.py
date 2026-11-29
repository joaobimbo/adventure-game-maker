#!/usr/bin/env python3
"""Inspect a supplied book locally and retrieve stable text line references."""
import argparse
import re
import sys
from pathlib import Path

HEADING = re.compile(r'^\s*(?:(?:chapter|part|book)\s+(?:[ivxlcdm]+|\d+)(?:\s*[:.\-].*)?|[IVXLCDM]{1,8})\s*$', re.I)


def read_source(path):
    if path.suffix.lower() != '.txt':
        raise ValueError('This helper supports plain-text sources only. For PDFs, use the project PDF-reading workflow and cite pages.')
    return path.read_text(encoding='utf-8-sig').splitlines()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('inspect')
    search = commands.add_parser('search'); search.add_argument('phrase'); search.add_argument('--limit', type=int, default=10)
    excerpt = commands.add_parser('show'); excerpt.add_argument('--start', type=int, required=True); excerpt.add_argument('--end', type=int, required=True)
    args = parser.parse_args()
    try:
        lines = read_source(args.source)
        if args.command == 'inspect':
            print(f'{args.source.name}: {len(lines)} lines; UTF-8 text')
            headings = [(i, line.strip()) for i, line in enumerate(lines, 1) if HEADING.match(line)]
            for number, heading in headings[:100]:
                print(f'{number}: {heading}')
            print('Headings are heuristic. Read the complete work before designing; inspect encoding and completeness.')
        elif args.command == 'search':
            if not args.phrase:
                raise ValueError('Search phrase cannot be empty')
            matches = [(i, line.strip()) for i, line in enumerate(lines, 1) if args.phrase.casefold() in line.casefold()]
            for number, line in matches[:max(1, min(args.limit, 50))]:
                print(f'{number}: {line}')
            print(f'{len(matches)} matching lines; bounded output.')
        else:
            if args.start < 1 or args.end < args.start or args.end > len(lines) or args.end - args.start > 199:
                raise ValueError('Choose a valid inclusive line range of at most 200 lines.')
            for number in range(args.start, args.end + 1):
                print(f'{number}: {lines[number - 1]}')
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
