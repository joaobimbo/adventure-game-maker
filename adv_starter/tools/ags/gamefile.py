#!/usr/bin/env python3
"""Edit an AGS 3.6.3 Game.agf from Python: characters, views, inventory, dialogs, GUI controls,
script modules, event bindings and settings. Untouched parts of the file stay byte-identical.

    python tools/ags/gamefile.py info [--project .] [characters|views|inventory|dialogs|guis|modules|rooms]
    python tools/ags/gamefile.py setting GameName "My Adventure"
    python tools/ags/gamefile.py view add --name vDoctorTalk --loops "301,302;301,302;301,302;301,302" [--delays "0,0;..."]
    python tools/ags/gamefile.py view frames --name vDoctorTalk --loops "..."          # replace a view's loops
    python tools/ags/gamefile.py character add --script cDoctor --name "the doctor" --view vDoctor [--speech-view V]
          [--idle-view V] [--room 5] [--x 740] [--y 430] [--speech-color 59164] [--not-clickable]
    python tools/ags/gamefile.py character set --script cDoctor StartX=700 Baseline=0
    python tools/ags/gamefile.py inventory add --script iLetters --name "letters" --image 312 [--cursor 312]
    python tools/ags/gamefile.py inventory set --script iLetters Image=312 CursorImage=312
    python tools/ags/gamefile.py dialog add --script dDoctor --file tools/build/dDoctor.txt --option "Text|show|say" ...
    python tools/ags/gamefile.py dialog set --script dDoctor [--file f] [--option ...]   # options replace all
    python tools/ags/gamefile.py gui button --gui gMain --name btnHotspots --left 528 --top 3 --width 45 --height 120
          --text "?" --onclick btnHotspots_OnClick [--image 0] [--like btnInvDown]
    python tools/ags/gamefile.py gui set --gui gMain --control invMain Left=576 Width=384
    python tools/ags/gamefile.py module add --name Storytelling --header Storytelling.ash --script Storytelling.asc
    python tools/ags/gamefile.py bind --character cDoctor --event AnyClick [--function cDoctor_AnyClick]
    python tools/ags/gamefile.py bind --inventory iLetters --event OtherClick [--function iLetters_OtherClick]

Views, characters and dialogs may be named by script name or ID. New items get the next free ID.
Every write makes a backup in .agf-backups/. Close the AGS editor first.
"""
import argparse
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agfxml import Doc  # noqa: E402

CHAR_EVENTS = {'LookAt': 0, 'Interact': 1, 'Talk': 2, 'UseInv': 3, 'AnyClick': 4, 'PickUp': 5, 'Mode8': 6, 'Mode9': 7}
INV_EVENTS = {'LookAt': 0, 'Interact': 1, 'UseInv': 2, 'Talk': 3, 'OtherClick': 4}   # order checked against the AGS compiler


