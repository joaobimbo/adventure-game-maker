#!/usr/bin/env python3
"""Stage and integrate one native AGS inventory registration without replacing a project snapshot."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from xml.dom import minidom


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def child(node, name):
    matches = [n for n in node.childNodes if n.nodeType == n.ELEMENT_NODE and n.tagName == name]
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one {name}; found {len(matches)}')
    return matches[0]


def value(node, name):
    n = child(node, name)
    return ''.join(x.data for x in n.childNodes if x.nodeType == x.TEXT_NODE).strip()


def game_parts(data):
    dom = minidom.parseString(data)
    folders = [n for n in dom.getElementsByTagName('InventoryItemFolder') if n.getAttribute('Name') == 'Main']
    if len(folders) != 1:
        raise ValueError('Expected exactly one Main inventory folder')
    containers = dom.getElementsByTagName('GUIDAsString')
    if len(containers) != 1 or not containers[0].firstChild:
        raise ValueError('Missing or ambiguous game GUID')
    return dom, child(folders[0], 'InventoryItems'), containers[0].firstChild.data.strip()


def items(dom):
    return list(dom.getElementsByTagName('InventoryItem'))


def create_element(dom, tag, text=None):
    elem = dom.createElement(tag)
    if text is not None:
        elem.appendChild(dom.createTextNode(str(text)))
    return elem


def validate_spec(s, dom):
    name = s.get('scriptName')
    if not isinstance(name, str) or not re.fullmatch(r'i[A-Za-z0-9_]+', name):
        raise ValueError('scriptName must start with i and contain only letters, digits and underscores')
    for key in ('displayName', 'description', 'style'):
        if not isinstance(s.get(key), str) or not s[key].strip() or any(ord(c) < 32 for c in s[key]):
            raise ValueError(f'{key} must be a nonempty single-line string')
    for key in ('artWidth', 'artHeight'):
        if type(s.get(key)) is not int or not 1 <= s[key] <= 4096:
            raise ValueError(f'{key} must be an integer from 1 to 4096')
    if type(s.get('spriteId')) is not int or s['spriteId'] < 0:
        raise ValueError('spriteId must be a nonnegative integer')
    if type(s.get('startsWith')) is not bool or type(s.get('allowPlaceholder')) is not bool:
        raise ValueError('startsWith and allowPlaceholder must be booleans')
    if s['spriteId'] == 0 and not s['allowPlaceholder']:
        raise ValueError('spriteId 0 is a placeholder; set allowPlaceholder to true explicitly')
    sprite_ids = {int(n.getAttribute('Slot')) for n in dom.getElementsByTagName('Sprite') if n.hasAttribute('Slot')}
    if s['spriteId'] != 0 and s['spriteId'] not in sprite_ids:
        raise ValueError('spriteId is not registered in Game.agf; import art using AGS first')
    names = [(n.firstChild.data.strip() if n.firstChild else '') for n in dom.getElementsByTagName('Name')]
    names += [(n.firstChild.data.strip() if n.firstChild else '') for n in dom.getElementsByTagName('ScriptName')]
    if name.casefold() in {n.casefold() for n in names}:
        raise ValueError(f'Script/resource name already exists: {name}')
    ids = [int(value(item, 'ID')) for item in items(dom)]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate existing inventory IDs')
    return max(ids, default=0) + 1


def add_item(dom, container, s, ident):
    node = create_element(dom, 'InventoryItem')
    fields = [('CursorImage', s['spriteId']), ('Description', s['displayName']), ('HotspotAlignment', 'MiddleCenter'), ('HotspotX', 0), ('HotspotY', 0), ('ID', ident), ('Image', s['spriteId']), ('Name', s['scriptName']), ('PlayerStartsWithItem', str(s['startsWith']).title())]
    for key, val in fields:
        node.appendChild(create_element(dom, key, val))
    node.appendChild(create_element(dom, 'Properties'))
    interactions = create_element(dom, 'Interactions')
    interactions.appendChild(create_element(dom, 'ScriptModule', 'GlobalScript.asc'))
    for i in range(5):
        event = create_element(dom, 'Event'); event.setAttribute('Index', str(i)); interactions.appendChild(event)
    node.appendChild(interactions)
    container.appendChild(dom.createTextNode('\n          ')); container.appendChild(node); container.appendChild(dom.createTextNode('\n        '))


def write_document(dom):
    return dom.toxml(encoding='utf-8')


def stage(project, spec, output):
    game = project / 'Game.agf'
    data = game.read_bytes()
    spec_data = spec.read_bytes()
    s = json.loads(spec_data.decode('utf-8-sig'))
    dom, container, guid = game_parts(data)
    ident = validate_spec(s, dom)
    add_item(dom, container, s, ident)
    staged = write_document(dom)
    # Refuse an output directory that already exists: never overwrite work.
    output.mkdir(parents=True, exist_ok=False)
    (output / 'Game.agf').write_bytes(staged)
    prompt = (f"Create one inventory icon for {s['displayName']}. {s['description']}\n"
              f"Style: {s['style']}\nCanvas: {s['artWidth']} x {s['artHeight']} pixels; transparent background. "
              'Single isolated object, centered, readable at game scale; no lettering, labels, borders or extra objects.\n'
              'Retain master, prompt and provenance; review transparency and import in AGS.\n')
    (output / 'artist-prompt.txt').write_text(prompt, encoding='utf-8')
    manifest = {'version': 1, 'gameGuid': guid, 'sourceGameSha256': sha(data), 'stagedGameSha256': sha(staged),
                'inventoryId': ident, 'scriptName': s['scriptName'], 'spriteId': s['spriteId'], 'specSha256': sha(spec_data)}
    (output / 'item-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    if sha(game.read_bytes()) != sha(data):
        raise ValueError('Game.agf changed while staging; discard this stage')
    print(f"Staged {s['scriptName']} (ID {ident}, sprite {s['spriteId']}) in {output}; source project unchanged.")
    print('Artist prompt created; images, placement, interactions and runtime verification are not automatic.')


def integrate(project, stage_dir):
    game = project / 'Game.agf'
    m = json.loads((stage_dir / 'item-manifest.json').read_text(encoding='utf-8-sig'))
    staged = (stage_dir / 'Game.agf').read_bytes()
    original = game.read_bytes()
    if m.get('version') != 1 or sha(staged) != m.get('stagedGameSha256'):
        raise ValueError('Invalid manifest or staged Game.agf changed')
    if sha(original) != m.get('sourceGameSha256'):
        raise ValueError('Project changed since staging; regenerate the stage')
    live, dest, guid = game_parts(original)
    source, _, sguid = game_parts(staged)
    if guid != m.get('gameGuid') or sguid != guid:
        raise ValueError('Game GUID mismatch')
    matching = [n for n in items(source) if value(n, 'ID') == str(m.get('inventoryId')) and value(n, 'Name') == m.get('scriptName')]
    if len(matching) != 1 or value(matching[0], 'Image') != str(m.get('spriteId')):
        raise ValueError('Staged item does not match its manifest')
    for n in items(live):
        if value(n, 'ID') == str(m['inventoryId']) or value(n, 'Name').casefold() == m['scriptName'].casefold():
            raise ValueError('Inventory ID or name already exists')
    dest.appendChild(live.createTextNode('\n          ')); dest.appendChild(live.importNode(matching[0], True)); dest.appendChild(live.createTextNode('\n        '))
    result = write_document(live)
    # A new, explicit backup is retained; do not replace someone else's backup.
    backup_dir = project / '.inventory-backups'
    backup_dir.mkdir(exist_ok=True)
    fd, backup = tempfile.mkstemp(prefix='Game-', suffix='.agf', dir=backup_dir)
    with os.fdopen(fd, 'wb') as f:
        f.write(original)
    fd, temporary = tempfile.mkstemp(prefix='.inventory-', suffix='.tmp', dir=project)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(result)
        if sha(game.read_bytes()) != sha(original):
            raise ValueError('Project changed during integration; refusing replacement')
        os.replace(temporary, game)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print(f"Integrated {m['scriptName']} (inventory ID {m['inventoryId']}) by merging one registration; backup: {backup}")
    print('Close AGS before integration. Structural update only: compile, audit translations and verify behavior in game.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('stage'); s.add_argument('--project', required=True, type=Path); s.add_argument('--spec', required=True, type=Path); s.add_argument('--out', required=True, type=Path)
    i = sub.add_parser('integrate'); i.add_argument('--project', required=True, type=Path); i.add_argument('--stage', required=True, type=Path)
    a = p.parse_args()
    try:
        if a.command == 'stage': stage(a.project.resolve(), a.spec.resolve(), a.out.resolve())
        else: integrate(a.project.resolve(), a.stage.resolve())
        return 0
    except (ValueError, OSError, KeyError, TypeError, Exception) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
