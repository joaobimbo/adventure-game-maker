#!/usr/bin/env python3
"""Keep the storyboard's living production overview current.

Production progress (`production_status`, `production_notes`) and file links
(`assets`) are separate from design approval (`status`); nothing here changes
an approval.

  python tools/storyboard/production.py placeholders --input design/storyboard.json --scope act-part-one [--dry-run]
      Add planned placeholders: the fitted game image for every art node with
      no available file, and the interaction spec and AGS room for every room.
  python tools/storyboard/production.py link --input design/storyboard.json --node bg-x --path assets/game/rooms/x.png [--label L] [--kind K]
      Mark a file available (it must exist). A planned placeholder with the
      same path, or the same kind and no path, is upgraded instead of duplicated.
  python tools/storyboard/production.py status --input design/storyboard.json --node room-x --set in_progress [--note "text"]
  python tools/storyboard/production.py check --input design/storyboard.json [--scope ID]
      Report available links whose files are missing, and counts by status.

Validate and render the review page afterwards (storyboard.py validate / render).
"""
import argparse
import json
import sys
from pathlib import Path

STATES = ('not_started', 'in_progress', 'blocked', 'complete')
CONTAINERS = ('story', 'act', 'chapter', 'section')


def walk(nodes, parent=None):
    for node in nodes:
        yield node, parent
        yield from walk(node.get('children', []), node)


def scoped(data, scope):
    if not scope:
        return list(walk(data['nodes']))
    found = {n['id']: n for n, _ in walk(data['nodes'])}
    missing = [s for s in scope if s not in found]
    if missing:
        raise SystemExit('Unknown --scope node: ' + ', '.join(missing))
    return [pair for s in scope for pair in walk([found[s]])]


def find(data, ident):
    for node, _ in walk(data['nodes']):
        if node['id'] == ident:
            return node
    raise SystemExit(f'No node {ident}')


def safe(path):
    return path and not path.startswith(('/', '\\')) and ':' not in path and '\\' not in path and all(p not in ('', '.', '..') for p in path.split('/'))


def available(asset):
    return asset.get('status', 'available') == 'available' and asset.get('path')


def delivered(asset):
    """Real art: available and not a stand-in (kind 'placeholder')."""
    return (available(asset) and asset.get('kind') != 'placeholder'
            and Path(asset['path']).suffix.lower() in ('.png', '.jpg', '.jpeg', '.gif', '.webp'))


def game_path(node):
    """Where tools/scale/fit-art.py writes the fitted file (as art-handoff.py prints it)."""
    delivery = node['art'].get('delivery') or f"assets/staging/{node['id']}/"
    return delivery.replace('assets/', 'assets/game/', 1).rstrip('/') + '/' + node['id'] + '.png'


def placeholders(data, scope):
    added = []
    for node, parent in scoped(data, scope):
        assets = node.setdefault('assets', [])
        def add(label, kind, path=''):
            if any(a.get('kind') == kind and a.get('path', '') == path for a in assets):
                return
            assets.append({'label': label, 'kind': kind, 'status': 'planned', 'path': path})
            added.append(f"{node['id']}: {label}")
        if 'art' in node and not any(delivered(a) for a in assets):
            art = node['art']
            add(f"Fitted for the game, {art['width']}x{art['height']}; download goes to {art.get('delivery', 'assets/staging/')}", 'game', game_path(node))
        unit = node['type'] == 'room' or (node['type'] in ('minigame', 'scene') and parent is not None and parent['type'] in CONTAINERS)
        if unit:
            add('Interaction spec', 'spec', f"design/production/{node['id']}.md")
            add('AGS room script and file (number assigned at integration)', 'ags-room')
        if not assets:
            del node['assets']
    return added


def link(data, ident, path, label, kind, root):
    if not safe(path):
        raise SystemExit(f'Not a safe project-relative path: {path}')
    if not (root / path).is_file():
        raise SystemExit(f'File does not exist: {path} (link only files that exist)')
    node = find(data, ident)
    assets = node.setdefault('assets', [])
    for a in assets:
        if a.get('path') == path or (a.get('status') == 'planned' and not a.get('path') and kind and a.get('kind') == kind):
            a['path'] = path; a['status'] = 'available'
            if label: a['label'] = label
            if kind: a['kind'] = kind
            return f'{ident}: {path} now available'
    assets.append({'label': label or Path(path).name, 'kind': kind or '', 'status': 'available', 'path': path})
    return f'{ident}: linked {path}'


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    commands = {name: sub.add_parser(name) for name in ('placeholders', 'link', 'status', 'check')}
    for s in commands.values():
        s.add_argument('--input', type=Path, required=True)
        s.add_argument('--root', type=Path, help='project root (default: parent of the design folder)')
    for name in ('placeholders', 'check'):
        commands[name].add_argument('--scope', action='append', default=[])
    commands['placeholders'].add_argument('--dry-run', action='store_true')
    commands['link'].add_argument('--node', required=True)
    commands['link'].add_argument('--path', required=True)
    commands['link'].add_argument('--label')
    commands['link'].add_argument('--kind')
    commands['status'].add_argument('--node', required=True)
    commands['status'].add_argument('--set', required=True, choices=STATES)
    commands['status'].add_argument('--note', help='replaces production_notes')
    a = p.parse_args()
    root = a.root or a.input.resolve().parent.parent
    data = json.loads(a.input.read_text(encoding='utf-8-sig'))
    write = True
    if a.cmd == 'placeholders':
        added = placeholders(data, a.scope)
        print('\n'.join(added) or 'Nothing to add.'); print(f'{len(added)} planned placeholder(s).')
        write = not a.dry_run and bool(added)
    elif a.cmd == 'link':
        print(link(data, a.node, a.path, a.label, a.kind, root))
    elif a.cmd == 'status':
        node = find(data, a.node)
        node['production_status'] = a.set
        if a.note is not None:
            node['production_notes'] = a.note
        print(f"{a.node}: production {a.set} (design status stays {node.get('status')})")
    else:
        write = False
        counts, missing, planned = {s: 0 for s in STATES}, [], 0
        for node, _ in scoped(data, a.scope):
            counts[node.get('production_status', 'not_started')] += 1
            for asset in node.get('assets', []):
                if available(asset) and not (root / asset['path']).is_file():
                    missing.append(f"{node['id']}: {asset['path']}")
                planned += asset.get('status') == 'planned'
        print(', '.join(f'{k}: {v}' for k, v in counts.items()) + f'; planned files: {planned}')
        if missing:
            print('Linked but missing:\n  ' + '\n  '.join(missing))
            return 1
    if write:
        a.input.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
