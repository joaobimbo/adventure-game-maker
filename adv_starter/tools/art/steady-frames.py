#!/usr/bin/env python3
"""Stop frames that alternate (knitting a/b, a beckoning finger, a blink) from flickering.

Generators asked for "the same image with only the hand moved" repaint the whole figure, so the
light, colour and small details change everywhere; when the two frames alternate, the whole
figure flickers. This tool rebuilds each frame from the reference frame: it first matches the
frame's colours to the reference (colour-match.py), then finds the region that really differs
(the hands, the needles, the finger), grows and feathers it a little, and takes only that region
from the frame. Everything else is the reference's own pixels, so only the moving part changes.

  python tools/art/steady-frames.py --reference knit-a.png --input knit-b.png --output-dir steady/
  python tools/art/steady-frames.py --reference stand.png --input blink.png gesture.png --output-dir steady/

Frames must share one canvas (fit them together with fit-set.py first, or use game sprites as
exported by tools/ags/sprites.py export). --threshold is the colour difference (sum of RGB, after
matching) that counts as movement; raise it if too much is kept, lower it if a moving part is
cut. The output's "moving share" says how much of the figure came from the frame.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import artlib  # noqa: E402


def _colour_match():
    spec = importlib.util.spec_from_file_location('colour_match', HERE / 'colour-match.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def clean(im):
    """Transparent pixels to (0,0,0,0), so no key colour (magenta) leaks into a composite."""
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), im.getchannel('A').point(lambda v: 255 if v >= 128 else 0))
    return out


def moving_mask(ref, frame, threshold=90, grow=5):
    diff = ImageChops.difference(ref.convert('RGB'), frame.convert('RGB'))
    r, g, b = diff.split()
    total = ImageChops.add(ImageChops.add(r, g), b)            # saturates at 255, enough for a threshold
    changed = total.point(lambda v: 255 if v > min(threshold, 254) else 0)
    ra = ref.getchannel('A').point(lambda v: 255 if v >= 128 else 0)
    fa = frame.getchannel('A').point(lambda v: 255 if v >= 128 else 0)
    changed = ImageChops.multiply(changed, ImageChops.lighter(ra, fa))     # only on the figure
    changed = ImageChops.lighter(changed, ImageChops.difference(ra, fa))   # outline changes count
    if grow > 1:
        changed = changed.filter(ImageFilter.MaxFilter(grow if grow % 2 else grow + 1))
    return changed.filter(ImageFilter.GaussianBlur(1.5))


def steady(ref, frame, threshold=90, grow=5, match=True):
    if ref.size != frame.size:
        raise SystemExit(f'frames must share one canvas: {ref.size} vs {frame.size}')
    ref, frame = clean(ref), clean(frame)
    if match:
        frame = clean(_colour_match().match(frame, ref))
    mask = moving_mask(ref, frame, threshold, grow)
    out = Image.composite(frame.convert('RGB'), ref.convert('RGB'), mask).convert('RGBA')
    alpha = Image.composite(frame.getchannel('A'), ref.getchannel('A'), mask).point(lambda v: 255 if v >= 128 else 0)
    out.putalpha(alpha)
    hist = mask.point(lambda v: 255 if v > 128 else 0).histogram()
    share = hist[255] / (mask.width * mask.height)
    return clean(out), share


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--input', type=Path, nargs='+', required=True)
    p.add_argument('--output-dir', type=Path, required=True)
    p.add_argument('--threshold', type=int, default=90)
    p.add_argument('--grow', type=int, default=5)
    p.add_argument('--no-match', action='store_true', help='skip the colour match before comparing')
    a = p.parse_args()
    ref = artlib.load(a.reference)
    a.output_dir.mkdir(parents=True, exist_ok=True)
    for f in a.input:
        out, share = steady(ref, artlib.load(f), a.threshold, a.grow, not a.no_match)
        out.save(a.output_dir / f.name)
        print(f'{f.name}: moving share {share:.1%} of the canvas kept from the frame; the rest is the reference.')


if __name__ == '__main__':
    main()
