#!/usr/bin/env python3
"""Read and write AGS sprite files (acsprset.spr) in pure Python (standard library + Pillow).

Format: AGS 3.6.3 Common/ac/spritefile.cpp and Common/gfx/sprite_data_fmt.cpp (versions 4-12
read; version 12 written). No AGS installation or 32-bit Windows PowerShell needed.

Library:
    sf = SpriteFile.read('acsprset.spr')
    img = sf.sprites[12].to_image()                 # PIL RGBA; AGS key colour becomes transparent
    sf.sprites[300] = Sprite.from_image(img, depth=16)
    sf.write('acsprset.spr')                         # also removes the stale sprindex.dat

Command line:
    python tools/ags/spritefile.py info acsprset.spr
    python tools/ags/spritefile.py export acsprset.spr --output dir [--slots 1,2,5-9]
    python tools/ags/spritefile.py verify acsprset.spr     # read + rewrite in memory, byte-compare

The matching Game.agf <Sprite> entries (Width, Height, ColorDepth, AlphaChannel) are kept by
tools/ags/sprites.py, which uses this module.
"""
import argparse
import struct
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

SIGNATURE = b' Sprite File '
NONE, RLE, LZW, DEFLATE = 0, 1, 2, 3
PAL_RGB888, PAL_ARGB8888, PAL_RGB565 = 32, 33, 34
PAL_BYTES = {PAL_RGB888: 3, PAL_ARGB8888: 4, PAL_RGB565: 2}
PAL_FOR_BPP = {2: PAL_RGB565, 3: PAL_RGB888, 4: PAL_ARGB8888}
STORE_OPTIMIZE = 0x01
KEY16 = 0xF81F            # AGS transparent colour in 16-bit (magenta)
KEY32 = 0x00FF00FF        # in 32-bit, without alpha channel


# ---------------------------------------------------------------- compression codecs

def rle_decode(data, size, unit):
    """PackBits-like RLE on units of 1, 2 or 4 bytes (cunpackbitl/16/32)."""
    out = bytearray()
    pos, want = 0, size * unit
    while len(out) < want and pos < len(data):
        c = data[pos] - 256 if data[pos] > 127 else data[pos]
        pos += 1
        if c == -128:
            c = 0
        if c < 0:
            out += data[pos:pos + unit] * (1 - c)
            pos += unit
        else:
            n = (c + 1) * unit
            out += data[pos:pos + n]
            pos += n
    return bytes(out[:want])


def rle_encode(raw, unit):
    """Inverse of rle_decode, following AGS's cpackbitl (runs and literals of up to 127 units)."""
    units = [raw[i:i + unit] for i in range(0, len(raw), unit)]
    size, cnt, out = len(units), 0, bytearray()
    while cnt < size:
        i, j = cnt, cnt + 1
        jmax = min(i + 126, size - 1)
        if i == size - 1:
            out += b'\x00' + units[i]; cnt += 1
        elif units[i] == units[j]:
            while j < jmax and units[j] == units[j + 1]:
                j += 1
            out += struct.pack('<b', i - j) + units[i]; cnt += j - i + 1
        else:
            while j < jmax and units[j] != units[j + 1]:
                j += 1
            out += struct.pack('<b', j - i) + b''.join(units[i:j + 1]); cnt += j - i + 1
    return bytes(out)


def lzw_decode(data, size):
    """AGS 'LZW' is LZSS: 4096-byte ring starting at 4080, LSB-first flag bytes, 2-byte LE match tokens."""
    if size < 16:
        return bytes(data[:size])
    ring = bytearray(4096)
    r, pos, out = 4080, 0, bytearray()
    while pos < len(data) and len(out) < size:
        flags = data[pos]; pos += 1
        for bit in range(8):
            if pos >= len(data) or len(out) >= size:
                break
            if flags & (1 << bit):
                tok = data[pos] | (data[pos + 1] << 8); pos += 2
                length = ((tok >> 12) & 15) + 3
                j = (r - (tok & 0xFFF) - 1) & 0xFFF
                for _ in range(length):
                    ch = ring[j]; j = (j + 1) & 0xFFF
                    out.append(ch); ring[r] = ch; r = (r + 1) & 0xFFF
            else:
                ch = data[pos]; pos += 1
                out.append(ch); ring[r] = ch; r = (r + 1) & 0xFFF
    return bytes(out[:size])


# ---------------------------------------------------------------- sprites

