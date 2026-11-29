#!/usr/bin/env python3
"""Read-only, bounded locators for AGS 3.6.3 XML projects and scripts."""
import argparse
import contextlib
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

CHARACTER_EVENTS = ('Look', 'Interact', 'Talk', 'UseInv', 'AnyClick', 'PickUp', 'Mode8', 'Mode9')
IDENTIFIER = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


def load_project(project):
    root = Path(project).resolve()
    agf = root / 'Game.agf'
    return root, agf, ET.parse(agf).getroot()


def scripts(root, room=None):
    # Only project-root scripts: never index book sources, assets or builds.
    if room is not None:
        for suffix in ('asc', 'ash'):
            path = root / f'room{room}.{suffix}'
            if path.is_file():
                yield path
        return
    for suffix in ('*.asc', '*.ash'):
        yield from sorted(root.glob(suffix))


def source_lines(path):
    return path.read_text(encoding='utf-8-sig', errors='replace').splitlines()


def report_matches(root, paths, term, limit=12, exact=False):
    pattern = re.compile(r'(?<![A-Za-z0-9_])' + re.escape(term) + r'(?![A-Za-z0-9_])') if exact else None
    count = 0
    for path in paths:
        if not path.is_file():
            continue
        for number, line in enumerate(source_lines(path), 1):
            if (pattern.search(line) if pattern else term.casefold() in line.casefold()):
                count += 1
                if count <= limit:
                    print(f'{path.relative_to(root)}:{number}: {line.strip()[:240]}')
    if count > limit:
        print(f'... {count - limit} more matches; narrow the query or increase --limit')
    if not count:
        print('No matches in the selected files.')
    return count


def find_line(path, fragment):
    for number, line in enumerate(source_lines(path), 1):
        if fragment in line:
            return number
    return '?'


def character(args, root, agf, tree):
    found = [c for c in tree.findall('./Game/Characters//Character') if c.findtext('ScriptName') == args.name]
    if len(found) != 1:
        raise ValueError(f'Expected one character named {args.name}; found {len(found)}')
    c = found[0]
    print(f'Character {args.name}: {c.findtext("RealName", "")} | starting room {c.findtext("StartingRoom", "?")} | Game.agf:{find_line(agf, "<ScriptName>" + args.name + "</ScriptName>")}')
    interactions = c.find('Interactions')
    if interactions is None:
        print('No character interactions found.'); return
    module = interactions.findtext('ScriptModule') or 'GlobalScript.asc'
    # Resolve only within the requested project.
    file = (root / module).resolve()
    if not file.is_relative_to(root):
        raise ValueError('Character script path is outside project')
    events = [(e.get('Index'), (e.text or '').strip()) for e in interactions.findall('Event') if (e.text or '').strip()]
    if not events:
        print('No registered handlers found.')
    for index, name in events:
        try:
            n = int(index)
            label = CHARACTER_EVENTS[n] if 0 <= n < len(CHARACTER_EVENTS) else 'unknown'
        except (TypeError, ValueError):
            label = 'unknown'
        print(f'  character event {index} ({label}): {name}')
        report_matches(root, [file], name, args.limit, exact=True)
    print('Bindings are static; confirm selected verb, dispatch and runtime conditions.')


def dialog(args, root, agf, tree):
    dialogs = [d for d in tree.findall('./Game/Dialogs//Dialog') if d.findtext('Name') == args.name]
    if len(dialogs) != 1:
        raise ValueError(f'Expected one dialog named {args.name}; found {len(dialogs)}')
    d = dialogs[0]
    print(f'Dialog {args.name}: Game.agf:{find_line(agf, "<Name>" + args.name + "</Name>")} | ID {d.findtext("ID", "?")}')
    options = d.findall('./DialogOptions/DialogOption')
    for option in options[:args.limit]:
        value = ' '.join((option.findtext('Text') or '').split())
        print(f'  option {option.findtext("ID", "?")}: {value[:160]}')
    if len(options) > args.limit:
        print(f'  ... {len(options) - args.limit} more options')
    print('References (may include declarations):')
    report_matches(root, list(scripts(root)), args.name, args.limit, exact=True)
    print('Inspect the dialog script and caller; DisplayOptions may handle choices outside the topic.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', default='.', help='AGS project directory')
    p.add_argument('--limit', type=int, default=8, help='maximum output matches per section (default 8)')
    p.add_argument('--json', action='store_true', help='emit bounded result lines as JSON')
    subs = p.add_subparsers(dest='command', required=True)
    for cmd, help_text in [('character', 'native character bindings'), ('dialog', 'dialog topic and references'), ('text', 'literal text in project scripts and Game.agf'), ('symbol', 'exact identifier in project scripts'), ('refs', 'exact identifier in project scripts')]:
        sub = subs.add_parser(cmd, help=help_text)
        sub.add_argument('name')
        if cmd in ('text', 'symbol', 'refs'):
            sub.add_argument('--room', type=int, help='restrict to roomN scripts (text also excludes Game.agf)')
    args = p.parse_args()
    if not 1 <= args.limit <= 100:
        p.error('--limit must be 1–100')
    try:
        root, agf, tree = load_project(args.project)
        if args.command in ('character', 'dialog', 'symbol', 'refs') and not IDENTIFIER.fullmatch(args.name):
            raise ValueError('Name must be an AGS identifier')
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            if args.command == 'character': character(args, root, agf, tree)
            elif args.command == 'dialog': dialog(args, root, agf, tree)
            else:
                files = list(scripts(root, args.room))
                if args.command == 'text' and args.room is None: files.append(agf)
                report_matches(root, files, args.name, args.limit, exact=args.command in ('symbol', 'refs'))
                print('Search covers project-root scripts' + (' and Game.agf.' if args.command == 'text' and args.room is None else '.') + ' Binary room resources and script modules elsewhere are not searched.')
        if args.json:
            print(json.dumps({'command': args.command, 'query': args.name, 'lines': capture.getvalue().splitlines()}, ensure_ascii=False))
        else:
            print(capture.getvalue(), end='')
    except (OSError, ET.ParseError, ValueError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
