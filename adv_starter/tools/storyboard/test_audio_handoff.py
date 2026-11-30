"""Tests for the sound parts of the storyboard: validation and audio-handoff.py.

    python tools/storyboard/test_audio_handoff.py
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('storyboard', HERE / 'storyboard.py')
storyboard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storyboard)


def board(**extra):
    data = {'version': 1, 'title': 'Test book', 'nodes': [
        {'id': 'room-river', 'type': 'room', 'title': 'The river', 'status': 'proposed', 'source': 'Part II, lines 1386-1400', 'children': [
            {'id': 'cue-river', 'type': 'note', 'title': 'Up the river', 'status': 'proposed', 'source': 'Part II, line 1447',
             'sound': {'kind': 'music', 'file': 'mus-up-the-river', 'plays': 'Room 21', 'prompt': 'A slow heavy pulse.', 'loop': True}},
            {'id': 'cue-whistle', 'type': 'note', 'title': 'The whistle', 'status': 'proposed',
             'sound': {'kind': 'effect', 'file': 'sfx-steam-whistle', 'prompt': 'A shrill steam whistle.'}}]}]}
    data.update(extra)
    return data


class Validation(unittest.TestCase):
    def test_sound_is_valid(self):
        storyboard.validate(board(sound_direction={'idea': 'Silence first.', 'format': 'Ogg'}))

    def test_bad_kind(self):
        b = board(); b['nodes'][0]['children'][0]['sound']['kind'] = 'song'
        with self.assertRaises(ValueError):
            storyboard.validate(b)

    def test_bad_file_name(self):
        b = board(); b['nodes'][0]['children'][0]['sound']['file'] = 'Mus River.mp3'
        with self.assertRaises(ValueError):
            storyboard.validate(b)

    def test_sound_direction_text_only(self):
        with self.assertRaises(ValueError):
            storyboard.validate(board(sound_direction={'idea': 3}))


class Handoff(unittest.TestCase):
    def test_request(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'storyboard.json').write_text(json.dumps(board(sound_direction={'idea': 'A book about silence.', 'instruments': 'Cello, harmonium.'})), encoding='utf-8')
            r = subprocess.run([sys.executable, str(HERE / 'audio-handoff.py'), '--input', str(d / 'storyboard.json'), '--output', str(d / 'audio.md')],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            text = (d / 'audio.md').read_text(encoding='utf-8')
            self.assertIn('`mus-up-the-river`', text)
            self.assertIn('Part II, line 1447', text)
            self.assertIn('A book about silence. Cello, harmonium.', text)
            self.assertIn('Ogg Vorbis', text)
            self.assertIn('cue-whistle (`sfx-steam-whistle`): no source passage', text)   # every cue should cite the book


if __name__ == '__main__':
    unittest.main()
