#!/usr/bin/env python3
"""Read and write AGS 3.6.3 room files (.crm, room version 36315) in pure Python.

Format from AGS 3.6.3 Common/game/room_file.cpp (WriteRoomData and the block writers),
with sizes confirmed against rooms written by the AGS 3.6.3 editor. Blocks this module
does not edit (compiled script, properties, string options, 3.6.3 object extension) are
kept as raw bytes, so an unedited room is rewritten byte for byte.

    room = Room.read('room1.crm')
    room.backgrounds[0] -> PIL image;  room.masks['hotspot'] -> PIL 'L' image (values = ids)
    room.hotspots[1].name, .script_name, .walk_to, .events (list; index 5 = AnyClick)
    room.events (room events, index: 0-3 leave edges, 4 FirstLoad, 5 Load, 6 RepExec, 7 AfterFadeIn, 8 Leave, 9 Unload)
    room.write('room1.crm')

The compiled script block is dropped when a room is edited (AGS recompiles it from roomN.asc
at the next build); pass keep_script=True to keep it.

    python tools/ags/roomfile.py info room1.crm
    python tools/ags/roomfile.py verify room1.crm     # parse + rewrite, byte-compare
    python tools/ags/roomfile.py export room1.crm --output dir   # backgrounds and masks as PNG
"""
import argparse
import io
import struct
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spritefile import Sprite, SpriteFile, rle_decode, rle_encode, STORE_OPTIMIZE, DEFLATE  # noqa: E402

ROOM_VERSION = 36315
BLK_MAIN, BLK_COMPSCRIPT3, BLK_OBJNAMES, BLK_ANIMBG, BLK_PROPS, BLK_OBJSCNAMES = 1, 7, 5, 6, 8, 9
MASKS = ('region', 'walkable', 'walkbehind', 'hotspot')   # order in the main block
ROOM_EVENT_NAMES = ('LeaveLeft', 'LeaveRight', 'LeaveBottom', 'LeaveTop', 'FirstLoad', 'Load', 'RepExec', 'AfterFadeIn', 'Leave', 'Unload')
HOTSPOT_EVENT_NAMES = ('WalkOn', 'Look', 'Interact', 'UseInv', 'Talk', 'AnyClick', 'MouseMove', 'PickUp', 'Mode8', 'Mode9')


class Reader:
    def __init__(self, data):
        self.d, self.p = data, 0

    def take(self, n):
        b = self.d[self.p:self.p + n]
        if len(b) != n:
            raise ValueError('room file ends early')
        self.p += n
        return b

    def i8(self): return struct.unpack('<b', self.take(1))[0]
    def u8(self): return self.take(1)[0]
    def i16(self): return struct.unpack('<h', self.take(2))[0]
    def i32(self): return struct.unpack('<i', self.take(4))[0]
    def arr16(self, n): return list(struct.unpack(f'<{n}h', self.take(2 * n)))
    def arr32(self, n): return list(struct.unpack(f'<{n}i', self.take(4 * n)))

    def string(self):
        n = self.i32()
        return self.take(n).decode('utf-8') if n > 0 else ''

    def cstring(self):
        end = self.d.index(bytes(1), self.p)
        s = self.d[self.p:end].decode('utf-8'); self.p = end + 1
        return s

    def events(self):
        # interaction event function names: int32 count, then null-terminated strings
        return [self.cstring() for _ in range(self.i32())]


class Writer:
    def __init__(self):
        self.b = io.BytesIO()

    def raw(self, b): self.b.write(b)
    def i8(self, v): self.raw(struct.pack('<b', v))
    def u8(self, v): self.raw(struct.pack('<B', v))
    def i16(self, v): self.raw(struct.pack('<h', v))
    def i32(self, v): self.raw(struct.pack('<i', v))
    def arr16(self, vs): self.raw(struct.pack(f'<{len(vs)}h', *vs))
    def arr32(self, vs): self.raw(struct.pack(f'<{len(vs)}i', *vs))

    def string(self, s):
        b = s.encode('utf-8')
        self.i32(len(b)); self.raw(b)

    def events(self, names):
        self.i32(len(names))
        for n in names:
            self.raw(n.encode('utf-8') + bytes(1))

    def value(self): return self.b.getvalue()


