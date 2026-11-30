#!/usr/bin/env python3
"""Create and update AGS 3.6.3 rooms in Python (replaces tools/rooms/Create-Room.ps1 + Integrate-Room.ps1).

    python tools/ags/rooms.py create --project . --spec design/production/room2-fleet-street.json
    python tools/ags/rooms.py update --project . --spec design/production/room1-nellie.json   # same spec, existing room
    python tools/ags/rooms.py info   --project . --room 1

The spec is the Create-Room format:
  number, description, background (PNG, room size), backgroundFrames [PNG...],
  roomEvents {"Load": "room_Load", ...} (names: LeaveLeft LeaveRight LeaveBottom LeaveTop
      FirstLoad Load RepExec AfterFadeIn Leave Unload),
  walkableAreas [{id, rectangles [{x1,y1,x2,y2}], minScale?, maxScale?}],
  hotspots [{id, name ("hX"), description, rectangles, walkTo {x,y}?, anyClick true?}],
  edges {left, right, top, bottom}?,
  walkBehindMask (PNG, pixel value = walk-behind area id), walkBehindBaselines {"1": y, ...}
Rectangles include both end coordinates. create refuses an existing room number or files;
update rewrites backgrounds, masks, hotspots and events of an existing room from the spec
(objects, properties and anything not in the spec are kept). Both drop the compiled-script
block; the next build recompiles roomN.asc. Close the AGS editor first.

create also registers the room in Game.agf and writes roomN.asc with a handler stub for
every bound event that the script does not define yet (update adds missing stubs too).
"""
import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from roomfile import Room, Hotspot, ROOM_EVENT_NAMES, HOTSPOT_EVENT_NAMES  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent / 'template-room.crm'
NOT_CONTINUOUS = -10000


def editor_open():
    if sys.platform != 'win32':
        return False
    return 'AGSEditor.exe' in subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AGSEditor.exe'], capture_output=True, text=True).stdout


def rects(draw, items, value, size, label):
    for r in items:
        x1, y1, x2, y2 = (int(r[k]) for k in ('x1', 'y1', 'x2', 'y2'))
        if not (0 <= x1 <= x2 < size[0] and 0 <= y1 <= y2 < size[1]):
            raise SystemExit(f'{label}: rectangle {r} outside the {size[0]}x{size[1]} room or inverted')
        draw.rectangle((x1, y1, x2, y2), fill=value)


