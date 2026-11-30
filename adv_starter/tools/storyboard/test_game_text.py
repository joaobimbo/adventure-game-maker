"""Tests for check-game-text.py (book fidelity of the shipped text, speech tags).

    python tools/storyboard/test_game_text.py
"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('check_game_text', HERE / 'check-game-text.py')
cgt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cgt)


class SpeechTags(unittest.TestCase):
    def test_tags(self):
        for t in ['grunted the uncle.', 'he said,', 'she said, brightly. It is queer how out of touch.',
                  'I said shortly; which was just the answer he expected', 'I interrupted, really surprised.']:
            self.assertTrue(cgt.speech_tag(t), t)

    def test_not_tags(self):
        for t in ['The men said My dear fellow, and did nothing.', 'He began to write again.',
                  'He said he was a first-class agent.', 'I said Hang!--and let things slide.',
                  'I began to feel slightly uneasy.', 'The sun set; the dusk fell on the stream.']:
            self.assertFalse(cgt.speech_tag(t), t)


class Fidelity(unittest.TestCase):
    def run_check(self, script):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'book.txt').write_text('"It was the best of times," he said, "it was the worst of times."\nThe end.', encoding='utf-8')
            (d / 'room1.asc').write_text(script, encoding='utf-8')
            r = subprocess.run([sys.executable, str(HERE / 'check-game-text.py'), '--source', str(d / 'book.txt'), str(d / 'room1.asc')],
                               capture_output=True, text=True)
            return r.returncode, r.stdout

    def test_verbatim_and_abridged_pass(self):
        code, out = self.run_check('Narrate("It was the best of times.... The end.");\n')
        self.assertEqual(code, 0, out)

    def test_invented_text_fails_unless_marked(self):
        self.assertEqual(self.run_check('Narrate("It was a dark and stormy night.");\n')[0], 1)
        self.assertEqual(self.run_check('Narrate("It was a dark and stormy night.");   // new\n')[0], 0)

    def test_adapted_speech_tag_exempt(self):
        code, out = self.run_check('Narrate("he said,"); // adapted\n')
        self.assertEqual(code, 0, out)

    def test_no_recognized_text_fails(self):
        self.assertEqual(self.run_check('// no dialogue here\n')[0], 1)

    def test_speech_tag_fails(self):
        code, out = self.run_check('cHero.Say("It was the best of times,");\nNarrate("he said,");\n')
        self.assertEqual(code, 1)
        self.assertIn('Speech tags', out)


if __name__ == '__main__':
    unittest.main()
