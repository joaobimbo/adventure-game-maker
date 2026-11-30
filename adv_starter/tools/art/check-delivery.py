#!/usr/bin/env python3
"""Check an artist's delivery against the art handoff before integrating anything.

Reads every `*-master.png` file name requested in the handoff (Markdown, in backticks) and
reports, for each: delivered or missing; size; and for figures and sheets, whether the
background is really transparent (a high share of half-transparent pixels means a noisy
background that must be cleaned, e.g. with talk-frame.py or walk-sheet.py --alpha-cut).
Files in the folder that the handoff never asked for are listed too.

  python tools/art/check-delivery.py --handoff design/art-handoff-fixes.md --folder design/generated-art

What it cannot check is the content: every delivered image must still be compared with the
source passage by eye (who is in it, what they wear, what the place is) before it goes in.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artlib  # noqa: E402

NOISY = 0.15   # share of half-transparent pixels above which a background is not clean


def requested(handoff_text):
    return sorted(set(re.findall(r'`([\w.-]+-master\.png)`', handoff_text)))


def check(handoff, folder):
    names = requested(handoff.read_text(encoding='utf-8'))
    rows, problems = [], 0
    for n in names:
        f = folder / n
        if not f.exists():
            rows.append(f'MISSING   {n}')
            problems += 1
            continue
        im = artlib.load(f)
        alpha = im.getchannel('A').getextrema()[0] < 250   # a figure or sheet (an opaque painting has none)
        note = ''
        if alpha:
            frac = artlib.mid_alpha_fraction(im)
            if frac > NOISY:
                note = f'  NOISY BACKGROUND ({frac:.0%} half-transparent)'
                problems += 1
            else:
                note = '  transparent background ok'
        rows.append(f'delivered {n}  {im.width}x{im.height}{note}')
    extra = sorted(p.name for p in folder.glob('*-master.png') if p.name not in names)
    return rows, extra, problems


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--handoff', type=Path, required=True)
    p.add_argument('--folder', type=Path, required=True)
    a = p.parse_args()
    rows, extra, problems = check(a.handoff, a.folder)
    print('\n'.join(rows) or 'The handoff names no *-master.png files.')
    if extra:
        print('Not in this handoff: ' + ', '.join(extra))
    print(f'{problems} problem(s). Then check every image against the book by eye.')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