def apply_spec(room, spec, base):
    def img(path):
        return Image.open((base / path).resolve())
    frames = [spec['background']] + list(spec.get('backgroundFrames', []))
    if len(frames) > 5:
        raise SystemExit('AGS rooms have at most 5 background frames')
    first = img(frames[0])
    w, h = first.size
    # Region masks have no spec representation; retain them on updates.
    # Walk-behinds also remain intact unless explicitly replaced.
    preserve = {'region': room.masks['region'].copy()}
    if not spec.get('walkBehindMask'):
        preserve['walkbehind'] = room.masks['walkbehind'].copy()
    room.main['width'], room.main['height'] = w, h
    room.backgrounds, room.bg_raw, room.bg_shared_palette = [], [], []
    for i, f in enumerate(frames):
        im = first if i == 0 else img(f)
        if im.size != (w, h):
            raise SystemExit(f'background frame {i} must be {w}x{h}')
        room.set_background(i, im)
    res = room.main['mask_resolution']
    msize = (w // res, h // res)
    masks = {k: Image.new('L', msize if k != 'walkbehind' else (w, h), 0) for k in ('region', 'walkable', 'walkbehind', 'hotspot')}
    for kind, old in preserve.items():
        if old.size != masks[kind].size:
            if old.getbbox():
                raise SystemExit(f'cannot resize room with existing {kind} mask; preserve it manually first')
        else:
            masks[kind] = old
    room.mask_raw = {k: None for k in masks}
    # walkable areas
    walk = room.main['walk_arrays']
    for a in walk:
        a[:] = [0] * len(a)
    walk[2][:] = [NOT_CONTINUOUS] * len(walk[2])
    d = ImageDraw.Draw(masks['walkable'])
    for area in spec.get('walkableAreas', []):
        i = int(area['id'])
        if not 1 <= i < room.main['walk_max']:
            raise SystemExit(f'walkable area id {i} out of range')
        rects(d, area['rectangles'], i, (w, h), f'walkable area {i}')
        if 'minScale' in area or 'maxScale' in area:
            lo, hi = int(area['minScale']), int(area['maxScale'])
            if not 5 <= lo <= hi <= 200:
                raise SystemExit('scaling needs 5 <= minScale <= maxScale <= 200')
            walk[0][i], walk[2][i] = lo - 100, hi - 100   # far (top) and near (bottom), stored as offset from 100 %
    for i in range(room.main['walk_max']):   # top/bottom of each area, as the editor computes them
        box = masks['walkable'].point(lambda v, i=i: 255 if v == i else 0).getbbox() if i else None
        walk[3][i], walk[4][i] = (box[1] * res, (box[3] - 1) * res) if box else ((h, 0) if i else (0, h - 1))
    # hotspots
    names = set()
    count = len(room.hotspots)
    room.hotspots = [Hotspot((0, 0), '', 'hHotspot0' if i == 0 else f'hHotspot{i}', [''] * len(room.hotspots[0].events)) for i in range(count)]
    room.hotspots[0].script_name = 'hHotspot0'
    d = ImageDraw.Draw(masks['hotspot'])
    for hs in spec.get('hotspots', []):
        i = int(hs['id'])
        if not 1 <= i < count:
            raise SystemExit(f'hotspot id {i} out of range 1..{count - 1}')
        if not re.fullmatch(r'h[A-Za-z0-9_]+', hs['name']) or hs['name'] in names:
            raise SystemExit(f'hotspot names must be unique identifiers starting with h: {hs["name"]}')
        names.add(hs['name'])
        for r in hs['rectangles']:
            box = masks['hotspot'].crop((r['x1'], r['y1'], r['x2'] + 1, r['y2'] + 1))
            if box.getextrema()[1] != 0:
                raise SystemExit(f'{hs["name"]}: overlaps another hotspot')
        rects(d, hs['rectangles'], i, (w, h), hs['name'])
        spot = room.hotspots[i]
        spot.name, spot.script_name = hs['description'], hs['name']
        if 'walkTo' in hs:
            spot.walk_to = (int(hs['walkTo']['x']), int(hs['walkTo']['y']))
        if hs.get('anyClick'):
            spot.events[HOTSPOT_EVENT_NAMES.index('AnyClick')] = hs['name'] + '_AnyClick'
    # room events
    room.events = [''] * len(ROOM_EVENT_NAMES)
    for name, fn in spec.get('roomEvents', {}).items():
        if name not in ROOM_EVENT_NAMES:
            raise SystemExit(f'unknown room event {name}; known: {", ".join(ROOM_EVENT_NAMES)}')
        if not re.fullmatch(r'[A-Za-z_]\w*', fn):
            raise SystemExit(f'not a script identifier: {fn}')
        room.events[ROOM_EVENT_NAMES.index(name)] = fn
    e = spec.get('edges', {})
    room.main['edges'] = [int(e.get('top', 0)), int(e.get('bottom', h - 1)), int(e.get('left', 0)), int(e.get('right', w - 1))]
    # walk-behinds: a PNG whose pixel values are area ids (0 = none), plus a baseline per area.
    # A character whose feet (baseline) are above an area's baseline is drawn behind it.
    if spec.get('walkBehindMask'):
        wb = img(spec['walkBehindMask']).convert('L')
        full = Image.new('L', (w, h), 0)
        full.paste(wb.crop((0, 0, min(w, wb.width), min(h, wb.height))), (0, 0))
        masks['walkbehind'] = full
    baselines = room.main['walkbehind_baselines']
    if 'walkBehindBaselines' in spec or spec.get('walkBehindMask'):
        baselines[:] = [0] * len(baselines)
    for area, y in (spec.get('walkBehindBaselines') or {}).items():
        a = int(area)
        if not 1 <= a < len(baselines):
            raise SystemExit(f'walk-behind area {a} out of range 1..{len(baselines) - 1}')
        baselines[a] = int(y)
    for k, im in masks.items():
        room.masks[k] = im
    room.edited.add('main')


def handlers(room):
    out = [(fn, 'function {}()') for fn in room.events if fn]
    out += [(fn, 'function {}(Hotspot *theHotspot, CursorMode mode)') for h in room.hotspots for fn in h.events if fn]
    return out


def write_stubs(script, room, description):
    text = script.read_text(encoding='utf-8-sig') if script.exists() else f'// Room script: {description}\r\n'
    added = []
    for fn, sig in handlers(room):
        if not re.search(rf'\bfunction\s+{fn}\s*\(', text):
            text += f'\r\n{sig.format(fn)}\r\n{{\r\n}}\r\n'
            added.append(fn)
    script.write_text(text.replace('\r\n', '\n').replace('\n', '\r\n'), encoding='utf-8', newline='')
    return added


def register(project, number, description):
    agf = project / 'Game.agf'
    raw = agf.read_bytes()
    text = raw.decode('utf-8-sig')
    rooms = text[text.index('<Rooms>'):text.index('</Rooms>')]
    if re.search(rf'<UnloadedRoom>.*?<Number>{number}</Number>.*?</UnloadedRoom>', rooms, re.S):
        return False
    nl = '\r\n' if '\r\n' in text else '\n'
    desc = description.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    entry = f'<UnloadedRoom><Description>{desc}</Description><Number>{number}</Number></UnloadedRoom>'
    if '<UnloadedRooms />' in text:
        text = text.replace('<UnloadedRooms />', f'<UnloadedRooms>{nl}          {entry}{nl}        </UnloadedRooms>', 1)
    else:
        i = text.index('</UnloadedRooms>')
        text = text[:i] + entry + text[i:]
    agf.write_bytes(raw[:3] * raw.startswith(b'\xef\xbb\xbf') + text.encode('utf-8'))
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    c = {n: sub.add_parser(n) for n in ('create', 'update', 'info')}
    for s in c.values():
        s.add_argument('--project', type=Path, default=Path('.'))
    for n in ('create', 'update'):
        c[n].add_argument('--spec', type=Path, required=True)
    c['info'].add_argument('--room', type=int, required=True)
    a = p.parse_args()
    project = a.project.resolve()
    if a.cmd == 'info':
        return subprocess.call([sys.executable, str(Path(__file__).parent / 'roomfile.py'), 'info', str(project / f'room{a.room}.crm')])
    if editor_open():
        raise SystemExit('Close the AGS editor first.')
    spec = json.loads(a.spec.read_text(encoding='utf-8-sig'))
    n = int(spec['number'])
    crm, asc = project / f'room{n}.crm', project / f'room{n}.asc'
    if a.cmd == 'create':
        if crm.exists() or asc.exists():
            raise SystemExit(f'room{n} already exists; use update')
        room = Room.read(TEMPLATE)
        game_id = re.search(r'<UniqueID>(\d+)</UniqueID>', (project / 'Game.agf').read_text(encoding='utf-8-sig'))
        if game_id:
            room.main['game_id'] = int(game_id.group(1))
    else:
        if not crm.exists():
            raise SystemExit(f'room{n}.crm does not exist; use create')
        backup = project / '.room-backups' / time.strftime('%Y%m%d-%H%M%S')
        backup.mkdir(parents=True, exist_ok=True)
        shutil.copy2(crm, backup / crm.name)
        room = Room.read(crm)
    apply_spec(room, spec, a.spec.resolve().parent)
    room.write(crm)
    added = write_stubs(asc, room, spec.get('description', f'room {n}'))
    registered = register(project, n, spec.get('description', f'Room {n}'))
    check = Room.read(crm)
    print(f'{a.cmd}: room{n}.crm {check.width}x{check.height}, {len(check.backgrounds)} frame(s), '
          f'{sum(1 for h in check.hotspots[1:] if h.name)} hotspot(s); registered in Game.agf: {registered}; '
          f'stubs added to room{n}.asc: {", ".join(added) or "none"}.')
    print('Compile to check; the compiled script is rebuilt from the .asc.')


if __name__ == '__main__':
    sys.exit(main())
