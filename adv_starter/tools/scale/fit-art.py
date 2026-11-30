#!/usr/bin/env python3
"""Fit delivered art to the game: crop/scale, reduce to the game's colour depth, harden alpha.

Single image (e.g. a ChatGPT download, following its art-handoff sizing plan):
  python tools/scale/fit-art.py one --input dl.png --width 960 --height 480 --output assets/game/rooms/x.png [--tiles 2]
Whole tree (e.g. art made for a larger canvas), mirroring folders:
  python tools/scale/fit-art.py tree --input assets/characters --scale 0.75 --output assets/game/characters

For 16-bit games (default --depth 16) colours are reduced to RGB565 with
Floyd-Steinberg dithering, so AGS does not band them on import, and alpha is
made hard (0 or 255) because AGS only blends alpha in 32-bit games; semi-
transparent edge pixels above --alpha-threshold become opaque. Files whose
name contains 'master' or 'reference', and folders named 'masters', 'drafts'
or 'rejected', are skipped in tree mode. Each output gets a sibling
*.fit.json recording source, hash, operation and settings. Originals are never
changed.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from PIL import Image

SKIP_DIRS = {'masters', 'drafts', 'rejected', 'v1-provenance'}


def to565(im):
    """Floyd-Steinberg dither RGB to 5-6-5 bits, keeping alpha."""
    rgb = im.convert('RGB')
    w, h = rgb.size
    src = [list(px) for px in (rgb.get_flattened_data() if hasattr(rgb, 'get_flattened_data') else rgb.getdata())]
    levels = (31, 63, 31)
    for y in range(h):
        for x in range(w):
            i = y * w + x
            old = src[i]
            new = [round(max(0, min(255, c)) * l / 255) * 255 / l for c, l in zip(old, levels)]
            err = [o - n for o, n in zip(old, new)]
            src[i] = new
            for dx, dy, f in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and yy < h:
                    j = yy * w + xx
                    src[j] = [s + e * f for s, e in zip(src[j], err)]
    out = Image.new('RGB', (w, h))
    out.putdata([tuple(int(round(max(0, min(255, c)))) for c in px) for px in src])
    if im.mode == 'RGBA':
        out = out.convert('RGBA')
        out.putalpha(im.getchannel('A'))
    return out


def finish(im, depth, threshold):
    if im.mode == 'RGBA':
        a = im.getchannel('A').point(lambda v: 255 if v >= threshold else 0)
        im.putalpha(a)
        if a.getextrema() == (255, 255):
            im = im.convert('RGB')
    if depth == 16:
        im = to565(im)
    return im


def cover(im, width, height):
    """Scale to cover the target and crop centred (the art-handoff sizing plan)."""
    s = max(width / im.width, height / im.height)
    r = im.resize((max(width, round(im.width * s)), max(height, round(im.height * s))), Image.LANCZOS)
    x, y = (r.width - width) // 2, (r.height - height) // 2
    return r.crop((x, y, x + width, y + height))


def record(out, src, settings):
    meta = {'source': str(src).replace('\\', '/'), 'source_sha256': hashlib.sha256(Path(src).read_bytes()).hexdigest(),
            'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), **settings,
            'tool': 'tools/scale/fit-art.py'}
    out.with_suffix('.fit.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    one = sub.add_parser('one')
    one.add_argument('--input', type=Path, nargs='+', required=True, help='one file, or several tiles left to right')
    one.add_argument('--width', type=int, required=True)
    one.add_argument('--height', type=int, required=True)
    one.add_argument('--output', type=Path, required=True)
    tree = sub.add_parser('tree')
    tree.add_argument('--input', type=Path, required=True)
    tree.add_argument('--scale', type=float, help='fixed factor')
    tree.add_argument('--figure-height', type=int, help='scale so the painted figure (alpha bounds) in --reference is this tall')
    tree.add_argument('--figure-width', type=int, help='as --figure-height, by width (reclining figures)')
    tree.add_argument('--reference', type=Path, help='frame that defines the factor; every frame in the tree gets the same factor, so animation stays aligned')
    tree.add_argument('--output', type=Path, required=True)
    for s in (one, tree):
        s.add_argument('--depth', type=int, choices=(16, 32), default=16)
        s.add_argument('--alpha-threshold', type=int, default=128)
        s.add_argument('--force', action='store_true')
    a = p.parse_args()
    jobs = []
    if a.cmd == 'one':
        tiles = [Image.open(f).convert('RGBA') for f in a.input]
        if len(tiles) > 1:
            if len({t.height for t in tiles}) != 1:
                raise SystemExit('tiles must have the same height')
            joined = Image.new('RGBA', (sum(t.width for t in tiles), tiles[0].height))
            x = 0
            for t in tiles:
                joined.paste(t, (x, 0)); x += t.width
            tiles = [joined]
        jobs.append((a.input[0], a.output, lambda im: cover(im, a.width, a.height), {'operation': f'cover {a.width}x{a.height}', 'tiles': len(a.input)}))
        sources = {a.input[0]: tiles[0]}
    else:
        if a.figure_height or a.figure_width:
            if not a.reference:
                raise SystemExit('--figure-height/--figure-width need --reference')
            box = Image.open(a.reference).convert('RGBA').getchannel('A').point(lambda v: 255 if v >= a.alpha_threshold else 0).getbbox()
            a.scale = a.figure_height / (box[3] - box[1]) if a.figure_height else a.figure_width / (box[2] - box[0])
        if not a.scale:
            raise SystemExit('give --scale or --figure-height/--figure-width with --reference')
        sources = {}
        for f in sorted(a.input.rglob('*.png')):
            rel = f.relative_to(a.input)
            if SKIP_DIRS & set(rel.parts[:-1]) or 'master' in f.name or 'reference' in f.name:
                continue
            out = a.output / rel
            jobs.append((f, out, lambda im: im.resize((max(1, round(im.width * a.scale)), max(1, round(im.height * a.scale))), Image.LANCZOS),
                         {'operation': f'scale {a.scale}'}))
    done = 0
    for src, out, op, settings in jobs:
        if out.exists() and not a.force:
            print(f'skip (exists): {out}'); continue
        im = sources.get(src) or Image.open(src)
        im = im.convert('RGBA') if im.mode in ('RGBA', 'LA', 'P') else im.convert('RGB')
        im = finish(op(im), a.depth, a.alpha_threshold)
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out)
        record(out, src, {**settings, 'depth': a.depth, 'alpha_threshold': a.alpha_threshold, 'size': list(im.size)})
        done += 1
    print(f'Fitted {done} image(s) for a {a.depth}-bit game. Check edges and colours by eye.')


if __name__ == '__main__':
    sys.exit(main())