class GameFile:
    def __init__(self, project):
        self.root = Path(project).resolve()
        self.path = self.root / 'Game.agf'
        raw = self.path.read_bytes()
        self.bom = raw.startswith(b'\xef\xbb\xbf')
        self.original = raw
        self.doc = Doc(raw.decode('utf-8-sig'))

    # ------------------------------------------------------------ lookup
    @property
    def game(self):
        return self.doc.find('AGSEditorDocument/Game')

    def items(self, tag):
        return list(self.game.iter(tag))

    def views(self):
        return [v for v in self.items('View') if v.child('Loops') is not None]

    def by_name(self, tag, name, key):
        for n in (self.views() if tag == 'View' else self.items(tag)):
            if self.doc.value(n, key) == str(name) or self.doc.value(n, 'ID') == str(name):
                return n
        raise SystemExit(f'No {tag} named {name}')

    def view_id(self, name):
        if name in (None, '', '0'):
            return 0
        return int(self.doc.value(self.by_name('View', name, 'Name'), 'ID'))

    def next_id(self, nodes, start=0):
        ids = [int(self.doc.value(n, 'ID')) for n in nodes]
        return max(ids) + 1 if ids else start

    # ------------------------------------------------------------ commands
    def setting(self, key, value):
        s = self.game.child('Settings')
        if s.child(key) is None:
            raise SystemExit(f'No setting {key}')
        self.doc.set_value(s, key, value)

    def view_xml(self, ident, name, loops, delays):
        nl = self.doc.nl
        def frame(i, img, delay):
            return (f'<ViewFrame>{nl}  <Delay>{delay}</Delay>{nl}  <Flipped>False</Flipped>{nl}  <ID>{i}</ID>{nl}'
                    f'  <Image>{img}</Image>{nl}  <Sound>0</Sound>{nl}</ViewFrame>')
        out = [f'<View>', f'  <ID>{ident}</ID>', f'  <Name>{name}</Name>', '  <Loops>']
        for li, frames in enumerate(loops):
            out += ['    <Loop>', f'      <ID>{li}</ID>', '      <RunNextLoop>False</RunNextLoop>', '      <Frames>']
            for fi, img in enumerate(frames):
                d = delays[li][fi] if delays else 0
                out += ['        ' + l for l in frame(fi, img, d).split(nl)]
            out += ['      </Frames>', '    </Loop>']
        out += ['  </Loops>', '</View>']
        return nl.join(out)

    def view_add(self, name, loops, delays):
        if any(self.doc.value(v, 'Name') == name for v in self.views()):
            raise SystemExit(f'View {name} exists; use view frames')
        self.check_sprites([s for l in loops for s in l])
        ident = self.next_id(self.views(), 1)
        folder = self.views()[0].parent if self.views() else next(n for n in self.game.child('Views').iter('Views') if n is not self.game.child('Views'))
        self.doc.append(folder, self.view_xml(ident, name, loops, delays))
        return ident

    def view_frames(self, name, loops, delays):
        v = self.by_name('View', name, 'Name')
        self.check_sprites([s for l in loops for s in l])
        ident = self.doc.value(v, 'ID')
        ind = self.doc.indent_of(v)
        from agfxml import reindent
        self.doc.splice(v.start, v.end, reindent(self.view_xml(ident, self.doc.value(v, 'Name'), loops, delays), ind, self.doc.nl))

    def check_sprites(self, slots):
        known = set(int(s) for s in re.findall(r'<Sprite Slot="(\d+)"', self.doc.text))
        missing = sorted(set(slots) - known)
        if missing:
            raise SystemExit(f'Sprites not in the project: {missing}')

    def character_add(self, script, name, view, speech, idle, room, x, y, color, clickable):
        chars = self.items('Character')
        if any(self.doc.value(c, 'ScriptName') == script for c in chars):
            raise SystemExit(f'Character {script} exists; use character set')
        tmpl = chars[0]
        xml = self.doc.raw(tmpl)
        ident = self.next_id(chars)
        self.doc.insert_after(chars[-1], xml)
        c = self.items('Character')[-1]
        values = {'ID': ident, 'ScriptName': script, 'RealName': name, 'NormalView': self.view_id(view), 'SpeechView': self.view_id(speech),
                  'IdleView': self.view_id(idle), 'StartingRoom': room, 'StartX': x, 'StartY': y, 'SpeechColor': color,
                  'Clickable': 'True' if clickable else 'False', 'BlinkingView': 0, 'ThinkingView': 0, 'Baseline': 0, 'Transparency': 0}
        for k, v in values.items():
            c = self.items('Character')[-1]
            self.doc.set_value(c, k, v)
        for e in list(self.items('Character')[-1].iter('Event')):
            pass
        c = self.items('Character')[-1]
        for e in [e for e in c.iter('Event')]:
            idx = e.attrs['Index']
            e = [x for x in self.items('Character')[-1].iter('Event') if x.attrs['Index'] == idx][0]
            if e.inner_start != e.end:
                self.doc.set_value(e, None, '')
        return ident

    def character_set(self, script, pairs):
        for k, v in pairs:
            c = self.by_name('Character', script, 'ScriptName')
            if k in ('NormalView', 'SpeechView', 'IdleView', 'BlinkingView', 'ThinkingView') and not v.isdigit():
                v = self.view_id(v)
            self.doc.set_value(c, k, v)

    def inventory_add(self, script, name, image, cursor):
        items = self.items('InventoryItem')
        if not items:
            raise SystemExit('Game.agf has no inventory item to copy (Tumbleweed needs at least one anyway)')
        if any(self.doc.value(i, 'Name') == script for i in items):
            raise SystemExit(f'Inventory item {script} exists')
        self.check_sprites([image, cursor or image])
        self.doc.insert_after(items[-1], self.doc.raw(items[0]))
        ident = self.next_id(items, 1)
        for k, v in (('ID', ident), ('Name', script), ('Description', name), ('Image', image), ('CursorImage', cursor or image), ('PlayerStartsWithItem', 'False')):
            self.doc.set_value(self.items('InventoryItem')[-1], k, v)
        for idx in [e.attrs['Index'] for e in self.items('InventoryItem')[-1].iter('Event')]:
            e = [x for x in self.items('InventoryItem')[-1].iter('Event') if x.attrs['Index'] == idx][0]
            if e.inner_start != e.end:
                self.doc.set_value(e, None, '')
        return ident

    def inventory_set(self, script, pairs):
        for k, v in pairs:
            if k in ('Image', 'CursorImage'):
                self.check_sprites([int(v)])
            self.doc.set_value(self.by_name('InventoryItem', script, 'Name'), k, v)

    def dialog_options(self, dlg, options):
        opts_node = dlg.child('DialogOptions')
        for o in list(opts_node.kids('DialogOption'))[::-1]:
            self.doc.remove(o)
        nl = self.doc.nl
        for i, spec in enumerate(options, start=1):
            text, show, say = (spec.split('|') + ['true', 'false'])[:3]
            b = lambda s: 'True' if s.strip().lower() in ('1', 'true', 'yes', 'show', 'say') else 'False'
            from xml.sax.saxutils import escape
            xml = nl.join(['<DialogOption>', f'  <ID>{i}</ID>', f'  <Say>{b(say)}</Say>', f'  <Show>{b(show)}</Show>',
                           f'  <Text xml:space="preserve">{escape(text)}</Text>', '</DialogOption>'])
            dlg = self.by_name('Dialog', self.doc.value(dlg, 'Name'), 'Name')
            self.doc.append(dlg.child('DialogOptions'), xml)

    def dialog_add(self, script, file, options):
        dialogs = self.items('Dialog')
        if any(self.doc.value(d, 'Name') == script for d in dialogs):
            raise SystemExit(f'Dialog {script} exists; use dialog set')
        self.doc.insert_after(dialogs[-1], self.doc.raw(dialogs[0]))
        d = self.items('Dialog')[-1]
        self.doc.set_value(d, 'ID', self.next_id(dialogs))
        self.doc.set_value(self.items('Dialog')[-1], 'Name', script)
        self.dialog_set(script, file or None, options or [])

    def dialog_set(self, script, file, options):
        d = self.by_name('Dialog', script, 'Name')
        if file:
            text = Path(file).read_text(encoding='utf-8').replace('\r\n', '\n')
            if ']]>' in text:
                raise SystemExit('dialog script cannot contain ]]>')
            self.doc.set_value(d, 'Script', text.replace('\n', self.doc.nl), cdata=True)
        if options:
            self.dialog_options(self.by_name('Dialog', script, 'Name'), options)

    def gui(self, name):
        for g in self.items('GUIMain'):
            n = g.kids()[0]
            if self.doc.value(n, 'Name') == name:
                return g
        raise SystemExit(f'No GUI {name}')

    def control(self, gui, name):
        for c in self.gui(gui).child('Controls').kids():
            if self.doc.value(c, 'Name') == name:
                return c
        raise SystemExit(f'No control {name} on {gui}')

    def gui_button(self, gui, name, like, values):
        controls = self.gui(gui).child('Controls')
        if any(self.doc.value(c, 'Name') == name for c in controls.kids()):
            raise SystemExit(f'{name} exists on {gui}; use gui set')
        buttons = controls.kids('GUIButton')
        sample = self.control(gui, like) if like else buttons[-1]
        ident = max(int(self.doc.value(c, 'ID')) for c in controls.kids()) + 1
        self.doc.insert_after(controls.kids()[-1], self.doc.raw(sample))
        values = {'ID': ident, 'Name': name, 'ZOrder': ident, **values}
        for k, v in values.items():
            self.doc.set_value(self.gui(gui).child('Controls').kids()[-1], k, v)
        return ident

    def gui_set(self, gui, control, pairs):
        for k, v in pairs:
            node = self.control(gui, control) if control else self.gui(gui).kids()[0]
            self.doc.set_value(node, k, v)

    def module_add(self, name, header, script):
        for f in (header, script):
            if not (self.root / f).exists():
                raise SystemExit(f'{f} does not exist')
        if re.search(rf'<FileName>{re.escape(script)}</FileName>', self.doc.text):
            raise SystemExit(f'{script} is already registered')
        # modules compile in order and must come before the global script
        pairs = [p for p in self.items('ScriptAndHeader') if 'GlobalScript.as' not in self.doc.raw(p)]
        pos = self.items('ScriptAndHeader').index(pairs[-1]) + 1
        self.doc.insert_after(pairs[-1], self.doc.raw(pairs[-1]))
        key = random.randint(10 ** 8, 2 ** 31 - 1)
        for which, fname in (('ScriptAndHeader_Header', header), ('ScriptAndHeader_Script', script)):
            for tag, val in (('FileName', fname), ('Name', name), ('Description', ''), ('Author', ''), ('Version', ''), ('Key', key)):
                s = self.items('ScriptAndHeader')[pos].child(which).child('Script')
                self.doc.set_value(s, tag, val)

    def bind(self, kind, script, event, function):
        table = CHAR_EVENTS if kind == 'Character' else INV_EVENTS
        if event == 'All':   # Tumbleweed style: every event to one handler (e.g. iX_OtherClick)
            for ev in table:
                self.bind(kind, script, ev, function or f'{script}_OtherClick')
            return
        if event not in table:
            raise SystemExit(f'Unknown event {event}; known: {", ".join(table)}')
        key = 'ScriptName' if kind == 'Character' else 'Name'
        node = self.by_name(kind, script, key)
        e = [x for x in node.iter('Event') if x.attrs.get('Index') == str(table[event])][0]
        self.doc.set_value(e, None, function or f'{script}_{event}')

    # ------------------------------------------------------------ output
    def save(self):
        data = (b'\xef\xbb\xbf' if self.bom else b'') + self.doc.text.encode('utf-8')
        if data == self.original:
            return None
        backup = self.root / '.agf-backups' / time.strftime('%Y%m%d-%H%M%S')
        backup.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.path, backup / 'Game.agf')
        tmp = self.path.with_suffix('.agf.tmp')
        tmp.write_bytes(data)
        Doc(self.doc.text)  # re-parse check
        tmp.replace(self.path)
        return backup

    def info(self, what):
        d, out = self.doc, []
        if what in (None, 'characters'):
            out.append('Characters:')
            for c in self.items('Character'):
                ev = [e for e in c.iter('Event') if e.inner_start != e.end]
                out.append(f"  {d.value(c, 'ID'):>3} {d.value(c, 'ScriptName'):<14} {d.value(c, 'RealName'):<28} room {d.value(c, 'StartingRoom')} "
                           f"({d.value(c, 'StartX')},{d.value(c, 'StartY')}) views {d.value(c, 'NormalView')}/{d.value(c, 'SpeechView')}/{d.value(c, 'IdleView')} "
                           + ' '.join(f"[{e.attrs['Index']}]{d.value(e)}" for e in ev))
        if what in (None, 'views'):
            out.append('Views:')
            for v in self.views():
                loops = [[d.value(f, 'Image') for f in l.iter('ViewFrame')] for l in v.iter('Loop')]
                out.append(f"  {d.value(v, 'ID'):>3} {d.value(v, 'Name'):<20} " + ' | '.join(','.join(l) for l in loops))
        if what in (None, 'inventory'):
            out.append('Inventory:')
            for i in self.items('InventoryItem'):
                out.append(f"  {d.value(i, 'ID'):>3} {d.value(i, 'Name'):<14} \"{d.value(i, 'Description')}\" image {d.value(i, 'Image')}")
        if what in (None, 'dialogs'):
            out.append('Dialogs:')
            for g in self.items('Dialog'):
                opts = [f"{d.value(o, 'Text')}{'' if d.value(o, 'Show') == 'True' else ' (hidden)'}" for o in g.iter('DialogOption')]
                out.append(f"  {d.value(g, 'ID'):>3} {d.value(g, 'Name')}: " + '; '.join(opts))
        if what in (None, 'guis'):
            out.append('GUIs:')
            for g in self.items('GUIMain'):
                n = g.kids()[0]
                ctrls = [d.value(c, 'Name') for c in g.child('Controls').kids()] if g.child('Controls') else []
                out.append(f"  {d.value(n, 'ID'):>3} {d.value(n, 'Name'):<12} {d.value(n, 'Left')},{d.value(n, 'Top')} {d.value(n, 'Width')}x{d.value(n, 'Height')}: {', '.join(ctrls)}")
        if what in (None, 'modules'):
            out.append('Script modules: ' + ', '.join(d.value(s, 'FileName') for s in self.items('Script') if d.value(s, 'IsHeader') == 'False'))
        if what in (None, 'rooms'):
            out.append('Rooms: ' + ', '.join(f"{d.value(r, 'Number')} {d.value(r, 'Description')}" for r in self.items('UnloadedRoom')))
        return '\n'.join(out)


