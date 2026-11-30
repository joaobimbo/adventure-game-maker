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
cut. The output's "moving share" says how much of the canvas came from the frame: if it is
large for a small gesture, the frames are misregistered; add --align 3. Fine texture repainted
by the generator can also pass the default threshold; raise it (140-180) for such sets, but a
blink at game size is only a pixel or two, so check that it survives.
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


def best_offset(ref, frame, radius):
    """The shift (dx, dy) within +-radius that best lays the frame over the reference's figure."""
    mask = ref.getchannel('A').point(lambda v: 255 if v >= 128 else 0)
    best = (None, 0, 0)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            moved = ImageChops.offset(frame, dx, dy).convert('L')
            diff = ImageChops.difference(ref.convert('L'), moved)
            hist = diff.histogram(mask)
            n = sum(hist) or 1
            err = sum(i * c for i, c in enumerate(hist)) / n
            if best[0] is None or err < best[0]:
                best = (err, dx, dy)
    return best[1], best[2]


def steady(ref, frame, threshold=90, grow=5, match=True, align=0):
    if ref.size != frame.size:
        raise SystemExit(f'frames must share one canvas: {ref.size} vs {frame.size}')
    ref, frame = clean(ref), clean(frame)
    if align:
        dx, dy = best_offset(ref, frame, align)
        frame = ImageChops.offset(frame, dx, dy)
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
    p.add_argument('--align', type=int, default=0, metavar='PX',
                   help='first shift each frame by up to PX pixels to sit exactly on the reference (frames fitted separately are often 1-3 px off, which makes everything count as movement)')
    a = p.parse_args()
    ref = artlib.load(a.reference)
    a.output_dir.mkdir(parents=True, exist_ok=True)
    for f in a.input:
        out, share = steady(ref, artlib.load(f), a.threshold, a.grow, not a.no_match, a.align)
        out.save(a.output_dir / f.name)
        print(f'{f.name}: moving share {share:.1%} of the canvas kept from the frame; the rest is the reference.')


if __name__ == '__main__':
    main()
