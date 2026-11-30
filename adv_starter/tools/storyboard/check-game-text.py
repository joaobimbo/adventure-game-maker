#!/usr/bin/env python3
"""Check the player-facing text in AGS scripts and dialog files against the book.

Finds the strings passed to Narrate, Say, SetAim and Display (and "Name: text" lines in dialog
scripts), splits each at ellipses ("..." / "....", the game's abridgement marks) and reports
every fragment that does not occur verbatim in the source (whitespace and quote style ignored).
Lines marked on the same line with a "// new" or "// adapted" comment (as recorded in the storyboard), and Display build notes starting with
"[Work in progress]", are listed separately as intentional.

  python tools/storyboard/check-game-text.py --source source/book.txt room*.asc GlobalScript.asc tools/build/*.txt

It also flags speech tags in narration ("grunted the uncle.", "he said,", "she said, brightly. It's
queer..."): in a game the speaker is on screen, so the book's attribution only gets in the way. Drop
the tag, or keep what it carries ("he said, looking away" -> "He looked away. // adapted").
"""
import argparse
import glob
import re
import sys
from pathlib import Path

CALL = re.compile(r'\b(Narrate|Say|SetAim|Display)\("((?:[^"\\]|\\.)*)"\)')
DIALOG = re.compile(r'^([A-Za-z]\w*): (.+)$')
SPEECH_VERBS = {'said', 'says', 'asked', 'grunted', 'cried', 'murmured', 'answered', 'replied', 'exclaimed',
                'muttered', 'jerked', 'snapped', 'stammered', 'growled', 'continued', 'whispered', 'shouted',
                'added', 'began', 'interrupted', 'repeated'}
PRONOUNS = {'he', 'she', 'i', 'they', 'we'}
NOT_A_TAG_AFTER = {'to', 'that', 'he', 'she', 'it', 'they', 'i', 'we', 'him', 'her', 'me', 'us', 'them',
                   'nothing', 'something', 'so', 'his', 'my', 'their', 'our', 'a', 'an'}


def speech_tag(text):
    """True for narration that is a speaker attribution: 'grunted the uncle.', 'he said,',
    'she said, brightly. It is queer...' (the tag opens the line). Reported speech ('He said he was...')
    and ordinary narration ('He began to write') are not tags."""
    raw = re.findall(r"[A-Za-z']+", text)[:5]
    words = [w.lower() for w in raw]
    for i, w in enumerate(words[:3]):
        if w not in SPEECH_VERBS:
            continue
        after = words[i + 1] if i + 1 < len(words) else ''
        if i > 0 and i + 1 < len(raw) and raw[i + 1][0].isupper():
            return False   # 'I said Hang!': the words themselves are narrated
        if after in NOT_A_TAG_AFTER and not (i == 0 and after in ('the', 'my', 'his', 'her')):
            return False
        if i > 0 and words[0] not in PRONOUNS:
            return False
        first = re.split(r'(?<=[.!?])\s', text.strip())[0]
        return len(first) <= 70
    return False


def norm(s):
    s = s.replace('\\"', '"').replace('"', "'").replace('’', "'").replace('‘', "'").replace('_', '')   # _italics_ in the source
    return re.sub(r'\s+', ' ', s).strip().lower()   # a capital at a cut point is not a change of wording


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('files', nargs='+')
    a = p.parse_args()
    book = norm(a.source.read_text(encoding='utf-8-sig'))
    files = sorted({f for pat in a.files for f in glob.glob(pat)})
    if not files:
        print('No input files matched.', file=sys.stderr)
        return 1
    problems, new, checked, tags = [], [], 0, []
    for f in files:
        for n, line in enumerate(Path(f).read_text(encoding='utf-8-sig').splitlines(), 1):
            texts = [m.group(2) for m in CALL.finditer(line)]
            if f.endswith('.txt'):
                m = DIALOG.match(line)
                if m:
                    texts.append(m.group(2))
            for text in texts:
                checked += 1
                if 'Narrate(' in line and not re.search(r'//\s*(new|adapted)\b', line) and speech_tag(text):
                    tags.append(f'{f}:{n}: "{text[:80]}"')
                if text.startswith('[Work in progress]') or re.search(r'//\s*(new|adapted)\b', line):
                    new.append(f'{f}:{n}: {text[:80]}')
                    continue
                for frag in re.split(r'\.{3,4}', text):
                    frag = frag.strip(' .')
                    if len(frag) > 3 and norm(frag) not in book:
                        problems.append(f'{f}:{n}: not in the book: "{frag[:90]}"')
    print(f'{checked} game texts checked in {len(files)} files.')
    if new:
        print('Marked new/adapted or build notes (not checked):\n  ' + '\n  '.join(new))
    if tags:
        print('Speech tags in narration (the speaker is on screen; drop the tag or keep only the action):\n  ' + '\n  '.join(tags))
    if problems:
        print('Not verbatim:\n  ' + '\n  '.join(problems))
    if checked == 0:
        print('No player-facing text was recognized.', file=sys.stderr)
        return 1
    if problems or tags:
        return 1
    print('Everything else is the book\'s wording (abridged only at ellipses).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
