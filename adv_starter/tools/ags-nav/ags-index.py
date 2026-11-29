#!/usr/bin/env python3
"""Build or query a small, local, evidence-labelled AGS project index."""
import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

DECL = re.compile(r'^\s*(?:function|void|int|bool|String|float|static\s+(?:void|int|bool|String|float))\s+([A-Za-z_]\w*(?:::\w+)?)\s*\(', re.M)
CALL = re.compile(r'\b([A-Za-z_]\w*)\s*\(')
IGNORE = {'if', 'while', 'for', 'switch', 'return'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scan(root):
    game = root / 'Game.agf'
    if not game.is_file():
        raise ValueError(f'No Game.agf in {root}')
    files = [game, *sorted(root.glob('*.asc')), *sorted(root.glob('*.ash'))]
    nodes, edges, by_name = [], [], {}
    for path in files[1:]:
        text = path.read_text(encoding='utf-8-sig', errors='replace')
        matches = list(DECL.finditer(text))
        for i, match in enumerate(matches):
            name = match.group(1)
            line = text.count('\n', 0, match.start()) + 1
            node = {'id': f'{path.name}:{name}:{line}', 'kind': 'function', 'name': name, 'file': path.name, 'line': line}
            nodes.append(node)
            by_name.setdefault(name, []).append(node)
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            node['_calls'] = sorted(set(CALL.findall(text[match.end():end])) - IGNORE)
    for node in nodes:
        for name in node.pop('_calls'):
            choices = by_name.get(name, [])
            if len(choices) == 1:
                edges.append({'from': node['id'], 'to': choices[0]['id'], 'kind': 'possible-call', 'evidence': f"{node['file']}:{node['line']}", 'confidence': 'heuristic'})
    xml = ET.parse(game).getroot()
    for char in xml.findall('.//Character'):
        name = char.findtext('ScriptName') or ''
        if not name:
            continue
        node_id = 'character:' + name
        nodes.append({'id': node_id, 'kind': 'character', 'name': name, 'file': 'Game.agf'})
        module = char.findtext('Interactions/ScriptModule') or 'GlobalScript.asc'
        for event in char.findall('Interactions/Event'):
            handler = (event.text or '').strip()
            if not handler:
                continue
            matches = [n for n in by_name.get(handler, []) if n['file'].lower() == module.lower()]
            dest = matches[0]['id'] if len(matches) == 1 else f'{module}:{handler}'
            edges.append({'from': node_id, 'to': dest, 'kind': 'character-event', 'event_index': event.get('Index'), 'evidence': 'Game.agf', 'confidence': 'explicit'})
    for dialog in xml.findall('.//Dialog'):
        name = dialog.findtext('Name') or ''
        if name:
            nodes.append({'id': 'dialog:' + name, 'kind': 'dialog', 'name': name, 'file': 'Game.agf'})
    return {'version': 1, 'project': str(root), 'files': {p.name: digest(p) for p in files}, 'nodes': nodes, 'edges': edges,
            'limitations': 'Calls are regex heuristics, not a full AGS parser. Native room binaries, script event registration outside characters, dynamic calls and runtime state are not indexed.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'query', 'status'))
    parser.add_argument('term', nargs='?')
    parser.add_argument('--project', default='.')
    parser.add_argument('--index', default='.ags-index/project.json')
    parser.add_argument('--limit', type=int, default=8)
    args = parser.parse_args()
    root = Path(args.project).resolve()
    index = Path(args.index)
    if not index.is_absolute():
        index = root / index
    try:
        if args.command == 'build':
            result = scan(root)
            index.parent.mkdir(parents=True, exist_ok=True)
            if index.parent.name == '.ags-index':
                ignore = index.parent / '.gitignore'
                if not ignore.exists():
                    ignore.write_text('*\n', encoding='utf-8')
            index.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f"Indexed {len(result['nodes'])} nodes, {len(result['edges'])} links to {index}. Local files only.")
        else:
            result = json.loads(index.read_text(encoding='utf-8'))
            if result['project'] != str(root):
                raise ValueError('Index belongs to a different project; rebuild it.')
            current = {p.name: digest(p) for p in [root / 'Game.agf', *sorted(root.glob('*.asc')), *sorted(root.glob('*.ash'))]}
            changed = sorted(k for k in set(current) | set(result['files']) if current.get(k) != result['files'].get(k))
            if args.command == 'status':
                print('Index is current.' if not changed else 'Stale: ' + ', '.join(changed))
                return bool(changed)
            if not args.term:
                raise ValueError('query needs a search term')
            if changed:
                print('WARNING: index is stale; rebuild. Changed: ' + ', '.join(changed))
            query = args.term.casefold()
            hits = [n for n in result['nodes'] if query in n['name'].casefold()]
            for n in hits[:max(1, min(args.limit, 30))]:
                print(f"{n['kind']}: {n['name']} - {n['file']}" + (f":{n['line']}" if 'line' in n else ''))
                for e in [e for e in result['edges'] if e['from'] == n['id'] or e['to'] == n['id']][:6]:
                    print(f"  {e['kind']} [{e['confidence']}]: {e['from']} -> {e['to']} ({e['evidence']})" + (f" slot={e['event_index']}" if 'event_index' in e else ''))
            print(f"{len(hits)} matches; showing at most {max(1, min(args.limit, 30))}. Verify in source; call links are heuristic.")
        return 0
    except (OSError, ValueError, ET.ParseError, KeyError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