@dataclass
class Sprite:
    bpp: int                     # bytes per pixel of the sprite: 1, 2, 3 or 4
    width: int
    height: int
    pixels: bytes                # decoded, w*h*bpp, rows top to bottom, little-endian pixels
    compress: int = NONE         # how it was stored (kept on write unless overridden)
    raw_record: bytes = field(default=None, repr=False)  # original record bytes, for exact rewrites

    @property
    def depth(self):
        return self.bpp * 8

    def to_image(self, key_transparent=True, palette=None):
        """PIL RGBA. With key_transparent, AGS's magenta key becomes alpha 0 (16-bit, and 32-bit sprites without alpha)."""
        w, h, px = self.width, self.height, self.pixels
        if self.bpp == 2:
            im = Image.frombytes('RGB', (w, h), px, 'raw', 'BGR;16').convert('RGBA')
            if key_transparent:
                keys = [i for i in range(0, len(px), 2) if px[i] == 0x1F and px[i + 1] == 0xF8]
                a = bytearray(b'\xff' * (w * h))
                for i in keys:
                    a[i // 2] = 0
                im.putalpha(Image.frombytes('L', (w, h), bytes(a)))
            return im
        if self.bpp == 4:
            im = Image.frombytes('RGBA', (w, h), px, 'raw', 'BGRA')
            return im
        if self.bpp == 3:
            return Image.frombytes('RGB', (w, h), px, 'raw', 'BGR').convert('RGBA')
        im = Image.frombytes('P', (w, h), px)
        if palette:
            im.putpalette(palette)
        return im.convert('RGBA')

    @classmethod
    def from_image(cls, image, depth=16, alpha_threshold=128):
        """A sprite at the game's colour depth. 16-bit: pixels with alpha < threshold become the
        magenta key; real magenta is nudged so it stays visible. 32-bit keeps the alpha channel."""
        im = image.convert('RGBA')
        w, h = im.size
        if depth == 32:
            return cls(4, w, h, im.tobytes('raw', 'BGRA'))
        if depth != 16:
            raise ValueError('depth must be 16 or 32')
        rgba = im.tobytes()
        out = bytearray(w * h * 2)
        for i in range(w * h):
            r, g, b, a = rgba[4 * i:4 * i + 4]
            if a < alpha_threshold:
                v = KEY16
            else:
                v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
                if v == KEY16:
                    v = 0xF81E
            out[2 * i] = v & 0xFF; out[2 * i + 1] = v >> 8
        return cls(2, w, h, bytes(out))


# ---------------------------------------------------------------- file

@dataclass
class SpriteFile:
    version: int = 12
    compress: int = NONE
    file_id: int = 0
    store_flags: int = STORE_OPTIMIZE
    sprites: dict = field(default_factory=dict)   # slot -> Sprite (missing = empty)

    @property
    def topmost(self):
        return max(self.sprites) if self.sprites else 0

    @classmethod
    def read(cls, path):
        data = Path(path).read_bytes()
        version, = struct.unpack_from('<h', data, 0)
        if data[2:15] != SIGNATURE or not 4 <= version <= 12:
            raise ValueError(f'{path}: not an AGS sprite file (version {version})')
        pos = 15
        f = cls(version=version)
        if version < 5:
            f.compress = NONE; pos += 768
        elif version == 5:
            f.compress = RLE
        else:
            f.compress = data[pos]; f.file_id, = struct.unpack_from('<i', data, pos + 1); pos += 5
        if version < 11:
            topmost, = struct.unpack_from('<H', data, pos); pos += 2
        else:
            topmost, = struct.unpack_from('<i', data, pos); pos += 4
        if version >= 12:
            f.store_flags = data[pos]; pos += 4
        for slot in range(topmost + 1):
            start = pos
            bpp = data[pos]
            if version >= 12:
                sformat = data[pos + 1]
                if bpp == 0:
                    pos += 2; continue
                pal_count = data[pos + 2] + 1
                comp = data[pos + 3]
                w, h = struct.unpack_from('<hh', data, pos + 4); pos += 8
                palette = None
                if sformat in PAL_BYTES:
                    k = PAL_BYTES[sformat]
                    palette = [data[pos + i * k:pos + (i + 1) * k] for i in range(pal_count)]
                    pos += pal_count * k
                length, = struct.unpack_from('<I', data, pos); pos += 4
            else:
                pos += 2
                if bpp == 0:
                    continue
                w, h = struct.unpack_from('<hh', data, pos); pos += 4
                comp, sformat, palette = f.compress, 0, None
                if comp != NONE:
                    length, = struct.unpack_from('<I', data, pos); pos += 4
                else:
                    length = w * h * bpp
            block = data[pos:pos + length]; pos += length
            unit = 1 if palette else bpp
            count = w * h
            if comp == NONE:
                raw = bytes(block)
            elif comp == RLE:
                raw = rle_decode(block, count, unit)
            elif comp == LZW:
                raw = lzw_decode(block, count * unit)
            elif comp == DEFLATE:
                raw = zlib.decompress(block)
            else:
                raise ValueError(f'slot {slot}: unknown compression {comp}')
            if palette:
                raw = b''.join(palette[i] for i in raw)
            f.sprites[slot] = Sprite(bpp, w, h, raw, comp, data[start:pos])
        return f

    @staticmethod
    def encode(sprite, compress, store_flags):
        bpp, w, h = sprite.bpp, sprite.width, sprite.height
        block, sformat, palette, unit = sprite.pixels, 0, [], bpp
        if store_flags & STORE_OPTIMIZE and bpp > 1:
            colours = {}
            px = [sprite.pixels[i:i + bpp] for i in range(0, len(sprite.pixels), bpp)]
            for p in px:
                if p not in colours:
                    colours[p] = len(colours)
                    if len(colours) > 256:
                        break
            if len(colours) <= 256 and len(sprite.pixels) > w * h + len(colours) * bpp:
                palette = list(colours)
                block = bytes(colours[p] for p in px)
                sformat, unit = PAL_FOR_BPP[bpp], 1
        if compress == RLE:
            block = rle_encode(block, unit)
        elif compress == DEFLATE:
            block = zlib.compress(block)
        elif compress != NONE:
            raise ValueError('writing supports compression none, RLE or deflate')
        head = struct.pack('<BBBBhh', bpp, sformat, (len(palette) - 1) if palette else 0, compress, w, h)
        return head + b''.join(palette) + struct.pack('<I', len(block)) + block

    def to_bytes(self, compress=None, keep_unchanged=True):
        """Version 12 bytes. Unchanged sprites read from a v12 file are copied byte for byte."""
        comp = self.compress if compress is None else compress
        if comp == LZW:
            comp = DEFLATE   # no LZSS encoder here; the engine reads deflate equally
        out = bytearray(struct.pack('<h', 12) + SIGNATURE + struct.pack('<Bi', comp, self.file_id))
        out += struct.pack('<iB3x', self.topmost, self.store_flags)
        for slot in range(self.topmost + 1):
            s = self.sprites.get(slot)
            if s is None:
                out += b'\x00\x00'
            elif keep_unchanged and s.raw_record is not None and self.version == 12:
                out += s.raw_record
            else:
                out += self.encode(s, comp, self.store_flags)
        return bytes(out)

    def write(self, path, compress=None):
        path = Path(path)
        data = self.to_bytes(compress)
        tmp = path.with_suffix('.spr.tmp')
        tmp.write_bytes(data)
        tmp.replace(path)
        index = path.parent / 'sprindex.dat'   # the index must match the file ID; AGS rebuilds it
        if index.exists():
            index.unlink()


def parse_slots(text):
    slots = set()
    for part in text.split(','):
        a, _, b = part.partition('-')
        slots.update(range(int(a), int(b or a) + 1))
    return slots


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    for name in ('info', 'export', 'verify'):
        s = sub.add_parser(name); s.add_argument('file', type=Path)
        if name == 'export':
            s.add_argument('--output', type=Path, required=True)
            s.add_argument('--slots')
            s.add_argument('--keep-key', action='store_true', help='leave the magenta key opaque')
    a = p.parse_args()
    f = SpriteFile.read(a.file)
    if a.cmd == 'info':
        from collections import Counter
        print(f'version {f.version}, compression {f.compress}, store flags {f.store_flags}, {len(f.sprites)} sprites, topmost slot {f.topmost}')
        print('depths:', dict(Counter(s.depth for s in f.sprites.values())))
        print('stored compression:', dict(Counter(s.compress for s in f.sprites.values())))
    elif a.cmd == 'export':
        a.output.mkdir(parents=True, exist_ok=True)
        wanted = parse_slots(a.slots) if a.slots else None
        n = 0
        for slot, s in f.sprites.items():
            if wanted is None or slot in wanted:
                s.to_image(key_transparent=not a.keep_key).save(a.output / f'sprite-{slot}.png'); n += 1
        print(f'Exported {n} sprites to {a.output}')
    else:
        same = f.to_bytes() == a.file.read_bytes()
        # re-encode every sprite (no raw copies) and decode again: pixels must survive
        data = f.to_bytes(keep_unchanged=False)
        tmp = a.file.with_suffix('.verify.tmp'); tmp.write_bytes(data)
        try:
            g = SpriteFile.read(tmp)
        finally:
            tmp.unlink()
        bad = [k for k in f.sprites if g.sprites.get(k) is None or g.sprites[k].pixels != f.sprites[k].pixels]
        print(f'byte-identical rewrite: {same}; re-encoded pixels identical: {not bad} {bad[:10]}')
        return 0 if same and not bad else 1


if __name__ == '__main__':
    sys.exit(main())
