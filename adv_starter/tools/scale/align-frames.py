#!/usr/bin/env python3
"""Make animation variants (talk/blink) match a base frame, so a character does not grow,
shrink or jump when frames change. Image tools often redraw each variant at a slightly
different size or position.

For each variant: find the scale and offset that best overlays it on the base (coarse to
fine search on a reduced greyscale copy, weighted by the base's alpha), then build the
output from the BASE frame with only the --region (e.g. the face) taken from the aligned
variant. The body therefore stays pixel-identical across frames.

  python tools/scale/align-frames.py --base hero-seated.png --variant hero-seated-open.png \
      --region 0.35,0.0,0.68,0.25 --output aligned/hero-seated-open.png

--region is left,top,right,bottom as fractions of the base canvas. Writes a sibling
*.align.json with the found scale/offset. Run fit-art.py afterwards on the outputs.
Check the result by eye: a region that is too small cuts off the changed part, too
large brings back body drift.
"""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageChops, ImageStat, ImageFilter


def transform(im, s, dx, dy, size):
    w, h = round(im.width * s), round(im.height * s)
    out = Image.new(im.mode, size, (0,) * len(im.getbands()))
    out.paste(im.resize((w, h), Image.LANCZOS), (round(dx), round(dy)))
    return out


def cost(base_g, mask, var, s, dx, dy):
    t = transform(var, s, dx, dy, base_g.size).convert('L')
    d = ImageChops.multiply(ImageChops.difference(base_g, t), mask)
    return ImageStat.Stat(d).mean[0]


def search(base, var, factor, around=None, span=None):
    small = (max(1, base.width // factor), max(1, base.height // factor))
    b = base.resize(small, Image.LANCZOS)
    bg = b.convert('L')
    mask = b.getchannel('A')
    v = var.resize((max(1, var.width // factor), max(1, var.height // factor)), Image.LANCZOS)
    if around is None:
        scales = [0.85 + i * 0.01 for i in range(31)]
        shifts = range(-small[0] // 8, small[0] // 8 + 1)
        best = None
        for s in scales:
            # centre the scaled variant on the base, then search shifts around it
            cx = (small[0] - v.width * s) / 2; cy = (small[1] - v.height * s) / 2
            for dx in range(-4, 5):
                for dy in range(-4, 5):
                    c = cost(bg, mask, v, s, cx + dx * 2, cy + dy * 2)
                    if best is None or c < best[0]:
                        best = (c, s, cx + dx * 2, cy + dy * 2)
        return best
    c0, s0, dx0, dy0 = around
    best = (cost(bg, mask, v, s0, dx0, dy0), s0, dx0, dy0)
    for s in [s0 + i * span for i in range(-4, 5)]:
        for dx in range(-3, 4):
            for dy in range(-3, 4):
                c = cost(bg, mask, v, s, dx0 + dx, dy0 + dy)
                if c < best[0]:
                    best = (c, s, dx0 + dx, dy0 + dy)
    return best


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--base', type=Path, required=True)
    p.add_argument('--variant', type=Path, required=True)
    p.add_argument('--region', required=True, help='left,top,right,bottom as fractions of the base canvas')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--feather', type=int, default=6, help='soft edge (pixels at full size) when pasting the region')
    a = p.parse_args()
    base = Image.open(a.base).convert('RGBA')
    var = Image.open(a.variant).convert('RGBA')
    best = search(base, var, 8)
    for factor in (4, 2):
        prev = best
        best = search(base, var, factor, around=(prev[0], prev[1], prev[2] * 2, prev[3] * 2), span=0.004)
    c, s, dx, dy = best
    dx, dy = dx * 2, dy * 2  # factor 2 -> full size
    aligned = transform(var, s, dx, dy, base.size)
    l, t, r, b = (float(v) for v in a.region.split(','))
    box = (round(l * base.width), round(t * base.height), round(r * base.width), round(b * base.height))
    mask = Image.new('L', base.size, 0)
    mask.paste(255, box)
    if a.feather:
        mask = mask.filter(ImageFilter.GaussianBlur(a.feather))
    out = Image.composite(aligned, base, mask)
    # keep the base silhouette outside the region so the outline never changes
    alpha = Image.composite(aligned.getchannel('A'), base.getchannel('A'), mask)
    out.putalpha(alpha)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    out.save(a.output)
    meta = {'base': str(a.base).replace('\\', '/'), 'variant': str(a.variant).replace('\\', '/'), 'scale': round(s, 4),
            'offset': [round(dx, 1), round(dy, 1)], 'region': a.region, 'residual': round(c, 3), 'tool': 'tools/scale/align-frames.py'}
    a.output.with_suffix('.align.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    print(f"{a.variant.name}: scale {s:.4f}, offset ({dx:.0f},{dy:.0f}), residual {c:.2f} -> {a.output}")


if __name__ == '__main__':
    main()
