#!/usr/bin/env python3
"""Draw a static preview of AGS GUIs from Game.agf and exported sprites (no game run).

Export sprites first with python tools/ags/sprites.py export. Draws each GUI's
background colour/image and its button images, outlines labels, inventory
windows and text boxes, and writes one PNG at the game resolution, optionally
over a room background. It is a layout check, not a render of the engine:
fonts, label text, scripts and runtime visibility are not reproduced.

  python tools/scale/gui-preview.py --project . --sprites <folder> --gui gMain --gui gAction --background room.png --output preview.png
"""
import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageDraw


def ags_rgb(value, depth):
    v = int(value)
    if v <= 0:
        return None
    if v > 65535:  # 32-bit colour number
        return ((v >> 16) & 255, (v >> 8) & 255, v & 255)
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--project', type=Path, default=Path('.'))
    p.add_argument('--sprites', type=Path, required=True)
    p.add_argument('--gui', action='append', required=True, help='GUI script name, repeatable')
    p.add_argument('--background', type=Path)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    root = ET.parse(a.project / 'Game.agf').getroot()
    w, h = map(int, root.find('.//CustomResolution').text.split(','))
    depth = root.find('.//ColorDepth').text
    canvas = Image.new('RGBA', (w, h), (30, 30, 30, 255))
    if a.background:
        bg = Image.open(a.background).convert('RGBA')
        canvas.alpha_composite(bg.crop((0, 0, min(w, bg.width), min(h, bg.height))))
    draw = ImageDraw.Draw(canvas)
    def sprite(n):
        f = a.sprites / f'sprite-{n}.png'
        if int(n) <= 0 or not f.exists():
            return None
        im = Image.open(f).convert('RGBA')
        px = im.load()
        for y in range(im.height):  # AGS magenta key colour is transparent
            for x in range(im.width):
                if px[x, y][:3] == (255, 0, 255):
                    px[x, y] = (0, 0, 0, 0)
        return im
    found = set()
    for g in root.iter('GUIMain'):
        n = g.find('NormalGUI')
        if n is None or n.find('Name').text not in a.gui:
            continue
        found.add(n.find('Name').text)
        gx, gy, gw, gh = (int(n.find(k).text) for k in ('Left', 'Top', 'Width', 'Height'))
        col = ags_rgb(n.find('BackgroundColor').text, depth)
        if col:
            draw.rectangle((gx, gy, gx + gw - 1, gy + gh - 1), fill=col + (255,))
        bimg = sprite(n.find('BackgroundImage').text)
        if bimg:
            canvas.alpha_composite(bimg, (gx, gy))
        for c in g.find('Controls') or []:
            cx, cy, cw, ch = (int(c.find(k).text) for k in ('Left', 'Top', 'Width', 'Height'))
            img = c.find('Image')
            im = sprite(img.text) if img is not None else None
            if im:
                canvas.alpha_composite(im, (gx + cx, gy + cy))
            else:
                draw.rectangle((gx + cx, gy + cy, gx + cx + cw - 1, gy + cy + ch - 1), outline=(255, 200, 0, 255))
    missing = set(a.gui) - found
    if missing:
        raise SystemExit('GUI not found: ' + ', '.join(sorted(missing)))
    canvas.convert('RGB').save(a.output)
    print(f'Wrote {a.output} ({w}x{h}); layout preview only, text and runtime state not drawn.')


if __name__ == '__main__':
    main()
