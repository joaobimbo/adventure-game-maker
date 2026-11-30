#!/usr/bin/env python3
"""Match the colour and light of frames painted in different sessions to a reference frame.

A character whose frames come from different generations (seated in one sitting, rising and
standing in another) flickers when they alternate: the light and colour jump. Matching the mean
and spread of each colour channel over the opaque pixels to the reference removes most of it.
Better still, ask for every frame of one action in one sitting (see docs/READER-CONTINUITY.md).

  python tools/art/colour-match.py --reference seated.png --input rise.png stand.png --output-dir matched/
"""
import argparse
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402


def stats(im):
    alpha = im.getchannel('A').point(lambda v: 255 if v > 128 else 0)
    out = []
    for band in im.convert('RGB').split():
        hist = band.histogram(alpha)
        n = sum(hist) or 1
        mean = sum(i * c for i, c in enumerate(hist)) / n
        var = sum(c * (i - mean) ** 2 for i, c in enumerate(hist)) / n
        out.append((mean, max(var ** 0.5, 1e-6)))
    return out


def match(im, reference):
    src, ref = stats(im), stats(reference)
    bands = []
    for band, (m, s), (rm, rs) in zip(im.convert('RGB').split(), src, ref):
        bands.append(band.point(lambda v, m=m, s=s, rm=rm, rs=rs: max(0, min(255, round((v - m) / s * rs + rm)))))
    out = Image.merge('RGB', bands).convert('RGBA')
    out.putalpha(im.getchannel('A'))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--input', type=Path, nargs='+', required=True)
    p.add_argument('--output-dir', type=Path, required=True)
    a = p.parse_args()
    ref = artlib.load(a.reference)
    a.output_dir.mkdir(parents=True, exist_ok=True)
    for f in a.input:
        match(artlib.load(f), ref).save(a.output_dir / f.name)
    print(f'Matched {len(a.input)} frame(s) to {a.reference.name} in {a.output_dir}.')


if __name__ == '__main__':
    main()
