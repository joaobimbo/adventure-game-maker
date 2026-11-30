#!/usr/bin/env python3
"""Scale a Tumbleweed starter project's layout by an integer factor (e.g. 320x200 -> 960x600).

Run the sprite step first (python tools/ags/sprites.py scale, which enlarges every
sprite with hard pixels inside acsprset.spr); this script then rewrites the
text side so layout matches the larger sprites:

  Game.agf  : resolution, colour depth, sprite Width/Height metadata, GUI and
              control geometry, inventory-window cells, font sizes, cursor and
              inventory hotspots, character start positions and walk speeds.
  TemplateSettings.asc : Tumbleweed layout options (dialog GUI geometry,
              borders, arrow positions, walk-off offset). Colours, sprite
              numbers and flags are left alone.

It refuses to run twice (records the factor in a comment in Game.agf), writes
backups to .scale-backups/, and prints every change. Room backgrounds, masks
and room scripts are not scaled: replace the starter's demo rooms.

  python tools/scale/scale-project.py --project . --factor 3 --color-depth HighColor
"""
import argparse
import re
import shutil
import sys
import time
from pathlib import Path

MARK = '<!-- scaled by tools/scale/scale-project.py: factor {f} -->'
GUI_TAGS = ('Left', 'Top', 'Width', 'Height', 'BorderWidth', 'PaddingX', 'PaddingY', 'PopupYPos', 'HandleOffset', 'ItemWidth', 'ItemHeight')
FONT_TAGS = ('AutoOutlineThickness', 'CharacterSpacing', 'LineSpacing', 'VerticalOffset')
CHAR_TAGS = ('StartX', 'StartY', 'MovementSpeed', 'MovementSpeedX', 'MovementSpeedY')
TEMPLATE_KEYS = ('eVerbGuiWalkOffScreenOffset', 'eVerbGuiRunCursorDistance',
                 'eDialogGui_gui_xpos', 'eDialogGui_gui_ypos', 'eDialogGui_gui_width', 'eDialogGui_gui_height',
                 'eDialogGui_yscreenborder', 'eDialogGui_xscreenborder', 'eDialogGui_text_bg_xpos', 'eDialogGui_text_line_space',
                 'eDialogGui_uparrow_xpos', 'eDialogGui_uparrow_ypos', 'eDialogGui_downarrow_xpos', 'eDialogGui_downarrow_ypos',
                 'eDialogGui_auto_arrow_up_offset_x', 'eDialogGui_auto_arrow_up_offset_y',
                 'eDialogGui_auto_arrow_down_offset_x', 'eDialogGui_auto_arrow_down_offset_y',
                 'eDialogGui_border_top', 'eDialogGui_border_bottom', 'eDialogGui_border_left', 'eDialogGui_border_right',
                 'eDialogGui_autosize_minheight', 'eDialogGui_autosize_maxheight', 'eDialogGui_autosize_minwidth', 'eDialogGui_autosize_maxwidth')


def section(text, tag):
    start, end = text.find(f'<{tag}>'), text.find(f'</{tag}>')
    if start < 0 or end < 0:
        raise ValueError(f'Game.agf has no <{tag}> section')
    return start, end


