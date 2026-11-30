"""Shared helpers for the art tools: figure bounds, shared crops, foot-line placement, finishing.

Figures are measured on their alpha channel. Frames that belong together (stand/talk, a walk
cycle) must be cut and scaled from ONE box and ONE factor, or the character shakes or hops.
"""
import importlib.util
from pathlib import Path

from PIL import Image

_fit = None


def fit_art():
    """tools/scale/fit-art.py as a module (its finish() reduces to RGB565 and hardens alpha)."""
    global _fit
    if _fit is None:
        path = Path(__file__).resolve().parent.parent / 'scale' / 'fit-art.py'
        spec = importlib.util.spec_from_file_location('fit_art', path)
        _fit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_fit)
    return _fit


def load(path):
    return Image.open(path).convert('RGBA')


def bbox(im, threshold=8):
    """Bounds of pixels with alpha above threshold, or None."""
    return im.getchannel('A').point(lambda v: 255 if v > threshold else 0).getbbox()


def union(boxes):
    boxes = [b for b in boxes if b]
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def scale_to(im, factor):
    return im.resize((max(1, round(im.width * factor)), max(1, round(im.height * factor))), Image.LANCZOS)


def on_canvas(figure, width, height, foot):
    """Centre a cropped figure horizontally on a transparent canvas with its feet on y=foot."""
    canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    canvas.alpha_composite(figure, ((width - figure.width) // 2, foot - figure.height))
    return canvas


def finish(im, depth=16, threshold=128):
    """Game-ready pixels: RGB565 with dithering for 16-bit games, hard alpha (AGS blends no alpha in 16-bit)."""
    return fit_art().finish(im, depth, threshold)


def hard_alpha(im, cut):
    """Alpha above cut becomes opaque, the rest transparent (cleans noisy half-transparent backgrounds)."""
    out = im.copy()
    out.putalpha(im.getchannel('A').point(lambda v: 255 if v > cut else 0))
    return out


def mid_alpha_fraction(im):
    """Share of pixels that are neither transparent nor opaque: high means a noisy background."""
    hist = im.getchannel('A').histogram()
    total = im.width * im.height
    return sum(hist[11:245]) / total if total else 0.0
