#!/usr/bin/env python3
"""Inspect and safely update scalar properties of AGS Game.agf resources."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from xml.dom import minidom

TAGS = {'character': 'Character', 'inventory': 'InventoryItem', 'dialog': 'Dialog',
        'view': 'View', 'gui': 'NormalGUI', 'room': 'UnloadedRoom',
        'control': None}
CONTROL_TAGS = {'GUIButton', 'GUILabel', 'GUITextBox', 'GUISlider', 'GUIInvWindow', 'GUIListBox'}
PROTECTED = {'id', 'name', 'scriptname', 'number', 'guidasstring', 'uniqueid', 'script',
             'scriptmodule', 'event', 'interactions', 'source', 'properties'}
REFERENCES = {'normalview', 'speechview', 'thinkingview', 'blinkingview', 'idleview',
              'startingroom', 'image', 'cursorimage', 'backgroundimage'}
FREE_TEXT = {'realname', 'description', 'text'}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def children(node):
    return [n for n in node.childNodes if n.nodeType == n.ELEMENT_NODE]

def scalar(node):
    if children(node):
        return None
    return ''.join(n.data for n in node.childNodes if n.nodeType in (n.TEXT_NODE, n.CDATA_SECTION_NODE))

def prop(node, name):
    found = [n for n in children(node) if n.tagName == name]
    if len(found) != 1:
        raise ValueError(f'Expected one property {name}, found {len(found)}')
    return found[0]

def find_resource(doc, kind, name):
    tags = CONTROL_TAGS if kind == 'control' else {TAGS[kind]}
    candidates = []
    for tag in tags:
        for node in doc.getElementsByTagName(tag):
            for field in ('ScriptName', 'Name', 'Number'):
                matches = [n for n in children(node) if n.tagName == field and scalar(n) == name]
                if matches:
                    candidates.append(node)
                    break
    if len(candidates) != 1:
        raise ValueError(f'Expected one {kind} named {name!r}; found {len(candidates)}')
    return candidates[0]

def walk(node, prefix=''):
    for item in children(node):
        name = f'{prefix}/{item.tagName}' if prefix else item.tagName
        if children(item):
            yield from walk(item, name)
        else:
            yield name, scalar(item)

def resolve(node, path):
    parts = path.split('/')
    if not parts or any(not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', x) for x in parts):
        raise ValueError('Property must be an exact slash-separated XML path')
    if any(x.casefold() in PROTECTED for x in parts):
        raise ValueError('Identity, IDs, interactions, source and custom-property structures need dedicated tools')
    if parts[-1].casefold() in REFERENCES:
        raise ValueError('Resource references need their dedicated tool or the AGS editor so targets can be validated')
    for part in parts:
        node = prop(node, part)
    if scalar(node) is None:
        raise ValueError('Only scalar properties can be edited')
    return node

def checked_value(old, new, name):
    if any(ord(c) < 32 for c in new):
        raise ValueError('New value must be a single line without control characters')
    if old in ('True', 'False'):
        if new.lower() not in ('true', 'false'):
            raise ValueError('Boolean property requires true or false')
        return new.lower().capitalize()
    if re.fullmatch(r'-?\d+', old):
        if not re.fullmatch(r'-?\d+', new):
            raise ValueError('Integer property requires an integer')
        value = int(new)
        if not -2147483648 <= value <= 2147483647:
            raise ValueError('Integer is outside the supported 32-bit range')
        return str(value)
    if name.casefold() not in FREE_TEXT:
        raise ValueError('Editing this nonnumeric property requires a dedicated AGS tool or the editor')
    return new

def direct_references(root, resource, property_name, limit=5):
    # Literal, direct references only. Aliases, dynamically chosen resources,
    # non-root modules and runtime behavior cannot be ruled out by this scan.
    pattern = re.compile(r'\b' + re.escape(resource) + r'\s*\.\s*' + re.escape(property_name) + r'\b', re.IGNORECASE)
    matches = []
    for path in sorted(root.glob('*.asc')):
        for number, line in enumerate(path.read_text(encoding='utf-8-sig', errors='replace').splitlines(), 1):
            if pattern.search(line):
                matches.append({'file': path.name, 'line': number, 'text': line.strip()[:240]})
                if len(matches) >= limit:
                    return matches
    return matches

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', type=Path, default=Path('.'))
    sub = p.add_subparsers(dest='command', required=True)
    for command in ('find', 'set'):
        s = sub.add_parser(command)
        s.add_argument('--type', choices=TAGS, required=True)
        s.add_argument('--name', required=True)
        if command == 'find':
            s.add_argument('--match', default='')
            s.add_argument('--limit', type=int, default=20)
            s.add_argument('--json', action='store_true', help='return structured pointers and guarded command arguments')
        else:
            s.add_argument('--property', required=True)
            s.add_argument('--value', required=True)
            s.add_argument('--expect', required=True, help='exact old value, from find')
            s.add_argument('--sha256', required=True, help='current Game.agf hash, from find')
    a = p.parse_args()
    try:
        root = a.project.resolve()
        game = root / 'Game.agf'
        data = game.read_bytes()
        doc = minidom.parseString(data)
        resource = find_resource(doc, a.type, a.name)
        if a.command == 'find':
            found = [(k, v) for k, v in walk(resource) if a.match.casefold() in k.casefold()]
            results = []
            for key, val in found[:max(1, min(a.limit, 100))]:
                try:
                    resolve(resource, key)
                    checked_value(val, val, key.split('/')[-1])
                    editable = True
                except ValueError:
                    editable = False
                refs = direct_references(root, a.name, key.split('/')[-1])
                args = ['python', 'tools/properties/ags-properties.py', '--project', str(root), 'set', '--type', a.type, '--name', a.name, '--property', key, '--value', '<NEW_VALUE>', '--expect', val, '--sha256', sha(data)] if editable else None
                results.append({'address': {'file': 'Game.agf', 'resource_type': a.type, 'resource_name': a.name, 'property_path': key}, 'value': val, 'editable_by_tool': editable, 'update_arguments': args, 'direct_script_references': refs})
            note = 'References are literal direct matches in project-root .asc files only; aliases, dynamic code and other modules may override values. Review references and close the target project in AGS before updating.'
            if a.json:
                print(json.dumps({'project': str(root), 'game_sha256': sha(data), 'total_matches': len(found), 'properties': results, 'limitations': note}, ensure_ascii=False, indent=2))
            else:
                print(f'{a.type} {a.name}; Game.agf SHA256 {sha(data)}')
                for item in results:
                    print(f"{item['address']['property_path']} = {item['value']} (editable: {item['editable_by_tool']})")
                    for ref in item['direct_script_references']:
                        print(f"  direct reference: {ref['file']}:{ref['line']}: {ref['text']}")
                print(f'{len(found)} matching scalar properties; showing at most {max(1, min(a.limit, 100))}. {note} Use --json for guarded update arguments.')
            return 0
        if not re.fullmatch(r'[a-fA-F0-9]{64}', a.sha256) or sha(data).casefold() != a.sha256.casefold():
            raise ValueError('Game.agf changed or SHA256 is invalid; re-run find')
        target = resolve(resource, a.property)
        old = scalar(target)
        if old != a.expect:
            raise ValueError('Old property value differs from --expect; re-run find')
        new = checked_value(old, a.value, a.property.split('/')[-1])
        while target.firstChild:
            target.removeChild(target.firstChild)
        target.appendChild(doc.createTextNode(new))
        backup_dir = root / '.ags-property-backups'
        backup_dir.mkdir(exist_ok=True)
        ignore = backup_dir / '.gitignore'
        if not ignore.exists():
            ignore.write_text('*\n', encoding='utf-8')
        fd, backup = tempfile.mkstemp(prefix='Game-', suffix='.agf', dir=backup_dir)
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
        fd, tmp = tempfile.mkstemp(prefix='.ags-property-', suffix='.tmp', dir=root)
        try:
            with os.fdopen(fd, 'wb') as out:
                out.write(doc.toxml(encoding='utf-8'))
            if sha(game.read_bytes()) != sha(data):
                raise ValueError('Game.agf changed during update; no replacement made')
            os.replace(tmp, game)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        print(f'Updated {a.type} {a.name} {a.property}: {old} -> {new}; backup: {backup}')
        print('Close AGS before updating. Compile and verify: scripts may override the property at runtime.')
        return 0
    except Exception as e:
        print(f'Error: {e}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
