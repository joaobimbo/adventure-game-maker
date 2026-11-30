#!/usr/bin/env python3
"""Make an animation cycle (e.g. a walk) match a reference pose in figure height and foot line,
so a character does not shrink or hop when switching between standing and walking.

All frames of the cycle get ONE scale factor (reference figure height / tallest figure in the
cycle) and ONE shift (lowest foot onto the reference's foot line, cycle centre onto the
reference centre), so the motion inside the cycle is untouched. Figures are measured on
alpha >= --alpha-threshold. Canvas size is kept.

  python tools/scale/match-figures.py --reference idle/right/right-idle-0.png \
      --frames walk/right/*.png --output aligned/walk/right

Writes <output>/match.json with the factor and shift. Run fit-art.py on the outputs.
"""
import argparse
import glob
import json
from pathlib import Path
from PIL import Image


def box(im, threshold):
    return im.getchannel('A').point(lambda v: 255 if v >= threshold else 0).getbbox()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--frames', nargs='+', required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--alpha-threshold', type=int, default=128)
    a = p.parse_args()
    files = sorted({Path(f) for pat in a.frames for f in glob.glob(pat)})
    ref = Image.open(a.reference).convert('RGBA')
    rb = box(ref, a.alpha_threshold)
    frames = [Image.open(f).convert('RGBA') for f in files]
    boxes = [box(im, a.alpha_threshold) for im in frames]
    top, bottom = min(b[1] for b in boxes), max(b[3] for b in boxes)
    left, right = min(b[0] for b in boxes), max(b[2] for b in boxes)
    scale = (rb[3] - rb[1]) / (bottom - top)
    cx_ref, cx = (rb[0] + rb[2]) / 2, (left + right) / 2
    a.output.mkdir(parents=True, exist_ok=True)
    for f, im in zip(files, frames):
        big = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
        out = Image.new('RGBA', im.size, (0, 0, 0, 0))
        dx = round(cx_ref - cx * scale)
        dy = round(rb[3] - bottom * scale)
        out.paste(big, (dx, dy), big)
        out.save(a.output / f.name)
    meta = {'reference': str(a.reference).replace('\\', '/'), 'frames': [str(f).replace('\\', '/') for f in files], 'scale': round(scale, 4),
            'reference_box': rb, 'cycle_box': [left, top, right, bottom], 'tool': 'tools/scale/match-figures.py'}
    (a.output / 'match.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    print(f'{len(files)} frames: scale {scale:.4f}, feet {bottom}->{rb[3]}, centre {cx:.0f}->{cx_ref:.0f} -> {a.output}')


if __name__ == '__main__':
    main()
