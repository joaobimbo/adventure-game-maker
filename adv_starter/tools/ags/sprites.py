#!/usr/bin/env python3
"""Manage an AGS 3.6 project's sprites in Python: acsprset.spr plus the <Sprite> entries in Game.agf.

Replaces the 32-bit PowerShell sprite tools (Stage/Apply-Sprites, Key-Sprites, Depth-Sprites,
Scale-Sprites, Export-Sprites). Sprites are always stored at the game's colour depth; in a
16-bit game, transparency is the magenta key (pixels with alpha < 128), never an alpha channel.

    python tools/ags/sprites.py import  --project . --spec sprites.json --manifest out.json
        spec: {"images": [{"name": "director", "file": "assets/game/.../director.png"}, ...]}
        manifest: names -> slots (the same shape as the old Stage-Sprites manifest)
    python tools/ags/sprites.py replace --project . --slot 274 --file new.png
    python tools/ags/sprites.py replace --project . --manifest out.json     # re-import every entry from its file
    python tools/ags/sprites.py depth   --project .        # re-store every sprite at the game's depth
    python tools/ags/sprites.py scale   --project . --factor 3   # enlarge every sprite (hard pixels)
    python tools/ags/sprites.py export  --project . --output dir [--slots 1-9]
    python tools/ags/sprites.py check   --project .        # sprite file and Game.agf agree, depths match the game

Close the AGS editor first (an open editor overwrites these files on save). Backups of both
files go to .sprite-backups/<time>/ before any change.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spritefile import SpriteFile, Sprite, parse_slots  # noqa: E402

SPRITE_RE = re.compile(r'<Sprite Slot="(\d+)" Width="(\d+)" Height="(\d+)" ColorDepth="(\d+)"([^>]*)>(.*?)</Sprite>', re.S)


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.agf = self.root / 'Game.agf'
        self.spr = self.root / 'acsprset.spr'
        raw = self.agf.read_bytes()
        self.bom = raw.startswith(b'\xef\xbb\xbf')
        self.text = raw.decode('utf-8-sig')
        self.nl = '\r\n' if '\r\n' in self.text else '\n'
        depth = re.search(r'<ColorDepth>(\w+)</ColorDepth>', self.text).group(1)
        self.depth = {'HighColor': 16, 'TrueColor': 32}.get(depth)
        if self.depth is None:
            raise SystemExit(f'Unsupported game colour depth {depth} (16- and 32-bit games only).')
        self.sprites = SpriteFile.read(self.spr)

    def registered(self):
        return {int(m.group(1)): m for m in SPRITE_RE.finditer(self.text)}

    def entry(self, slot, im, file):
        nl, ind = self.nl, '          '
        alpha = 'True' if self.depth == 32 else 'False'
        method = 'LeaveAsIs'
        fields = [('FileName', file), ('OffsetX', 0), ('OffsetY', 0), ('ImportHeight', im.height), ('ImportWidth', im.width),
                  ('ImportAsTile', 'False'), ('Frame', 0), ('RemapToGamePalette', 'False'), ('RemapToRoomPalette', 'False'),
                  ('ImportMethod', method), ('TransparentColorIndex', 0), ('ImportAlphaChannel', alpha)]
        body = ''.join(f'{nl}{ind}    <{k}>{v}</{k}>' for k, v in fields)
        return (f'<Sprite Slot="{slot}" Width="{im.width}" Height="{im.height}" ColorDepth="{self.depth}" Resolution="Real" '
                f'AlphaChannel="{alpha}">{nl}{ind}  <Source>{body}{nl}{ind}  </Source>{nl}{ind}</Sprite>')

    def add_entries(self, entries):
        """Append <Sprite> entries to the Main sprite folder's own list."""
        start = self.text.index('<SpriteFolder Name="Main">')
        depth, i = 0, start
        for m in re.finditer(r'<(/?)SpriteFolder\b[^>]*?(/?)>', self.text[start:]):
            if m.group(2):
                continue
            depth += -1 if m.group(1) else 1
            if depth == 0:
                end = start + m.start(); break
        close = self.text.rindex('</Sprites>', start, end)
        line_start = self.text.rindex(self.nl, 0, close) + len(self.nl)
        indent = self.text[line_start:close] + '  '
        add = ''.join(f'{indent}{e}{self.nl}' for e in entries)
        self.text = self.text[:line_start] + add + self.text[line_start:]

    def set_entry(self, slot, im, file=None):
        m = self.registered()[slot]
        attrs = m.group(5)
        attrs = re.sub(r'AlphaChannel="\w+"', f'AlphaChannel="{"True" if self.depth == 32 else "False"}"', attrs)
        body = m.group(6)
        for tag, val in (('ImportHeight', im.height), ('ImportWidth', im.width), ('ImportAlphaChannel', 'True' if self.depth == 32 else 'False')):
            body = re.sub(rf'<{tag}>[^<]*</{tag}>', f'<{tag}>{val}</{tag}>', body)
        if file:
            body = re.sub(r'<FileName>[^<]*</FileName>|<FileName />', f'<FileName>{file}</FileName>', body)
        new = f'<Sprite Slot="{slot}" Width="{im.width}" Height="{im.height}" ColorDepth="{self.depth}"{attrs}>{body}</Sprite>'
        self.text = self.text[:m.start()] + new + self.text[m.end():]

    def save(self):
        backup = self.root / '.sprite-backups' / time.strftime('%Y%m%d-%H%M%S')
        backup.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.agf, backup / 'Game.agf'); shutil.copy2(self.spr, backup / 'acsprset.spr')
        self.sprites.write(self.spr)
        data = self.text.encode('utf-8')
        tmp = self.agf.with_suffix('.agf.tmp')
        tmp.write_bytes((b'\xef\xbb\xbf' if self.bom else b'') + data)
        tmp.replace(self.agf)
        return backup

    def image(self, file):
        path = (self.root / file).resolve()
        if self.root not in path.parents:
            raise SystemExit(f'{file}: must be inside the project')
        return Image.open(path)