def read_record(r):
    """A sprite record as in sprite files v12 (backgrounds)."""
    start = r.p
    bpp, sformat, pal, comp = r.take(4)
    w, h = r.i16(), r.i16()
    k = {32: 3, 33: 4, 34: 2}.get(sformat)
    if k:
        r.take((pal + 1) * k)
    r.take(r.i32())
    raw = r.d[start:r.p]
    f = SpriteFile.read_bytes(b'\x0c\x00 Sprite File \x00\x00\x00\x00\x00' + struct.pack('<iB3x', 0, STORE_OPTIMIZE) + raw)
    return f.sprites[0], raw


def read_mask(r):
    w, h = r.i16(), r.i16()
    if w <= 0 or h <= 0:
        return None
    start = r.p
    # RLE stream of exactly w*h bytes; decode to find its length
    out, n = bytearray(), w * h
    while len(out) < n:
        c = r.i8()
        if c == -128:
            c = 0
        if c < 0:
            out += r.take(1) * (1 - c)
        else:
            out += r.take(c + 1)
    r.take(768)  # palette (zeros from the editor)
    return Image.frombytes('L', (w, h), bytes(out[:n]))


def write_mask(wr, im):
    wr.i16(im.width); wr.i16(im.height)
    wr.raw(rle_encode(im.tobytes(), 1))
    wr.raw(b'\x00' * 768)


@dataclass
class Hotspot:
    walk_to: tuple
    name: str
    script_name: str
    events: list = field(default_factory=list)


