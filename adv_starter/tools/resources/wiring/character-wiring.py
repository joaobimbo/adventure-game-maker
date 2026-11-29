#!/usr/bin/env python3
"""Stage/apply bounded AGS character event and animation-view changes."""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from xml.dom import minidom
from xml.parsers.expat import ExpatError

EVENTS = {'Look': 0, 'Interact': 1, 'Talk': 2, 'UseInv': 3, 'AnyClick': 4, 'PickUp': 5, 'Mode8': 6, 'Mode9': 7}
IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def direct(parent, tag):
    nodes = [n for n in parent.childNodes if n.nodeType == n.ELEMENT_NODE and n.tagName == tag]
    if len(nodes) != 1:
        raise ValueError(f'Expected one {tag}, found {len(nodes)}')
    return nodes[0]


def value(parent, tag):
    return ''.join(n.data for n in direct(parent, tag).childNodes if n.nodeType == n.TEXT_NODE).strip()


def set_text(parent, tag, val):
    node = direct(parent, tag)
    while node.firstChild:
        node.removeChild(node.firstChild)
    node.appendChild(parent.ownerDocument.createTextNode(str(val)))


def add(doc, parent, name, text=None):
    node = doc.createElement(name)
    if text is not None:
        node.appendChild(doc.createTextNode(str(text)))
    parent.appendChild(node)
    return node


