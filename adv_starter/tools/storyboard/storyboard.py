#!/usr/bin/env python3
"""Validate and render an authored storyboard, or plan approved production."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

NODE_ID = re.compile(r'^[a-z][a-z0-9_-]{0,79}$')
STATUSES = {'proposed', 'approved', 'open'}
SOUND_KINDS = ('music', 'sting', 'ambience', 'effect')
TYPES = {'story', 'act', 'chapter', 'section', 'scene', 'room', 'background', 'character', 'hotspot', 'object', 'inventory', 'dialogue', 'puzzle', 'minigame', 'transition', 'note'}


def strings(value, label):
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise ValueError(f'{label} must be a list of nonempty strings')


def validate(data):
    if not isinstance(data, dict) or data.get('version') != 1:
        raise ValueError('Expected a version 1 storyboard object')
    if not isinstance(data.get('title'), str) or not data['title'].strip():
        raise ValueError('title is required')
    if not isinstance(data.get('writing_language', ''), str):
        raise ValueError('writing_language must be text')
    if data.get('asset_mode', 'undecided') not in ('generate', 'handoff', 'undecided'):
        raise ValueError('asset_mode must be generate, handoff or undecided')
    strings(data.get('target_languages', []), 'target_languages')
    strings(data.get('open_questions', []), 'open_questions')
    direction = data.get('art_direction', {})
    if not isinstance(direction, dict) or any(not isinstance(v, str) for v in direction.values()):
        raise ValueError('art_direction must be an object with text values')
    sound_direction = data.get('sound_direction', {})
    if not isinstance(sound_direction, dict) or any(not isinstance(v, str) for v in sound_direction.values()):
        raise ValueError('sound_direction must be an object with text values')
    nodes = data.get('nodes')
    if not isinstance(nodes, list):
        raise ValueError('nodes must be a list')
    by_id = {}
    def visit(node, depth=0):
        if depth > 30 or not isinstance(node, dict):
            raise ValueError('Invalid node or nesting exceeds 30 levels')
        ident = node.get('id')
        if not isinstance(ident, str) or not NODE_ID.fullmatch(ident) or ident in by_id:
            raise ValueError(f'Invalid or duplicate node id: {ident}')
        if node.get('type') not in TYPES:
            raise ValueError(f'{ident}: invalid type')
        if not isinstance(node.get('title'), str) or not node['title'].strip():
            raise ValueError(f'{ident}: title is required')
        if node.get('status') not in STATUSES:
            raise ValueError(f'{ident}: status must be proposed, approved or open')
        if node.get('production_status', 'not_started') not in ('not_started', 'in_progress', 'blocked', 'complete'):
            raise ValueError(f'{ident}: invalid production status')
        for key in ('source', 'description', 'prompt', 'notes', 'review_notes', 'production_notes'):
            if not isinstance(node.get(key, ''), str):
                raise ValueError(f'{ident}: {key} must be text')
        for key in ('questions', 'depends_on', 'source_anchors'):
            strings(node.get(key, []), f'{ident}: {key}')
        assets = node.get('assets', [])
        if not isinstance(assets, list):
            raise ValueError(f'{ident}: assets must be a list')
        for asset in assets:
            if not isinstance(asset, dict) or any(not isinstance(asset.get(k, ''), str) for k in ('label', 'path', 'kind')):
                raise ValueError(f'{ident}: asset fields must be text')
            if asset.get('status', 'available') not in ('planned', 'available'):
                raise ValueError(f'{ident}: asset status must be planned or available')
            path = asset.get('path', '')
            if not path and asset.get('status') == 'planned':
                continue
            if not path or path.startswith(('/', '\\')) or ':' in path or '\\' in path or any(p in ('', '.', '..') for p in path.split('/')):
                raise ValueError(f'{ident}: asset path must be a safe project-relative path')
        puzzle = node.get('puzzle', {})
        if not isinstance(puzzle, dict) or any(not isinstance(puzzle.get(k, ''), str) for k in ('goal', 'clues', 'solution', 'feedback', 'recovery', 'consequence')):
            raise ValueError(f'{ident}: puzzle fields must be text')
        if 'art' in node:
            art = node['art']
            if not isinstance(art, dict) or art.get('kind') not in ('background', 'layer', 'character', 'sheet', 'object', 'inventory', 'closeup'):
                raise ValueError(f'{ident}: invalid art kind')
            if any(type(art.get(k)) is not int or not 16 <= art[k] <= 8192 for k in ('width', 'height')):
                raise ValueError(f'{ident}: art dimensions must be integers from 16 to 8192')
            strings(art.get('layers', []), f'{ident}: art.layers')
            if any(not isinstance(art.get(k, ''), str) for k in ('delivery', 'frames', 'notes')):
                raise ValueError(f'{ident}: art fields must be text')
        if 'sound' in node:
            sound = node['sound']
            if not isinstance(sound, dict) or sound.get('kind') not in SOUND_KINDS:
                raise ValueError(f'{ident}: sound.kind must be one of ' + ', '.join(SOUND_KINDS))
            if any(not isinstance(sound.get(k, ''), str) for k in ('file', 'plays', 'prompt', 'length', 'notes')):
                raise ValueError(f'{ident}: sound fields must be text')
            if not isinstance(sound.get('loop', False), bool):
                raise ValueError(f'{ident}: sound.loop must be true or false')
            if sound.get('file') and not re.fullmatch(r'[a-z0-9][a-z0-9-]*', sound['file']):
                raise ValueError(f'{ident}: sound.file is a name without extension, lowercase letters, digits and hyphens')
        actions = node.get('actions', [])
        if not isinstance(actions, list):
            raise ValueError(f'{ident}: actions must be a list')
        for action in actions:
            if not isinstance(action, dict) or any(not isinstance(action.get(k, ''), str) for k in ('verb', 'text', 'outcome')):
                raise ValueError(f'{ident}: action fields verb, text and outcome must be text')
            if 'origin' in action and action['origin'] not in ('original', 'adapted', 'new'):
                raise ValueError(f'{ident}: invalid action origin')
            if not isinstance(action.get('anchor', ''), str):
                raise ValueError(f'{ident}: action anchor must be text')
        children = node.get('children', [])
        if not isinstance(children, list):
            raise ValueError(f'{ident}: children must be a list')
        by_id[ident] = node
        for child in children:
            visit(child, depth + 1)
    for node in nodes:
        visit(node)
    for ident, node in by_id.items():
        for dependency in node.get('depends_on', []):
            if dependency not in by_id or dependency == ident:
                raise ValueError(f'{ident}: invalid dependency {dependency}')
    # Detect dependency cycles before generating a plan.
    active, done = set(), set()
    def walk(ident):
        if ident in active:
            raise ValueError(f'Dependency cycle at {ident}')
        if ident in done:
            return
        active.add(ident)
        for dep in by_id[ident].get('depends_on', []):
            walk(dep)
        active.remove(ident); done.add(ident)
    for ident in by_id:
        walk(ident)
    return by_id


def write_new(path, content, force=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w' if force else 'x', encoding='utf-8', newline='\n') as stream:
        stream.write(content)


def render(data, output, template_dir, force=False):
    validate(data)
    template = (template_dir / 'template.html').read_text(encoding='utf-8')
    css = (template_dir / 'style.css').read_text(encoding='utf-8')
    script = (template_dir / 'app.js').read_text(encoding='utf-8')
    for marker in ('__INLINE_CSS__', '__STORYBOARD_JSON__', '__INLINE_JS__'):
        if template.count(marker) != 1:
            raise ValueError(f'Invalid HTML template: expected one {marker}')
    payload = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    replacements = {'__INLINE_CSS__': css, '__STORYBOARD_JSON__': payload, '__INLINE_JS__': script}
    result = re.sub(r'__INLINE_CSS__|__STORYBOARD_JSON__|__INLINE_JS__', lambda match: replacements[match.group()], template)
    write_new(output, result, force)


def plan(data, room_id=None, art_mode=None, scope=None):
    if art_mode not in ('generate', 'handoff'):
        raise ValueError('Choose the user-approved asset mode: generate or handoff')
    by_id = validate(data)
    if not data.get('writing_language', '').strip() or not data.get('target_languages'):
        raise ValueError('Agree writing language and target languages before production planning')
    if data.get('open_questions'):
        raise ValueError('Resolve storyboard-wide open questions before production planning')
    if room_id:
        if room_id not in by_id or by_id[room_id]['type'] != 'room':
            raise ValueError(f'No room with id {room_id}')
        roots = [by_id[room_id]]
    elif scope:
        missing = [ident for ident in scope if ident not in by_id]
        if missing:
            raise ValueError('Unknown --scope node: ' + ', '.join(missing))
        roots = [by_id[ident] for ident in scope]
    else:
        roots = data['nodes']
    selected = {}
    def include(node):
        if node['id'] in selected:
            return
        selected[node['id']] = node
        for child in node.get('children', []):
            include(child)
        for dep in node.get('depends_on', []):
            include(by_id[dep])
    for node in roots:
        include(node)
    if not selected:
        raise ValueError('Storyboard is empty; no production plan can be made')
    issues = []
    for node in selected.values():
        if node['status'] != 'approved':
            issues.append(f"{node['id']}: status {node['status']}")
        if node.get('questions'):
            issues.append(f"{node['id']}: unresolved questions")
        if node.get('review_notes', '').strip():
            issues.append(f"{node['id']}: unresolved review notes")
        if node['type'] in ('room', 'scene') and not node.get('source', '').strip():
            issues.append(f"{node['id']}: missing source reference")
    if issues:
        raise ValueError('Production blocked: ' + '; '.join(issues))
    # A minigame or scene placed directly in a section (not inside a room) is
    # its own production unit, like a room, rather than part of the first room.
    parents = {}
    def note_parents(node):
        for child in node.get('children', []):
            parents[child['id']] = node
            note_parents(child)
    for node in data['nodes']:
        note_parents(node)
    containers = ('story', 'act', 'chapter', 'section')
    rooms = [n for n in selected.values() if n['type'] == 'room' or (
        n['type'] in ('minigame', 'scene') and n['id'] in parents and parents[n['id']]['type'] in containers)]
    if not rooms:
        raise ValueError('Select at least one approved room for a production plan')
    tasks, room_plans = [], []
    def add(ident, role, title, dependencies, writes, node_ids, steps):
        tasks.append({'id': ident, 'role': role, 'title': title, 'depends_on': dependencies, 'owned_outputs': writes, 'storyboard_nodes': node_ids, 'subtasks': steps})
    # Separate staging paths make art/review tasks parallelizable. AGS merges
    # share project resources, so integrations are deliberately serialized.
    all_art = []
    for node in selected.values():
        if node.get('prompt', '').strip():
            tid = 'art-' + node['id']
            steps = ['Review approved prompt and references', 'Create requested assets in the owned staging folder', 'Record dimensions, masters, prompt, provenance and limitations'] if art_mode == 'generate' else ['Prepare an actionable prompt and asset specifications for the external artist', 'Give the prompt and delivery requirements to the user', 'Wait for returned assets and verify dimensions, provenance and approval']
            add(tid, 'artist' if art_mode == 'generate' else 'director', ('Generate approved artwork: ' if art_mode == 'generate' else 'Prepare external artist handoff: ') + node['title'], [], ['assets/staging/' + node['id'] + '/'], [node['id']], steps)
            tasks[-1]['artist_brief'] = {'asset': node['title'], 'kind': node['type'], 'prompt': node['prompt'], 'description': node.get('description', ''), 'source_reference': node.get('source', ''), 'existing_assets': node.get('assets', []), 'delivery_folder': 'assets/staging/' + node['id'] + '/', 'requirements': 'Keep readable text separate. Confirm dimensions, format, transparency, style references, animation layout and provenance before generating.'}
            if 'art' in node:
                tasks[-1]['artist_brief']['art'] = node['art']
            all_art.append(tid)
    covered = set()
    def mark_tree(node):
        if node['id'] in covered:
            return
        covered.add(node['id'])
        for child in node.get('children', []):
            mark_tree(child)
        for dep in node.get('depends_on', []):
            mark_tree(by_id[dep])
    for room in rooms:
        mark_tree(room)
    unscoped = [ident for ident in selected if ident not in covered]
    previous = None
    for room in rooms:
        ident = room['id']
        descendants = []
        def collect(n):
            if n['id'] in selected and n['id'] not in descendants:
                descendants.append(n['id'])
                for child in n.get('children', []):
                    collect(child)
                for dep in n.get('depends_on', []):
                    collect(by_id[dep])
        collect(room)
        if previous is None:
            descendants.extend(ident for ident in unscoped if ident not in descendants)
        add('source-' + ident, 'story-expert', 'Check source and continuity: ' + room['title'], [], ['design/reviews/' + ident + '.md'], descendants, ['Check cited passages and wider arc', 'Verify character knowledge, sequence and ambiguity', 'Report source fidelity or approval-blocking issues'])
        add('interaction-' + ident, 'puzzle-designer', 'Specify approved interactions: ' + room['title'], ['source-' + ident], ['design/production/' + ident + '.md'], descendants, ['Describe actions, prerequisites and feedback', 'Specify state changes and recovery', 'Check touch access, language and source fidelity'])
        room_art = ['art-' + node_id for node_id in descendants if 'art-' + node_id in all_art]
        dependencies = ['source-' + ident, 'interaction-' + ident] + room_art  # each unit waits only for its own art
        if previous:
            dependencies.append(previous)
        task_id = 'integrate-' + ident
        add(task_id, 'ags-engineer', 'Integrate room and approved resources: ' + room['title'], dependencies, ['Game.agf', 'acsprset.spr', 'room files: ' + ident], descendants, ['Create or update native AGS resources using guarded tools', 'Wire approved dialogue, interactions and state', 'Preserve translations, existing resources and one-finger access'])
        room_plans.append({'room_id': ident, 'title': room['title'], 'components': [{'component': 'Source and continuity', 'task_id': 'source-' + ident}, {'component': 'Interaction design', 'task_id': 'interaction-' + ident}, {'component': 'Artwork', 'task_ids': room_art}, {'component': 'AGS implementation', 'task_id': task_id}, {'component': 'Playtest', 'task_id': 'test-' + ident}]})
        previous = task_id
    add('build', 'ags-engineer', 'Build integrated game', [previous], ['Compiled/'], [r['id'] for r in rooms], ['Compile the integrated game', 'Record build identity and errors'])
    for room in rooms:
        add('test-' + room['id'], 'playtester', 'Check room in an isolated test copy: ' + room['title'], ['build'], ['test reports/' + room['id'] + '.md'], [room['id']], ['Check progression, state and recovery', 'Check mouse, touch and translations when available', 'Report observed results and untested behavior'])
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return {'version': 1, 'title': data['title'], 'scope': room_id or (', '.join(scope) if scope else 'all rooms'), 'asset_mode': art_mode, 'storyboard_sha256': hashlib.sha256(canonical).hexdigest(),
            'approval': 'Only nodes explicitly marked approved and without unresolved questions are planned; review actual user approval before dispatch.',
            'coordination': 'Parallel tasks use distinct staging paths. AGS integrations are serialized because project resources are shared. Declare shared resource dependencies in the storyboard. A plan does not execute or publish work.',
            'masterplan': {'rooms': room_plans, 'shared_art_tasks': [task for task in all_art if not any(task in component.get('task_ids', []) for room in room_plans for component in room['components'])], 'build_task': 'build'}, 'tasks': tasks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ('validate', 'render', 'plan'):
        p = sub.add_parser(command)
        p.add_argument('--input', required=True, type=Path)
        if command != 'validate':
            p.add_argument('--output', required=True, type=Path)
            p.add_argument('--force', action='store_true', help='replace existing output after review')
        if command == 'render':
            p.add_argument('--template-dir', type=Path, default=Path(__file__).resolve().parent)
        if command == 'plan':
            p.add_argument('--room', help='plan only one approved room and its declared dependencies')
            p.add_argument('--scope', action='append', help='plan only these approved sections (any node id, repeatable) and their dependencies')
            p.add_argument('--art-mode', required=True, choices=('generate', 'handoff'), help='generate here or prepare prompts for an external artist, as chosen by the user')
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding='utf-8-sig'))
        if args.command == 'validate':
            nodes = validate(data)
            print(f'Valid storyboard: {len(nodes)} nodes. This checks structure, not source fidelity or approval.')
        elif args.command == 'render':
            render(data, args.output, args.template_dir, args.force)
            print(f'Wrote {args.output}. Draft content and approvals must be reviewed by the user.')
        else:
            result = plan(data, args.room, args.art_mode, args.scope)
            write_new(args.output, json.dumps(result, indent=2, ensure_ascii=False) + '\n', args.force)
            print(f"Wrote {args.output}: {len(result['tasks'])} tasks. No agents were dispatched.")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
