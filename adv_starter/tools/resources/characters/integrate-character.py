#!/usr/bin/env python3
"""Guardedly merge one staged static character and view into an AGS project."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from xml.dom import minidom

def sha(data):
    return hashlib.sha256(data).hexdigest()

def text(node, name):
    nodes = [n for n in node.childNodes if n.nodeType == n.ELEMENT_NODE and n.tagName == name]
    if len(nodes) != 1:
        raise ValueError(f'Expected one {name}')
    return ''.join(n.data for n in nodes[0].childNodes if n.nodeType == n.TEXT_NODE).strip()

def folder(dom, tag, child):
    nodes = dom.getElementsByTagName(tag)
    if len(nodes) != 1:
        raise ValueError(f'Expected one {tag}; nested or custom folder layouts require manual integration')
    found = [n for n in nodes[0].childNodes if n.nodeType == n.ELEMENT_NODE and n.tagName == child]
    if len(found) != 1:
        raise ValueError(f'Expected one {child} in {tag}')
    return found[0]

def integrate(project, stage):
    game, sprites = project / 'Game.agf', project / 'acsprset.spr'
    m = json.loads((stage / 'character-manifest.json').read_text(encoding='utf-8-sig'))
    original, sprite_data, staged = game.read_bytes(), sprites.read_bytes(), (stage / 'Game.agf').read_bytes()
    if m.get('version') != 1 or m.get('kind') != 'static-character' or sha(original) != m.get('sourceGameSha256') or sha(sprite_data) != m.get('sourceSpritesSha256') or sha(staged) != m.get('stagedGameSha256'):
        raise ValueError('Project or stage changed; restage instead of overwriting')
    live, source = minidom.parseString(original), minidom.parseString(staged)
    def guid(doc):
        nodes = doc.getElementsByTagName('GUIDAsString')
        if len(nodes) != 1 or not nodes[0].firstChild:
            raise ValueError('Missing or ambiguous game identity')
        return nodes[0].firstChild.data.strip()
    if guid(live) != m['gameGuid'] or guid(source) != m['gameGuid']:
        raise ValueError('Game identity mismatch')
    chars, views = folder(live, 'CharacterFolder', 'Characters'), folder(live, 'ViewFolder', 'Views')
    source_chars, source_views = folder(source, 'CharacterFolder', 'Characters'), folder(source, 'ViewFolder', 'Views')
    def members(container, tag):
        return [n for n in container.childNodes if n.nodeType == n.ELEMENT_NODE and n.tagName == tag]
    staged_chars = [n for n in members(source_chars, 'Character') if text(n, 'ID') == str(m['characterId']) and text(n, 'ScriptName') == m['scriptName']]
    staged_views = [n for n in members(source_views, 'View') if text(n, 'ID') == str(m['viewId']) and text(n, 'Name') == m['viewName']]
    if len(staged_chars) != 1 or len(staged_views) != 1 or text(staged_chars[0], 'NormalView') != str(m['viewId']):
        raise ValueError('Staged character/view do not match manifest')
    if any(text(n, 'ID') == str(m['characterId']) or text(n, 'ScriptName').casefold() == m['scriptName'].casefold() for n in members(chars, 'Character')):
        raise ValueError('Character ID or name already exists')
    if any(text(n, 'ID') == str(m['viewId']) or text(n, 'Name').casefold() == m['viewName'].casefold() for n in members(views, 'View')):
        raise ValueError('View ID or name already exists')
    chars.appendChild(live.importNode(staged_chars[0], True))
    views.appendChild(live.importNode(staged_views[0], True))
    backup_dir = project / '.character-backups'
    backup_dir.mkdir(exist_ok=True)
    fd, backup = tempfile.mkstemp(prefix='Game-', suffix='.agf', dir=backup_dir)
    with os.fdopen(fd, 'wb') as f:
        f.write(original)
    fd, temp = tempfile.mkstemp(prefix='.character-', suffix='.tmp', dir=project)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(live.toxml(encoding='utf-8'))
        if sha(game.read_bytes()) != sha(original) or sha(sprites.read_bytes()) != sha(sprite_data):
            raise ValueError('Project changed during integration')
        os.replace(temp, game)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    print(f"Integrated {m['scriptName']} (character {m['characterId']}, view {m['viewId']}, sprite {m['spriteId']}); backup: {backup}")
    print('Static view only. Close AGS before applying; art import, event handlers, compile and runtime remain separate.')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--stage', required=True, type=Path)
    args = parser.parse_args()
    try:
        integrate(args.project.resolve(), args.stage.resolve())
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