def scale_tags(text, tags, factor, log, where, transform=None):
    def repl(m):
        old = int(m.group(2))
        new = transform(m.group(1), old) if transform else old * factor
        if new != old:
            log[f'{where}.{m.group(1)}'] = log.get(f'{where}.{m.group(1)}', 0) + 1
        return f'<{m.group(1)}>{new}</{m.group(1)}>'
    return re.sub(r'<(' + '|'.join(tags) + r')>(-?\d+)</\1>', repl, text)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--project', type=Path, default=Path('.'))
    p.add_argument('--factor', type=int, required=True)
    p.add_argument('--color-depth', choices=('Palette', 'HighColor', 'TrueColor'))
    a = p.parse_args()
    f = a.factor
    if f < 2 or f > 6:
        raise SystemExit('factor must be 2..6')
    game = a.project / 'Game.agf'
    text = game.read_text(encoding='utf-8-sig')
    if 'scaled by tools/scale/scale-project.py' in text:
        raise SystemExit('Game.agf is already scaled; refusing to scale twice.')
    res = re.search(r'<CustomResolution>(\d+),(\d+)</CustomResolution>', text)
    if not res:
        raise SystemExit('No CustomResolution in Game.agf')
    log = {}
    w, h = int(res.group(1)) * f, int(res.group(2)) * f
    text = text.replace(res.group(0), f'<CustomResolution>{w},{h}</CustomResolution>')
    if a.color_depth:
        text = re.sub(r'<ColorDepth>\w+</ColorDepth>', f'<ColorDepth>{a.color_depth}</ColorDepth>', text, count=1)
    # sprite metadata must match the sprites actually stored (tools/ags/sprites.py scale enlarges them)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ags'))
    from spritefile import SpriteFile
    stored = SpriteFile.read(a.project / 'acsprset.spr').sprites
    def sprite_attr(m):
        s = stored.get(int(m.group(1)))
        if s is None:
            return m.group(0)
        log['Sprite.Width/Height'] = log.get('Sprite.Width/Height', 0) + 1
        return f'<Sprite Slot="{m.group(1)}" Width="{s.width}" Height="{s.height}"'
    text = re.sub(r'<Sprite Slot="(\d+)" Width="(\d+)" Height="(\d+)"', sprite_attr, text)
    for tag, tags, where in (('GUIs', GUI_TAGS, 'GUI'), ('Characters', CHAR_TAGS, 'Character')):
        s, e = section(text, tag)
        text = text[:s] + scale_tags(text[s:e], tags, f, log, where) + text[e:]
    for tag in ('Cursors', 'InventoryItems'):
        s, e = section(text, tag)
        text = text[:s] + scale_tags(text[s:e], ('HotspotX', 'HotspotY'), f, log, tag) + text[e:]
    s, e = section(text, 'Fonts')
    fonts = text[s:e]
    def font(m):
        block = m.group(0)
        block = scale_tags(block, FONT_TAGS, f, log, 'Font')
        if re.search(r'<SourceFilename>[^<]*\.ttf</SourceFilename>', block, re.I):
            block = scale_tags(block, ('PointSize',), f, log, 'Font(ttf)')
        else:
            block = scale_tags(block, ('SizeMultiplier',), f, log, 'Font(bitmap)')
        return block
    text = text[:s] + re.sub(r'<Font>.*?</Font>', font, fonts, flags=re.S) + text[e:]
    text = text.replace('</AGSEditorDocument>', MARK.format(f=f) + '\n</AGSEditorDocument>', 1)
    template = a.project / 'TemplateSettings.asc'
    ts = template.read_text(encoding='utf-8-sig')
    def opt(m):
        log['TemplateSettings'] = log.get('TemplateSettings', 0) + 1
        return f'{m.group(1)}{int(m.group(2)) * f};'
    ts2 = re.sub(r'(\[(?:' + '|'.join(TEMPLATE_KEYS) + r')\]\s*=\s*)(-?\d+)\s*;', opt, ts)
    backup = a.project / '.scale-backups' / time.strftime('%Y%m%d-%H%M%S')
    backup.mkdir(parents=True)
    shutil.copy2(game, backup / 'Game.agf'); shutil.copy2(template, backup / 'TemplateSettings.asc')
    game.write_text(text, encoding='utf-8')
    template.write_text(ts2, encoding='utf-8')
    print(f'Resolution {w}x{h}' + (f', colour depth {a.color_depth}' if a.color_depth else '') + f'. Backup: {backup}')
    for k, v in sorted(log.items()):
        print(f'  {k}: {v}')
    print('Not scaled: room backgrounds, masks, room scripts. Compile and look at every GUI.')


if __name__ == '__main__':
    main()
