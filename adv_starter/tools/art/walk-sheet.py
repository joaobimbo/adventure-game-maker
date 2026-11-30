#!/usr/bin/env python3
"""Turn a generated walk sheet (N frames side by side, walking right) into game frames that match
the character's standing sprite, plus the mirrored frames for walking left.

Every frame is cut from its own equal slice of the sheet, measured on alpha, and scaled by ONE
factor so the tallest frame is as tall as the standing figure; each is bottom-aligned on the
standing figure's foot line on a canvas as tall as the standing sprite (wide enough for the
widest stride). Frames are written as right-0..N-1.png and left-0..N-1.png, finished for the
game's colour depth, and the view loops are printed for tools/ags/gamefile.py.

  python tools/art/walk-sheet.py --sheet manager-walk-master.png --standing assets/game/characters/ch-manager/manager.png \
      --output assets/game/characters/ch-manager/walk

Then import the frames (tools/ags/sprites.py import) and build the view with the STANDING sprite
as frame 0 of every loop: AGS shows frame 0 when the character stops and skips it while walking,
so the character always comes to rest in its familiar pose and its talk view still lines up.

--alpha-cut N hardens a noisy background first (alpha > N kept): generated sheets sometimes come
back without real transparency. Check the edges by eye afterwards.
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402


def walk_frames(sheet, standing, count=4, alpha_cut=None):
    if alpha_cut is not None:
        sheet = artlib.hard_alpha(sheet, alpha_cut)
    step = sheet.width // count
    slices = [sheet.crop((i * step, 0, (i + 1) * step, sheet.height)) for i in range(count)]
    boxes = [artlib.bbox(s, 128) for s in slices]
    if not all(boxes):
        raise SystemExit('an empty slice: is the sheet really %d frames side by side?' % count)
    stand_box = artlib.bbox(standing, 128)
    factor = (stand_box[3] - stand_box[1]) / max(b[3] - b[1] for b in boxes)
    figures = [artlib.scale_to(s.crop(b), factor) for s, b in zip(slices, boxes)]
    width = max(max(f.width for f in figures), standing.width)
    right = [artlib.on_canvas(f, width, standing.height, stand_box[3]) for f in figures]
    left = [ImageOps.mirror(f) for f in right]
    return right, left, factor


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--sheet', type=Path, required=True)
    p.add_argument('--standing', type=Path, required=True, help="the character's fitted standing sprite (game size)")
    p.add_argument('--output', type=Path, required=True, help='folder for right-*.png and left-*.png')
    p.add_argument('--frames', type=int, default=4)
    p.add_argument('--alpha-cut', type=int)
    p.add_argument('--depth', type=int, choices=(16, 32), default=16)
    a = p.parse_args()
    right, left, factor = walk_frames(artlib.load(a.sheet), artlib.load(a.standing), a.frames, a.alpha_cut)
    a.output.mkdir(parents=True, exist_ok=True)
    files = {'right': [], 'left': []}
    for side, frames in (('right', right), ('left', left)):
        for i, im in enumerate(frames):
            out = a.output / f'{side}-{i}.png'
            artlib.finish(im, a.depth).save(out)
            files[side].append(out.as_posix())
    (a.output / 'walk.json').write_text(json.dumps(files, indent=1))
    print(f'{len(right)} frames each way, scale {factor:.4f}, canvas {right[0].width}x{right[0].height}.')
    print('Import them, then: gamefile.py view add --name vXWalk --loops "S,R0,R1,R2,R3;S,L0,L1,L2,L3;S,R0,..;S,R0,.."')
    print('  (S = the standing sprite; loops are down;left;right;up) and character set NormalView=vXWalk.')


if __name__ == '__main__':
    main()
