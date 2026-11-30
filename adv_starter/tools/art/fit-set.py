#!/usr/bin/env python3
"""Fit a SET of frames that belong together (standing + talking, knitting a/b, any animation)
from ONE crop and ONE scale, so the figure cannot shake or jump between frames.

Fitting frames one at a time (fit-art.py one) trims each to its own bounds: a talk frame whose
mouth or a stray pixel changes the bounds comes out a few pixels smaller or shifted, and the
character visibly shakes when speaking. Here the union of all frames' bounds is cut from every
frame, scaled so the set is --height pixels tall, and finished for the game's colour depth.

  python tools/art/fit-set.py --input stand-master.png talk-master.png --height 200 \
      --output assets/game/characters/ch-x/stand.png assets/game/characters/ch-x/talk.png

All inputs must share one canvas (same size, figure in the same place), as the art handoff asks.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402


def fit_set(images, height):
    sizes = {im.size for im in images}
    if len(sizes) != 1:
        raise SystemExit(f'frames must share one canvas size, got {sorted(sizes)}')
    box = artlib.union([artlib.bbox(im) for im in images])
    factor = height / (box[3] - box[1])
    return [artlib.scale_to(im.crop(box), factor) for im in images], factor


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--input', type=Path, nargs='+', required=True)
    p.add_argument('--output', type=Path, nargs='+', required=True)
    p.add_argument('--height', type=int, required=True, help='height of the set in game pixels')
    p.add_argument('--depth', type=int, choices=(16, 32), default=16)
    a = p.parse_args()
    if len(a.input) != len(a.output):
        raise SystemExit('give one --output per --input')
    frames, factor = fit_set([artlib.load(f) for f in a.input], a.height)
    for im, out in zip(frames, a.output):
        out.parent.mkdir(parents=True, exist_ok=True)
        artlib.finish(im, a.depth).save(out)
    print(f'Fitted {len(frames)} frames from one crop, scale {factor:.4f}, size {frames[0].width}x{frames[0].height}.')


if __name__ == '__main__':
    main()