@dataclass
class Room:
    version: int = ROOM_VERSION
    main: dict = field(default_factory=dict)          # every main-block field not modelled below
    hotspots: list = field(default_factory=list)      # index = hotspot id (0 = none)
    events: list = field(default_factory=list)        # room event function names
    backgrounds: list = field(default_factory=list)   # PIL images, frame 0 first
    bg_raw: list = field(default_factory=list)        # stored records (kept while unedited)
    bg_anim_speed: int = 5
    bg_shared_palette: list = field(default_factory=list)
    masks: dict = field(default_factory=dict)
    mask_raw: dict = field(default_factory=dict)
    blocks: list = field(default_factory=list)        # (id or name, raw bytes) for blocks kept as-is
    edited: set = field(default_factory=set)

    @property
    def width(self): return self.main['width']

    @property
    def height(self): return self.main['height']

    @classmethod
    def read(cls, path):
        data = Path(path).read_bytes()
        version, = struct.unpack_from('<H', data, 0)
        if version != ROOM_VERSION:
            raise ValueError(f'{path}: room version {version}; only {ROOM_VERSION} (AGS 3.6.3) is supported')
        room, p = cls(version), 2
        while True:
            bid = data[p]
            if bid == 0xFF:
                break
            if bid == 0:
                key = data[p + 1:p + 17].split(b'\0')[0].decode('ascii'); hdr = 17
            else:
                key, hdr = bid, 1
            length, = struct.unpack_from('<q', data, p + hdr)
            body = data[p + hdr + 8:p + hdr + 8 + length]
            if key == BLK_MAIN:
                room.parse_main(body)
            elif key == BLK_ANIMBG:
                room.parse_animbg(body)
            else:
                room.blocks.append((key, body))
            p += hdr + 8 + length
        return room

    def parse_main(self, body):
        r, m = Reader(body), self.main
        m['bpp'] = r.i32()
        m['walkbehind_baselines'] = r.arr16(r.i16())
        n = r.i32()
        walk = [(r.i16(), r.i16()) for _ in range(n)]
        names = [r.string() for _ in range(n)]
        scripts = [r.string() for _ in range(n)]
        self.hotspots = [Hotspot(walk[i], names[i], scripts[i]) for i in range(n)]
        m['legacy_poly'] = r.i32()
        m['edges'] = r.arr16(4)
        nobj = r.i16()
        m['objects'] = [r.take(10) for _ in range(nobj)]
        m['legacy_vars'] = r.i32()
        nreg = r.i32(); m['region_max'] = nreg
        self.events = r.events()
        for h in self.hotspots:
            h.events = r.events()
        m['object_events'] = [r.events() for _ in range(nobj)]
        m['region_events'] = [r.events() for _ in range(nreg)]
        m['object_baselines'] = r.arr32(nobj)
        m['width'], m['height'] = r.i16(), r.i16()
        m['object_flags'] = r.arr16(nobj)
        m['mask_resolution'] = r.i16()
        nwalk = r.i32(); m['walk_max'] = nwalk
        m['walk_arrays'] = [r.arr16(nwalk) for _ in range(5)]   # scaling far, player view, scaling near, top, bottom
        m['password'] = r.take(11)
        m['options'] = r.take(6)
        m['options_reserved'] = r.take(4)
        nmsg = r.i16(); m['game_id'] = r.i32()
        if nmsg:
            raise ValueError('room messages (legacy, encrypted) are not supported')
        m['legacy_anims'] = r.i16()
        m['walk_views'] = r.arr16(nwalk)
        m['region_light'] = r.arr16(nreg)
        m['region_tint'] = r.arr32(nreg)
        sprite, raw = read_record(r)
        self.backgrounds = [sprite.to_image(key_transparent=False).convert('RGB')]
        self.bg_raw = [raw]
        for name in MASKS:
            start = r.p
            self.masks[name] = read_mask(r)
            self.mask_raw[name] = r.d[start:r.p]
        if r.p != len(body):
            raise ValueError(f'main block: {len(body) - r.p} bytes not understood')

    def parse_animbg(self, body):
        r = Reader(body)
        count, self.bg_anim_speed = r.u8(), r.u8()
        self.bg_shared_palette = list(r.take(count))
        for _ in range(count - 1):
            sprite, raw = read_record(r)
            self.backgrounds.append(sprite.to_image(key_transparent=False).convert('RGB'))
            self.bg_raw.append(raw)

    # ---------------------------------------------------------- editing helpers

    def set_background(self, frame, image):
        image = image.convert('RGB')
        if image.size != (self.width, self.height):
            raise ValueError(f'background must be {self.width}x{self.height}')
        while len(self.backgrounds) <= frame:
            self.backgrounds.append(None); self.bg_raw.append(None); self.bg_shared_palette.append(0)
        self.backgrounds[frame] = image
        self.bg_raw[frame] = None
        self.edited.add('main')

    def set_mask(self, name, image):
        old = self.masks[name]
        if image.size != old.size:
            raise ValueError(f'{name} mask must be {old.size}')
        self.masks[name] = image.convert('L')
        self.mask_raw[name] = None
        self.edited.add('main')

    # ---------------------------------------------------------- writing

    def encode_background(self, i):
        if self.bg_raw[i] is not None:
            return self.bg_raw[i]
        sprite = Sprite.from_image(self.backgrounds[i].convert('RGBA'), 16 if self.main['bpp'] == 2 else 32)
        if self.main['bpp'] == 2:
            # backgrounds are opaque; undo the key nudge (no transparency in a background)
            pass
        return SpriteFile.encode(sprite, DEFLATE, STORE_OPTIMIZE)

    def main_bytes(self):
        w, m = Writer(), self.main
        w.i32(m['bpp'])
        w.i16(len(m['walkbehind_baselines'])); w.arr16(m['walkbehind_baselines'])
        w.i32(len(self.hotspots))
        for h in self.hotspots:
            w.i16(h.walk_to[0]); w.i16(h.walk_to[1])
        for h in self.hotspots:
            w.string(h.name)
        for h in self.hotspots:
            w.string(h.script_name)
        w.i32(m['legacy_poly'])
        w.arr16(m['edges'])
        w.i16(len(m['objects']))
        for o in m['objects']:
            w.raw(o)
        w.i32(m['legacy_vars'])
        w.i32(m['region_max'])
        w.events(self.events)
        for h in self.hotspots:
            w.events(h.events)
        for e in m['object_events'] + m['region_events']:
            w.events(e)
        w.arr32(m['object_baselines'])
        w.i16(m['width']); w.i16(m['height'])
        w.arr16(m['object_flags'])
        w.i16(m['mask_resolution'])
        w.i32(m['walk_max'])
        for a in m['walk_arrays']:
            w.arr16(a)
        w.raw(m['password']); w.raw(m['options']); w.raw(m['options_reserved'])
        w.i16(0); w.i32(m['game_id'])
        w.i16(m['legacy_anims'])
        w.arr16(m['walk_views'])
        w.arr16(m['region_light'])
        w.arr32(m['region_tint'])
        w.raw(self.encode_background(0))
        for name in MASKS:
            if self.mask_raw.get(name) is not None:
                w.raw(self.mask_raw[name])
            else:
                write_mask(w, self.masks[name])
        return w.value()

    def animbg_bytes(self):
        w = Writer()
        w.u8(len(self.backgrounds)); w.u8(self.bg_anim_speed)
        w.raw(bytes(self.bg_shared_palette[:len(self.backgrounds)]))
        for i in range(1, len(self.backgrounds)):
            w.raw(self.encode_background(i))
        return w.value()

    def to_bytes(self, keep_script=None):
        if keep_script is None:
            keep_script = not self.edited
        out = Writer()
        out.raw(struct.pack('<H', self.version))

        def block(key, body):
            if isinstance(key, int):
                out.u8(key)
            else:
                out.u8(0); out.raw(key.encode('ascii').ljust(16, b'\0'))
            out.raw(struct.pack('<q', len(body))); out.raw(body)

        block(BLK_MAIN, self.main_bytes())
        kept = dict(self.blocks)
        order = [BLK_COMPSCRIPT3, BLK_OBJNAMES, BLK_OBJSCNAMES, BLK_ANIMBG, BLK_PROPS, 'ext_sopts', 'v363_objects']
        for key in order:
            if key == BLK_ANIMBG:
                if len(self.backgrounds) > 1:
                    block(BLK_ANIMBG, self.animbg_bytes())
            elif key == BLK_COMPSCRIPT3 and not keep_script:
                continue
            elif key in kept:
                block(key, kept[key])
        unknown = [k for k in kept if k not in order]
        for key in unknown:
            block(key, kept[key])
        out.u8(0xFF)
        return out.value()

    def write(self, path, keep_script=None):
        path = Path(path)
        tmp = path.with_suffix('.crm.tmp')
        tmp.write_bytes(self.to_bytes(keep_script))
        tmp.replace(path)


