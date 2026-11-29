#!/usr/bin/env python3
"""Stage one static native AGS character and view; never modify the project."""
import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from copy import deepcopy

IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value(node, tag, text):
    child = node.find(tag)
    if child is None:
        raise ValueError(f'Character template is missing {tag}')
    child.text = str(text)


def add(parent, tag, text=None):
    child = ET.SubElement(parent, tag)
    if text is not None:
        child.text = str(text)
    return child


def stage(project, spec_path, output):
    game = project / 'Game.agf'
    sprites = project / 'acsprset.spr'
    if output.exists():
        raise ValueError('Output already exists; choose a new directory')
    if not game.is_file() or not sprites.is_file():
        raise ValueError('Game.agf and acsprset.spr are required')
    s = json.loads(spec_path.read_text(encoding='utf-8-sig'))
    for k, prefix in [('scriptName', 'c'), ('viewName', 'v')]:
        name = s.get(k)
        if not isinstance(name, str) or not IDENT.fullmatch(name) or not name.startswith(prefix) or len(name) < 2:
            raise ValueError(f'{k} must be an AGS identifier starting with {prefix}')
    for k in ('displayName', 'description', 'style'):
        if not isinstance(s.get(k), str) or not s[k].strip() or '\n' in s[k] or '\r' in s[k]:
            raise ValueError(f'{k} must be nonempty single-line text')
    for k in ('spriteId', 'room', 'x', 'y', 'artWidth', 'artHeight'):
        if type(s.get(k)) is not int or s[k] < (0 if k in ('spriteId', 'x', 'y') else 1):
            raise ValueError(f'{k} must be an integer with valid nonnegative/positive range')
    if s['spriteId'] == 0 and s.get('allowPlaceholder') is not True:
        raise ValueError('Sprite 0 requires allowPlaceholder: true')
    source_hash, sprite_hash = digest(game), digest(sprites)
    tree = ET.parse(game)
    root = tree.getroot()
    guid = root.findtext('.//GUIDAsString')
    if not guid:
        raise ValueError('Project GUID missing')
    character_folder = root.find('.//CharacterFolder/Characters')
    view_folder = root.find('.//ViewFolder/Views')
    if character_folder is None or view_folder is None:
        raise ValueError('Character or view folder missing')
    chars = root.findall('.//CharacterFolder/Characters/Character')
    views = root.findall('.//ViewFolder/Views/View')
    if not chars:
        raise ValueError('Project needs an existing character template')
    all_names = [n.text.casefold() for n in root.iter() if n.tag in ('ScriptName', 'Name') and n.text]
    if s['scriptName'].casefold() in all_names or s['viewName'].casefold() in all_names:
        raise ValueError('Character or view name already exists')
    room_numbers = {int(n.text) for n in root.findall('.//Rooms//UnloadedRoom/Number') if n.text and n.text.isdigit()}
    if s['room'] not in room_numbers:
        raise ValueError(f"Room {s['room']} is not registered")
    sprite_slots = {int(n.get('Slot')) for n in root.findall('.//Sprite') if (n.get('Slot') or '').isdigit()}
    if s['spriteId'] != 0 and s['spriteId'] not in sprite_slots:
        raise ValueError(f"Sprite {s['spriteId']} is not registered")
    char_ids = [int(n.findtext('ID')) for n in chars]
    view_ids = [int(n.findtext('ID')) for n in views]
    char_id = max(char_ids, default=-1) + 1
    view_id = max(view_ids, default=0) + 1
    if char_id > 299:
        raise ValueError('Character limit reached')
    # One static sprite per standard direction: this is not a walking animation.
    view = ET.Element('View')
    add(view, 'ID', view_id); add(view, 'Name', s['viewName'])
    loops = add(view, 'Loops')
    for i in range(4):
        loop = add(loops, 'Loop'); add(loop, 'ID', i); add(loop, 'RunNextLoop', 'False')
        frame = add(add(loop, 'Frames'), 'ViewFrame')
        for k, v in [('Delay', 0), ('Flipped', 'False'), ('ID', 0), ('Image', s['spriteId']), ('Sound', 0)]:
            add(frame, k, v)
    character = deepcopy(chars[0])
    for k, v in {'ID': char_id, 'ScriptName': s['scriptName'], 'RealName': s['displayName'],
                 'NormalView': view_id, 'StartingRoom': s['room'], 'StartX': s['x'], 'StartY': s['y'],
                 'Baseline': 0, 'Clickable': 'True', 'Solid': 'False', 'Transparency': 0,
                 'SpeechView': 0, 'ThinkingView': 0, 'BlinkingView': 0, 'IdleView': 0,
                 'DiagonalLoops': 'False'}.items():
        value(character, k, v)
    interactions = character.find('Interactions')
    if interactions is None:
        raise ValueError('Character template has no event slots')
    for event in interactions.findall('Event'):
        event.text = None
    # Clear template-specific custom property data rather than cloning story state.
    props = character.find('Properties')
    if props is not None:
        props.clear()
    view_folder.append(view); character_folder.append(character)
    if digest(game) != source_hash or digest(sprites) != sprite_hash:
        raise ValueError('Project changed during staging; retry')
    output.mkdir(parents=True, exist_ok=False)
    staged = output / 'Game.agf'
    tree.write(staged, encoding='utf-8', xml_declaration=True)
    manifest = {'version': 1, 'kind': 'static-character', 'gameGuid': guid,
                'sourceGameSha256': source_hash, 'sourceSpritesSha256': sprite_hash,
                'stagedGameSha256': digest(staged), 'characterId': char_id,
                'scriptName': s['scriptName'], 'viewId': view_id, 'viewName': s['viewName'],
                'spriteId': s['spriteId'], 'startingRoom': s['room'], 'placeholder': s['spriteId'] == 0}
    (output / 'character-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    (output / 'artist-prompt.txt').write_text(
        f"Create an adventure game character sprite of {s['description']}. Style: {s['style']}. "
        f"Canvas {s['artWidth']}x{s['artHeight']} pixels, transparent background, full figure; "
        'keep readable text separate. Match approved reference art and preserve source/master.\n', encoding='utf-8')
    print(f"Staged {s['scriptName']} (character {char_id}, view {view_id}, sprite {s['spriteId']}) in {output}")
    print('No project files changed. Static view only; no art import, event handlers or runtime verification.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', required=True, type=Path)
    p.add_argument('--spec', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    args = p.parse_args()
    try:
        stage(args.project.resolve(), args.spec.resolve(), args.out.resolve())
        return 0
    except (OSError, ValueError, KeyError, ET.ParseError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
