import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = Path(__file__).with_name('ags_find.py')


class LocatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'Game.agf').write_text('''<AGSEditorDocument><Game><Characters><CharacterFolder><Characters><Character><ScriptName>cGuide</ScriptName><RealName>Guide</RealName><StartingRoom>2</StartingRoom><Interactions><ScriptModule>GlobalScript.asc</ScriptModule><Event Index="4">cGuide_AnyClick</Event><Event Index="5" /></Interactions></Character></Characters></CharacterFolder></Characters><Dialogs><DialogFolder><Dialogs><Dialog><ID>4</ID><Name>dGuide</Name><DialogOptions><DialogOption><ID>1</ID><Text>Hello</Text></DialogOption></DialogOptions></Dialog></Dialogs></DialogFolder></Dialogs></Game></AGSEditorDocument>''', encoding='utf8')
        (self.root / 'GlobalScript.asc').write_text('function cGuide_AnyClick(Character *c, CursorMode mode) {}\nfunction Begin() { dGuide.Start(); }\n', encoding='utf8')
        (self.root / 'room2.asc').write_text('function room_Load() { Begin(); }\n', encoding='utf8')

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), '--project', str(self.root), *args], text=True, capture_output=True)

    def test_character_and_dialog(self):
        result = self.run_cli('character', 'cGuide')
        self.assertEqual(result.returncode, 0)
        self.assertIn('event 4 (AnyClick)', result.stdout)
        self.assertIn('GlobalScript.asc:1', result.stdout)
        result = self.run_cli('dialog', 'dGuide')
        self.assertIn('option 1: Hello', result.stdout)
        self.assertIn('GlobalScript.asc:2', result.stdout)

    def test_json_limit_room_and_bad_identifier(self):
        result = self.run_cli('--json', '--limit', '1', 'symbol', 'Begin')
        data = json.loads(result.stdout)
        self.assertTrue(any('more matches' in line for line in data['lines']))
        result = self.run_cli('refs', 'Begin', '--room', '2')
        self.assertIn('room2.asc:1', result.stdout)
        self.assertNotIn('GlobalScript.asc', result.stdout)
        self.assertEqual(self.run_cli('character', '../bad').returncode, 2)


if __name__ == '__main__':
    unittest.main()