def apply_spec(project, original, spec):
    doc = minidom.parseString(original)
    guid_nodes = doc.getElementsByTagName('GUIDAsString')
    if len(guid_nodes) != 1 or not guid_nodes[0].firstChild:
        raise ValueError('Missing or ambiguous game GUID')
    guid = guid_nodes[0].firstChild.data.strip()
    name = spec.get('character')
    if not isinstance(name, str) or not IDENT.fullmatch(name):
        raise ValueError('character must be an AGS script name')
    characters = [n for n in doc.getElementsByTagName('Character') if value(n, 'ScriptName') == name]
    if len(characters) != 1:
        raise ValueError('Character must exist exactly once')
    char = characters[0]
    resources = {'Game.agf': digest(original)}
    changes = []
    event = spec.get('event')
    if event is not None:
        if not isinstance(event, dict) or event.get('type') not in EVENTS:
            raise ValueError('event.type must be a native AGS character event')
        handler = event.get('handler')
        if not isinstance(handler, str) or not IDENT.fullmatch(handler):
            raise ValueError('event.handler must be an AGS function name')
        interactions = direct(char, 'Interactions')
        module = value(interactions, 'ScriptModule') or 'GlobalScript.asc'
        script = Path(module)
        if script.name != module or script.suffix.lower() != '.asc':
            raise ValueError('Unsupported script module path')
        path = project / script
        script_bytes = path.read_bytes()
        source = script_bytes.decode('utf-8-sig', errors='replace')
        pattern = r'(?m)^\s*(?:function|void)\s+' + re.escape(handler) + r'\s*\(\s*Character\s*\*\s*\w+\s*,\s*CursorMode\s+\w+\s*\)'
        if len(re.findall(pattern, source)) != 1:
            raise ValueError(f'Handler {handler} with character signature not found exactly once in {module}')
        slot = EVENTS[event['type']]
        slots = [n for n in interactions.getElementsByTagName('Event') if n.getAttribute('Index') == str(slot)]
        if len(slots) != 1:
            raise ValueError(f'Expected one character event slot {slot}')
        old = ''.join(n.data for n in slots[0].childNodes if n.nodeType == n.TEXT_NODE).strip()
        if old and old != handler and event.get('expectedHandler') != old:
            raise ValueError(f'Slot already bound to {old}; supply expectedHandler only after review')
        while slots[0].firstChild:
            slots[0].removeChild(slots[0].firstChild)
        slots[0].appendChild(doc.createTextNode(handler))
        resources[module] = digest(script_bytes)
        changes.append({'type': 'event', 'event': event['type'], 'slot': slot, 'handler': handler, 'module': module})
    animation = spec.get('animation')
    if animation is not None:
        if not isinstance(animation, dict):
            raise ValueError('animation must be an object')
        view_name, loops = animation.get('viewName'), animation.get('loops')
        if not isinstance(view_name, str) or not re.fullmatch(r'v[A-Za-z0-9_]+', view_name):
            raise ValueError('animation.viewName must be an AGS identifier beginning with v')
        all_names = [(n.firstChild.data.strip() if n.firstChild else '') for n in doc.getElementsByTagName('Name')]
        all_names += [(n.firstChild.data.strip() if n.firstChild else '') for n in doc.getElementsByTagName('ScriptName')]
        if view_name.casefold() in {x.casefold() for x in all_names}:
            raise ValueError('View name already exists')
        if not isinstance(loops, list) or not 1 <= len(loops) <= 8:
            raise ValueError('animation.loops must contain 1 to 8 ordered loops')
        registered = {int(n.getAttribute('Slot')) for n in doc.getElementsByTagName('Sprite') if n.hasAttribute('Slot')}
        for loop in loops:
            if not isinstance(loop, list) or not 1 <= len(loop) <= 100:
                raise ValueError('Every loop must contain 1 to 100 frames')
            for frame in loop:
                if type(frame) is not int or frame <= 0 or frame not in registered:
                    raise ValueError(f'Frame sprite must be an existing nonzero sprite: {frame}')
        delay = animation.get('delay', 0)
        if type(delay) is not int or not 0 <= delay <= 32767:
            raise ValueError('Frame delay must be an integer from 0 to 32767')
        folders = [n for n in doc.getElementsByTagName('ViewFolder') if n.getAttribute('Name') == 'Default']
        if len(folders) != 1:
            raise ValueError('Expected one Default view folder')
        views = list(doc.getElementsByTagName('View'))
        ids = [int(value(n, 'ID')) for n in views if any(c.nodeType == c.ELEMENT_NODE and c.tagName == 'ID' for c in n.childNodes)]
        view_id = max(ids, default=0) + 1
        view = doc.createElement('View'); add(doc, view, 'ID', view_id); add(doc, view, 'Name', view_name)
        out_loops = add(doc, view, 'Loops')
        for loop_id, frames in enumerate(loops):
            loop = add(doc, out_loops, 'Loop'); add(doc, loop, 'ID', loop_id); add(doc, loop, 'RunNextLoop', 'False')
            frame_nodes = add(doc, loop, 'Frames')
            for frame_id, sprite in enumerate(frames):
                frame = add(doc, frame_nodes, 'ViewFrame')
                for key, val in (('Delay', delay), ('Flipped', 'False'), ('ID', frame_id), ('Image', sprite), ('Sound', 0)):
                    add(doc, frame, key, val)
        direct(folders[0], 'Views').appendChild(view)
        if animation.get('assignNormalView', False) not in (True, False):
            raise ValueError('assignNormalView must be boolean')
        if animation.get('assignNormalView', False):
            set_text(char, 'NormalView', view_id)
        sprite_file = project / 'acsprset.spr'
        resources['acsprset.spr'] = digest(sprite_file.read_bytes())
        changes.append({'type': 'view', 'name': view_name, 'viewId': view_id, 'loopCount': len(loops), 'assigned': animation.get('assignNormalView', False)})
    if not changes:
        raise ValueError('Specify event and/or animation')
    return doc.toxml(encoding='utf-8'), guid, resources, changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    stage = sub.add_parser('stage'); stage.add_argument('--project', required=True, type=Path); stage.add_argument('--spec', required=True, type=Path); stage.add_argument('--out', required=True, type=Path)
    apply = sub.add_parser('apply'); apply.add_argument('--project', required=True, type=Path); apply.add_argument('--stage', required=True, type=Path)
    args = parser.parse_args()
    root = args.project.resolve(); game = root / 'Game.agf'
    try:
        if args.command == 'stage':
            original = game.read_bytes()
            specification = json.loads(args.spec.read_text(encoding='utf-8-sig'))
            result, guid, dependencies, changes = apply_spec(root, original, specification)
            for name, expected in dependencies.items():
                if digest((root / name).read_bytes()) != expected:
                    raise ValueError(f'{name} changed during staging')
            out = args.out.resolve(); out.mkdir(parents=True, exist_ok=False)
            (out / 'preview.agf').write_bytes(result)
            manifest = {'version': 1, 'kind': 'character-wiring', 'gameGuid': guid, 'dependencies': dependencies, 'previewSha256': digest(result), 'spec': specification, 'changes': changes}
            (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
            print(json.dumps({'staged': str(out), 'changes': changes}, indent=2))
        else:
            manifest = json.loads((args.stage / 'manifest.json').read_text(encoding='utf-8-sig'))
            if manifest.get('version') != 1 or manifest.get('kind') != 'character-wiring':
                raise ValueError('Invalid manifest')
            for name, expected in manifest['dependencies'].items():
                if Path(name).name != name or digest((root / name).read_bytes()) != expected:
                    raise ValueError(f'Project dependency changed: {name}; restage')
            preview = (args.stage / 'preview.agf').read_bytes()
            if digest(preview) != manifest['previewSha256']:
                raise ValueError('Staged preview changed; restage')
            original = game.read_bytes()
            result, guid, dependencies, changes = apply_spec(root, original, manifest['spec'])
            if guid != manifest['gameGuid'] or dependencies != manifest['dependencies'] or digest(result) != manifest['previewSha256'] or changes != manifest['changes']:
                raise ValueError('Manifest does not match recalculated changes')
            backups = root / '.character-wiring-backups'; backups.mkdir(exist_ok=True)
            fd, backup = tempfile.mkstemp(prefix='Game-', suffix='.agf', dir=backups)
            with os.fdopen(fd, 'wb') as f: f.write(original)
            fd, tmp = tempfile.mkstemp(prefix='.character-wiring-', suffix='.tmp', dir=root)
            try:
                with os.fdopen(fd, 'wb') as f: f.write(result)
                for name, expected in dependencies.items():
                    if digest((root / name).read_bytes()) != expected:
                        raise ValueError(f'{name} changed during integration')
                os.replace(tmp, game)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
            print(json.dumps({'applied': changes, 'backup': backup}, indent=2))
            print('Structural changes only. Compile and test event dispatch, animation and touch; close AGS before applying.')
        return 0
    except (OSError, ValueError, KeyError, TypeError, ExpatError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
