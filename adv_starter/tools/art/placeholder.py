#!/usr/bin/env python3
"""Draw clearly labelled placeholder art so rooms can be built before their paintings exist.

  python tools/art/placeholder.py room --spec design/production/room7-harbour.json --title "the harbour" --output assets/game/rooms/bg-harbour/placeholder-harbour.png
      960x600 (spec size): banner "PLACEHOLDER - <title>", the walkable floor, and every hotspot
      as a labelled box, drawn from the room spec so the boxes always match the hotspots.
      --sky/--ground colours set the mood (r,g,b).
  python tools/art/placeholder.py figure --label "the ferryman" --width 120 --height 200 --output ...
  python tools/art/placeholder.py icon --label "biscuits" --output ... (96x60)

Every image says PLACEHOLDER (or "placeholder") on it. Replace with the fitted painting later
(rooms.py update / sprites.py replace) and link it in the storyboard with kind "placeholder".
"""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]


def font(size):
    try:
        return ImageFont.truetype(str(ROOT / 'agsfnt0.ttf'), size)
    except OSError:
        return ImageFont.load_default()


def rgb(text):
    return tuple(int(v) for v in text.split(','))


def room(a):
    spec = json.loads(a.spec.read_text(encoding='utf-8-sig'))
    w, h = 960, 600
    im = Image.new('RGB', (w, h), (0, 0, 0))
    d = ImageDraw.Draw(im)
    sky, ground = rgb(a.sky), rgb(a.ground)
    horizon = a.horizon
    for y in range(h):
        t = y / max(1, h - 1)
        c = sky if y < horizon else ground
        shade = 1 - 0.25 * t
        d.line((0, y, w - 1, y), fill=tuple(int(v * shade) for v in c))
    for area in spec.get('walkableAreas', []):
        for r in area['rectangles']:
            d.rectangle((r['x1'], r['y1'], r['x2'], r['y2']), outline=(150, 140, 120), width=2)
    small = font(18)
    for hs in spec.get('hotspots', []):
        for r in hs['rectangles']:
            d.rectangle((r['x1'], r['y1'], r['x2'], r['y2']), fill=tuple(min(255, v + 30) for v in (ground if r['y1'] >= horizon else sky)), outline=(240, 220, 170), width=3)
        r = hs['rectangles'][0]
        lines, line = [], ''
        for word in hs['description'].split():   # wrap to the box
            t = (line + ' ' + word).strip()
            if line and d.textlength(t, font=small) > r['x2'] - r['x1'] - 8:
                lines.append(line); line = word
            else:
                line = t
        lines.append(line)
        cy = (r['y1'] + r['y2']) // 2 - 10 * (len(lines) - 1)
        for k, l in enumerate(lines):
            d.text(((r['x1'] + r['x2']) // 2, cy + 20 * k), l, font=small, fill=(255, 245, 210), anchor='mm', stroke_width=2, stroke_fill=(0, 0, 0))
    d.rectangle((0, 0, w - 1, 70), fill=(100, 72, 74))
    d.text((w // 2, 35), f'PLACEHOLDER - {a.title} (painting pending)', font=font(24), fill=(255, 240, 200), anchor='mm')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    im.save(a.output)


def figure(a):
    im = Image.new('RGBA', (a.width, a.height), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = rgb(a.colour)
    hw = a.width // 2
    head = max(12, a.height // 9)
    d.ellipse((hw - head // 2 - 2, 10, hw + head // 2 + 2, 10 + head + 4), fill=(215, 190, 165, 255))
    d.polygon([(hw - a.width // 4, 16 + head), (hw + a.width // 4, 16 + head), (hw + a.width // 3, a.height - 4), (hw - a.width // 3, a.height - 4)], fill=col + (255,))
    d.text((hw, a.height // 2), a.label, font=font(16), fill=(255, 240, 200, 255), anchor='mm', stroke_width=2, stroke_fill=(0, 0, 0, 255))
    d.text((hw, a.height // 2 + 18), '(placeholder)', font=font(12), fill=(255, 240, 200, 255), anchor='mm', stroke_width=2, stroke_fill=(0, 0, 0, 255))
    a.output.parent.mkdir(parents=True, exist_ok=True)
    im.save(a.output)


def icon(a):
    im = Image.new('RGBA', (96, 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 6, 89, 53), radius=10, fill=rgb(a.colour) + (255,), outline=(40, 30, 20, 255), width=2)
    d.text((48, 24), a.label, font=font(14), fill=(255, 245, 220, 255), anchor='mm', stroke_width=2, stroke_fill=(0, 0, 0, 255))
    d.text((48, 43), 'placeholder', font=font(9), fill=(255, 245, 220, 255), anchor='mm', stroke_width=1, stroke_fill=(0, 0, 0, 255))
    a.output.parent.mkdir(parents=True, exist_ok=True)
    im.save(a.output)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('room'); r.add_argument('--spec', type=Path, required=True); r.add_argument('--title', required=True)
    r.add_argument('--sky', default='120,110,100'); r.add_argument('--ground', default='80,70,60'); r.add_argument('--horizon', type=int, default=250)
    f = sub.add_parser('figure'); f.add_argument('--label', required=True); f.add_argument('--width', type=int, default=120); f.add_argument('--height', type=int, default=200)
    f.add_argument('--colour', default='70,60,55')
    i = sub.add_parser('icon'); i.add_argument('--label', required=True); i.add_argument('--colour', default='120,95,60')
    for s in (r, f, i):
        s.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    {'room': room, 'figure': figure, 'icon': icon}[a.cmd](a)
    print(f'Wrote placeholder {a.output}')


if __name__ == '__main__':
    main()