def loops_arg(text):
    return [[int(x) for x in loop.split(',') if x.strip()] for loop in text.split(';')]


def pairs_arg(items):
    out = []
    for it in items:
        k, _, v = it.partition('=')
        if not _:
            raise SystemExit(f'expected Key=Value, got {it}')
        out.append((k, v))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--project', type=Path, default=Path('.'))
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('info'); s.add_argument('what', nargs='?')
    s = sub.add_parser('setting'); s.add_argument('key'); s.add_argument('value')
    v = sub.add_parser('view').add_subparsers(dest='sub', required=True)
    for n in ('add', 'frames'):
        x = v.add_parser(n); x.add_argument('--name', required=True); x.add_argument('--loops', required=True); x.add_argument('--delays')
    c = sub.add_parser('character').add_subparsers(dest='sub', required=True)
    x = c.add_parser('add')
    for k in ('--script', '--name', '--view'):
        x.add_argument(k, required=True)
    x.add_argument('--speech-view'); x.add_argument('--idle-view')
    x.add_argument('--room', type=int, default=-1); x.add_argument('--x', type=int, default=0); x.add_argument('--y', type=int, default=0)
    x.add_argument('--speech-color', type=int, default=65535); x.add_argument('--not-clickable', action='store_true')
    x = c.add_parser('set'); x.add_argument('--script', required=True); x.add_argument('pairs', nargs='+')
    i = sub.add_parser('inventory').add_subparsers(dest='sub', required=True)
    x = i.add_parser('add'); x.add_argument('--script', required=True); x.add_argument('--name', required=True)
    x.add_argument('--image', type=int, required=True); x.add_argument('--cursor', type=int)
    x = i.add_parser('set'); x.add_argument('--script', required=True); x.add_argument('pairs', nargs='+')
    dg = sub.add_parser('dialog').add_subparsers(dest='sub', required=True)
    for n in ('add', 'set'):
        x = dg.add_parser(n); x.add_argument('--script', required=True); x.add_argument('--file'); x.add_argument('--option', action='append', default=[])
    gu = sub.add_parser('gui').add_subparsers(dest='sub', required=True)
    x = gu.add_parser('button'); x.add_argument('--gui', required=True); x.add_argument('--name', required=True); x.add_argument('--like')
    for k in ('--left', '--top', '--width', '--height', '--image'):
        x.add_argument(k, type=int)
    x.add_argument('--text'); x.add_argument('--onclick')
    x = gu.add_parser('set'); x.add_argument('--gui', required=True); x.add_argument('--control'); x.add_argument('pairs', nargs='+')
    m = sub.add_parser('module').add_subparsers(dest='sub', required=True)
    x = m.add_parser('add'); x.add_argument('--name', required=True); x.add_argument('--header', required=True); x.add_argument('--script', required=True)
    b = sub.add_parser('bind'); b.add_argument('--character'); b.add_argument('--inventory'); b.add_argument('--event', required=True); b.add_argument('--function')
    a = p.parse_args()
    g = GameFile(a.project)
    if a.cmd == 'info':
        print(g.info(a.what)); return 0
    if sys.platform == 'win32' and 'AGSEditor.exe' in subprocess.run(['tasklist', '/FI', 'IMAGENAME eq AGSEditor.exe'], capture_output=True, text=True).stdout:
        raise SystemExit('Close the AGS editor first.')
    msg = ''
    if a.cmd == 'setting':
        g.setting(a.key, a.value)
    elif a.cmd == 'view':
        loops = loops_arg(a.loops); delays = loops_arg(a.delays) if a.delays else None
        if a.sub == 'add':
            msg = f'view {a.name} = {g.view_add(a.name, loops, delays)}'
        else:
            g.view_frames(a.name, loops, delays)
    elif a.cmd == 'character':
        if a.sub == 'add':
            msg = f'character {a.script} = {g.character_add(a.script, a.name, a.view, a.speech_view, a.idle_view, a.room, a.x, a.y, a.speech_color, not a.not_clickable)}'
        else:
            g.character_set(a.script, pairs_arg(a.pairs))
    elif a.cmd == 'inventory':
        if a.sub == 'add':
            msg = f'inventory {a.script} = {g.inventory_add(a.script, a.name, a.image, a.cursor)}'
        else:
            g.inventory_set(a.script, pairs_arg(a.pairs))
    elif a.cmd == 'dialog':
        (g.dialog_add if a.sub == 'add' else g.dialog_set)(a.script, a.file, a.option)
    elif a.cmd == 'gui':
        if a.sub == 'button':
            vals = {k: v for k, v in (('Left', a.left), ('Top', a.top), ('Width', a.width), ('Height', a.height), ('Image', a.image), ('Text', a.text), ('OnClick', a.onclick)) if v is not None}
            msg = f'button {a.name} = control {g.gui_button(a.gui, a.name, a.like, vals)}'
        else:
            g.gui_set(a.gui, a.control, pairs_arg(a.pairs))
    elif a.cmd == 'module':
        g.module_add(a.name, a.header, a.script)
    elif a.cmd == 'bind':
        if bool(a.character) == bool(a.inventory):
            raise SystemExit('give --character or --inventory')
        g.bind('Character' if a.character else 'InventoryItem', a.character or a.inventory, a.event, a.function)
    backup = g.save()
    print((msg + '. ' if msg else '') + (f'Game.agf saved (backup {backup}).' if backup else 'No change.'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