def editor_open():
    if sys.platform != 'win32':
        return False
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AGSEditor.exe'], capture_output=True, text=True).stdout
    return 'AGSEditor.exe' in out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    c = {n: sub.add_parser(n) for n in ('import', 'replace', 'depth', 'scale', 'export', 'check')}
    for s in c.values():
        s.add_argument('--project', type=Path, default=Path('.'))
    c['import'].add_argument('--spec', type=Path, required=True)
    c['import'].add_argument('--manifest', type=Path, required=True)
    c['replace'].add_argument('--slot', type=int)
    c['replace'].add_argument('--file')
    c['replace'].add_argument('--manifest', type=Path)
    c['scale'].add_argument('--factor', type=int, required=True)
    c['export'].add_argument('--output', type=Path, required=True)
    c['export'].add_argument('--slots')
    a = p.parse_args()
    if a.cmd not in ('export', 'check') and editor_open():
        raise SystemExit('Close the AGS editor first.')
    pr = Project(a.project)
    if a.cmd == 'check':
        reg, problems = pr.registered(), []
        for slot, s in pr.sprites.sprites.items():
            m = reg.get(slot)
            if m is None:
                problems.append(f'slot {slot}: in the sprite file, not in Game.agf')
            elif (int(m.group(2)), int(m.group(3))) != (s.width, s.height):
                problems.append(f'slot {slot}: size {s.width}x{s.height} vs Game.agf {m.group(2)}x{m.group(3)}')
            elif s.depth != pr.depth or int(m.group(4)) != pr.depth:
                problems.append(f'slot {slot}: stored {s.depth}-bit (Game.agf says {m.group(4)}) in a {pr.depth}-bit game')
            elif pr.depth == 16 and 'AlphaChannel="True"' in m.group(5):
                problems.append(f'slot {slot}: alpha channel in a 16-bit game')
        problems += [f'slot {k}: in Game.agf, not in the sprite file' for k in reg if k not in pr.sprites.sprites]
        print('\n'.join(problems) or f'{len(reg)} sprites consistent; all stored at {pr.depth}-bit.')
        return 1 if problems else 0
    if a.cmd == 'export':
        a.output.mkdir(parents=True, exist_ok=True)
        wanted = parse_slots(a.slots) if a.slots else None
        n = 0
        for slot, s in pr.sprites.sprites.items():
            if wanted is None or slot in wanted:
                s.to_image().save(a.output / f'sprite-{slot}.png'); n += 1
        print(f'Exported {n} sprites to {a.output} (magenta key as transparency).')
        return 0
    if a.cmd == 'import':
        spec = json.loads(a.spec.read_text(encoding='utf-8-sig'))
        names, out, entries = set(), [], []
        nxt = max(list(pr.registered()) + list(pr.sprites.sprites) + [0]) + 1
        for item in spec['images']:
            if item['name'] in names:
                raise SystemExit(f"duplicate name {item['name']}")
            names.add(item['name'])
            im = pr.image(item['file'])
            sprite = Sprite.from_image(im, pr.depth)
            if pr.depth == 16 and im.convert('RGBA').getchannel('A').getextrema()[0] >= 128 and item.get('requireTransparency'):
                raise SystemExit(f"{item['file']}: no transparent pixels")
            pr.sprites.sprites[nxt] = sprite
            entries.append(pr.entry(nxt, im, item['file']))
            out.append({'name': item['name'], 'file': item['file'], 'spriteId': nxt, 'width': im.width, 'height': im.height})
            nxt += 1
        pr.add_entries(entries)
        backup = pr.save()
        a.manifest.write_text(json.dumps({'version': 2, 'tool': 'tools/ags/sprites.py', 'images': out}, indent=1) + '\n', encoding='utf-8')
        print(f'Imported {len(out)} sprites as slots {out[0]["spriteId"]}-{out[-1]["spriteId"]} at {pr.depth}-bit. Backup: {backup}')
        return 0
    if a.cmd == 'replace':
        jobs = []
        if a.manifest:
            jobs = [(i['spriteId'], i['file']) for i in json.loads(a.manifest.read_text(encoding='utf-8-sig'))['images']]
        elif a.slot is not None and a.file:
            jobs = [(a.slot, a.file)]
        else:
            raise SystemExit('give --slot and --file, or --manifest')
        reg = pr.registered()
        for slot, file in jobs:
            if slot not in reg:
                raise SystemExit(f'slot {slot} is not registered')
            im = pr.image(file)
            pr.sprites.sprites[slot] = Sprite.from_image(im, pr.depth)
            pr.set_entry(slot, im, file)
        print(f'Replaced {len(jobs)} sprites at {pr.depth}-bit. Backup: {pr.save()}')
        return 0
    if a.cmd in ('depth', 'scale'):
        f = a.factor if a.cmd == 'scale' else 1
        for slot, s in list(pr.sprites.sprites.items()):
            im = s.to_image()
            if f > 1:
                im = im.resize((im.width * f, im.height * f), Image.NEAREST)
            if f > 1 or s.depth != pr.depth:
                pr.sprites.sprites[slot] = Sprite.from_image(im, pr.depth)
                if slot in pr.registered():
                    pr.set_entry(slot, im)
        print(f'{"Scaled x%d and stored" % f if f > 1 else "Stored"} every sprite at {pr.depth}-bit. Backup: {pr.save()}')
        return 0


if __name__ == '__main__':
    sys.exit(main())