def _read_bytes(cls, data):
    tmp = io.BytesIO(data)
    import tempfile, os
    fd, name = tempfile.mkstemp(suffix='.spr'); os.close(fd)
    try:
        Path(name).write_bytes(data)
        return cls.read(name)
    finally:
        os.unlink(name)


SpriteFile.read_bytes = classmethod(_read_bytes)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    for n in ('info', 'verify', 'export'):
        s = sub.add_parser(n); s.add_argument('file', type=Path)
        if n == 'export':
            s.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    room = Room.read(a.file)
    if a.cmd == 'info':
        print(f'{a.file}: {room.width}x{room.height}, {room.main["bpp"] * 8}-bit, {len(room.backgrounds)} background frame(s), mask resolution 1:{room.main["mask_resolution"]}')
        print('room events:', {ROOM_EVENT_NAMES[i]: n for i, n in enumerate(room.events) if n})
        for i, h in enumerate(room.hotspots):
            if i and (h.name or any(h.events)):
                print(f'hotspot {i} {h.script_name} "{h.name}" walk-to {h.walk_to} events', {HOTSPOT_EVENT_NAMES[j]: n for j, n in enumerate(h.events) if n})
        print('blocks kept as-is:', [k for k, _ in room.blocks])
    elif a.cmd == 'export':
        a.output.mkdir(parents=True, exist_ok=True)
        for i, im in enumerate(room.backgrounds):
            im.save(a.output / f'background-{i}.png')
        for name, im in room.masks.items():
            if im is not None:
                im.point(lambda v: min(255, v * 17)).save(a.output / f'mask-{name}.png')
        print(f'Exported to {a.output} (masks brightened x17 for viewing)')
    else:
        same = room.to_bytes() == a.file.read_bytes()
        room.edited.add('main')
        room.bg_raw = [None] * len(room.bg_raw)
        room.mask_raw = {k: None for k in room.mask_raw}
        again = Room.read_bytes(room.to_bytes(keep_script=True))
        pix = all(a_.tobytes() == b_.tobytes() for a_, b_ in zip(Room.read(a.file).backgrounds, again.backgrounds))
        msk = all((Room.read(a.file).masks[k].tobytes() == again.masks[k].tobytes()) for k in MASKS if again.masks[k] is not None)
        print(f'byte-identical rewrite: {same}; re-encoded backgrounds identical: {pix}; masks identical: {msk}')
        return 0 if same and pix and msk else 1


def _room_read_bytes(cls, data):
    import tempfile, os
    fd, name = tempfile.mkstemp(suffix='.crm'); os.close(fd)
    try:
        Path(name).write_bytes(data)
        return cls.read(name)
    finally:
        os.unlink(name)


Room.read_bytes = classmethod(_room_read_bytes)

if __name__ == '__main__':
    sys.exit(main())
