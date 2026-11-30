#!/usr/bin/env python3
"""Prepare the audio request (music, stings, ambience, effects) from the storyboard, the way
art-handoff.py prepares the pictures. No audio is generated here.

Reads:
  storyboard.sound_direction : {"idea", "instruments", "avoid", "silence", "motifs", "format"} (text)
  node.sound                 : {"kind": "music|sting|ambience|effect", "file": "sfx-steam-whistle",
                                "plays": where and when, "length": "3 s", "loop": true|false,
                                "prompt": for the generator, "notes": ...}
  node.source                : the passage the cue comes from (every cue should cite one)

  python tools/storyboard/audio-handoff.py --input design/storyboard.json --output design/audio-handoff.md [--root ID] [--force]

The request asks for full-quality downloads saved untouched as design/generated-audio/<file>.<ext>, with
a provenance line each; the director converts them to small Ogg Vorbis files (see FORMAT) and wires
them into the game. Cues without a source passage are listed as warnings: sound should agree with the
book the way the art and the text do.
"""
import argparse
import json
import sys
from pathlib import Path

KINDS = [('music', 'Music: looping pieces, instrumental'), ('sting', 'Stings: a few seconds, ending in silence'),
         ('ambience', 'Ambience: one seamless loop per room, no music, no words'), ('effect', 'Effects: on the line or action that names them')]
DIRECTION = [('idea', 'The idea'), ('instruments', 'Instruments and era'), ('avoid', 'Avoid'), ('silence', 'Silence'),
             ('motifs', 'Returning themes'), ('format', 'Format and budget')]
FORMAT = ('In the game: Ogg Vorbis, kept small. Music stereo ~48 kbps at 22 kHz as 1.5-2 min loops; ambience mono '
          '~32 kbps at 22 kHz as 30 s seamless loops; effects mono 32-40 kbps at 22 kHz, trimmed tight. About 7 MB '
          'covers two parts of a long book. Generate at full quality: the size is cut at conversion. A piece that '
          'sounds harsh at that rate (a solo instrument\'s high notes) goes up one step on its own.')
LENGTHS = {'music': '1.5-2 min, loops', 'sting': '5-15 s, ends in silence', 'ambience': '30 s, seamless loop', 'effect': 'as short as possible'}


def walk(nodes, path=()):
    for node in nodes:
        yield node, path
        yield from walk(node.get('children', []), path + (node,))


def find(nodes, ident):
    for node, _ in walk(nodes):
        if node.get('id') == ident:
            return node
    return None


def cell(text):
    return ' '.join(str(text or '').split()).replace('|', '/')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--input', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--root', help='limit to this node and its children')
    p.add_argument('--force', action='store_true', help='replace an existing output file')
    a = p.parse_args()
    try:
        data = json.loads(a.input.read_text(encoding='utf-8'))
        nodes = data.get('nodes', [])
        if a.root:
            root = find(nodes, a.root)
            if root is None:
                raise ValueError(f'no node {a.root}')
            nodes = [root]
        cues = {k: [] for k, _ in KINDS}
        warnings, names = [], set()
        for node, path in walk(nodes):
            sound = node.get('sound')
            if not sound:
                continue
            kind = sound.get('kind')
            if kind not in cues:
                raise ValueError(f"{node['id']}: sound.kind must be one of {', '.join(cues)}")
            name = sound.get('file') or node['id']
            if name in names:
                warnings.append(f'`{name}` is used by more than one cue')
            names.add(name)
            if not (node.get('source') or '').strip():
                warnings.append(f"{node['id']} (`{name}`): no source passage")
            if not (sound.get('prompt') or '').strip():
                warnings.append(f"{node['id']} (`{name}`): no prompt")
            where = ' / '.join(n.get('title', n['id']) for n in path[-2:])
            cues[kind].append((name, sound, node, where))
        total = sum(len(v) for v in cues.values())
        direction = data.get('sound_direction', {})
        out = [f"# Audio request — {data.get('title', 'untitled')}", '',
               f'Generated from `{a.input.as_posix()}` by `tools/storyboard/audio-handoff.py`: {total} cues. No audio was generated.', '',
               'Save each download **untouched** in `design/generated-audio/` under the exact name given (keep the '
               "generator's extension, `.mp3` or `.wav`), and add a line to `design/generated-audio/provenance.md`: file, "
               'generator and plan, prompt, date. Use only output whose terms allow use in a published game; library '
               'recordings only with a licence that allows it (CC0 preferred). Generate two or three takes of each music '
               'piece; keep the best under the name given.', '']
        style = [direction[k].strip() for k, _ in DIRECTION if k in ('idea', 'instruments', 'avoid') and direction.get(k, '').strip()]
        if style:
            out += ['**Paste once at the start of a music session (style):**', '', '> ' + ' '.join(style), '']
        out += ['## Sound direction', '']
        for key, title in DIRECTION:
            if direction.get(key, '').strip():
                out.append(f'- **{title}:** {cell(direction[key])}')
        out += [f'- **Size (director):** {FORMAT}', '']
        for kind, title in KINDS:
            if not cues[kind]:
                continue
            out += [f'## {title}', '', '| File | Length | Plays | Book | Prompt |', '|---|---|---|---|---|']
            for name, sound, node, where in cues[kind]:
                length = sound.get('length') or LENGTHS[kind]
                if sound.get('loop') and 'loop' not in length:
                    length += ', loops'
                plays = sound.get('plays') or where
                out.append(f"| `{name}` | {cell(length)} | {cell(plays)} | {cell(node.get('source'))} | {cell(sound.get('prompt'))} |")
            out.append('')
        if warnings:
            out += ['## Warnings', ''] + [f'- {w}' for w in warnings] + ['']
        a.output.parent.mkdir(parents=True, exist_ok=True)
        with a.output.open('w' if a.force else 'x', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(out))
        print(f'Wrote {a.output}: {total} cues ({", ".join(f"{len(cues[k])} {k}" for k, _ in KINDS)}). '
              f'{len(warnings)} warning(s). No audio was generated.')
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
