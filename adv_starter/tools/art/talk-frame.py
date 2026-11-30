#!/usr/bin/env python3
"""Make a clean talking frame: the standing figure with only the head taken from the talk image.

Image generators asked for "exactly this image with the mouth slightly open" usually return the
figure regenerated (small changes everywhere) and often a noisy, half-transparent background.
Keeping the standing figure and its alpha, and blending in only the top of the talk image with a
feathered edge, gives a talk frame that matches the standing frame pixel for pixel below the face.

  python tools/art/talk-frame.py --stand aunt-master.png --talk aunt-talk-raw.png --output aunt-talk-master.png

--head is the share of the figure's height taken from the talk image (default 0.22: head and
neck of a standing figure; use more for seated figures). The output stays at master size; fit it
together with the standing frame (fit-set.py).
"""
import argparse
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402


def talk_frame(stand, talk, head=0.22, feather=0.3):
    if stand.size != talk.size:
        raise SystemExit(f'stand {stand.size} and talk {talk.size} must share one canvas')
    box = artlib.bbox(stand, 128)
    top, height = box[1], box[3] - box[1]
    full = int(top + head * height * (1 - feather))
    end = int(top + head * height)
    mask = Image.new('L', stand.size, 0)
    px = mask.load()
    for y in range(top, min(end, stand.height)):
        v = 255 if y < full else int(255 * (end - y) / max(1, end - full))
        for x in range(stand.width):
            px[x, y] = v
    out = Image.composite(talk, stand, mask)
    out.putalpha(stand.getchannel('A'))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--stand', type=Path, required=True)
    p.add_argument('--talk', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--head', type=float, default=0.22)
    a = p.parse_args()
    a.output.parent.mkdir(parents=True, exist_ok=True)
    talk_frame(artlib.load(a.stand), artlib.load(a.talk), a.head).save(a.output)
    print(f'Wrote {a.output}: standing figure with the head of {a.talk.name}. Check the mouth by eye.')


if __name__ == '__main__':
    main()
