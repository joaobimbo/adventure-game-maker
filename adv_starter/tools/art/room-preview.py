#!/usr/bin/env python3
"""Preview a room before playing it: the painting with a coordinate grid, the walkable areas,
hotspots and walk-to points from the room spec, and figures drawn at the size the room's
walkable-area scaling will give them.

Most of a first playtest's complaints about a room are visible here: furniture too large for
the people, a figure standing on another, a walkable floor whose scale fights the painting's
perspective (near figures dwarfing the hero), a walk-to point inside a figure.

  python tools/art/room-preview.py --spec design/production/room3.json \
      --figure assets/game/characters/ch-hero/stand.png@720,445 \
      --figure assets/game/characters/ch-npc/stand.png@300,432,100 --output preview/room3.png

A figure is FILE@X,Y (feet at X,Y, scaled by the walkable area under its feet, 100 % elsewhere)
or FILE@X,Y,PERCENT (fixed scale, e.g. for manual scaling). Paths in the spec are relative to it.
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402

COLOURS = [(255, 80, 80), (80, 200, 255), (255, 210, 60), (160, 255, 120), (230, 120, 255), (255, 150, 60)]


def area_scale(spec, x, y):
    """Scale (percent) the room gives a character standing at x, y; 100 outside walkable areas."""
    for area in spec.get('walkableAreas', []):
        for r in area['rectangles']:
            if r['x1'] <= x <= r['x2'] and r['y1'] <= y <= r['y2']:
                lo, hi = area.get('minScale', 100), area.get('maxScale', area.get('minScale', 100))
                ys = [q['y1'] for q in area['rectangles']] + [q['y2'] for q in area['rectangles']]
                top, bottom = min(ys), max(ys)
                return lo if bottom == top else lo + (hi - lo) * (y - top) / (bottom - top)
    return 100


def preview(spec, base, figures):
    bg = artlib.load(base / spec['background'])
    overlay = Image.new('RGBA', bg.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for x in range(0, bg.width, 50):
        d.line([(x, 0), (x, bg.height)], fill=(255, 0, 0, 140 if x % 100 == 0 else 60))
    for y in range(0, bg.height, 50):
        d.line([(0, y), (bg.width, y)], fill=(255, 0, 0, 140 if y % 100 == 0 else 60))
    for x in range(0, bg.width, 100):
        for y in range(0, bg.height, 100):
            d.text((x + 2, y + 2), f'{x},{y}', fill=(255, 255, 0, 255))
    for area in spec.get('walkableAreas', []):
        for r in area['rectangles']:
            d.rectangle([r['x1'], r['y1'], r['x2'], r['y2']], fill=(0, 255, 0, 40), outline=(0, 255, 0, 200))
    for i, h in enumerate(spec.get('hotspots', [])):
        c = COLOURS[i % len(COLOURS)]
        for r in h['rectangles']:
            d.rectangle([r['x1'], r['y1'], r['x2'], r['y2']], outline=c + (255,), width=2)
        r = h['rectangles'][0]
        d.text((r['x1'] + 4, r['y1'] + 4), h['name'], fill=c + (255,))
        if 'walkTo' in h:
            w = h['walkTo']
            d.ellipse([w['x'] - 5, w['y'] - 5, w['x'] + 5, w['y'] + 5], outline=c + (255,), width=2)
    out = bg.copy()
    for path, x, y, pct in sorted(figures, key=lambda f: f[2]):   # nearer (lower) figures drawn last
        fig = artlib.load(path)
        pct = area_scale(spec, x, y) if pct is None else pct
        fig = artlib.scale_to(fig, pct / 100)
        out.alpha_composite(fig, (x - fig.width // 2, y - fig.height))
    out.alpha_composite(overlay)
    return out


def parse_figure(text):
    path, _, at = text.rpartition('@')
    nums = [int(v) for v in at.split(',')]
    if not path or len(nums) not in (2, 3):
        raise SystemExit(f'figure must be FILE@X,Y or FILE@X,Y,PERCENT: {text}')
    return Path(path), nums[0], nums[1], nums[2] if len(nums) == 3 else None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--spec', type=Path, required=True)
    p.add_argument('--figure', action='append', default=[], type=parse_figure)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    spec = json.loads(a.spec.read_text(encoding='utf-8'))
    a.output.parent.mkdir(parents=True, exist_ok=True)
    preview(spec, a.spec.parent, a.figure).convert('RGB').save(a.output)
    print(f'Wrote {a.output}. Look at it before playing: scale, overlaps, walk-to points.')


if __name__ == '__main__':
    main()
