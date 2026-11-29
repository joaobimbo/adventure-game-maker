import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = str(Path(__file__).with_name('ags-properties.py'))

class PropertyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.game = self.root / 'Game.agf'
        self.original = b'''<?xml version="1.0"?><Game><Characters><Character><ID>2</ID><ScriptName>cLawyer</ScriptName><SpeechColor>65535</SpeechColor><SpeechView>2</SpeechView><Clickable>True</Clickable><Interactions><Event Index="4">cLawyer_AnyClick</Event></Interactions></Character></Characters><Dialogs><Dialog><Name>dTest</Name><Script><![CDATA[@S\nreturn]]></Script></Dialog></Dialogs></Game>'''
        self.game.write_bytes(self.original)

    def tearDown(self):
        self.temp.cleanup()

    def call(self, *args):
        return subprocess.run([sys.executable, CLI, '--project', str(self.root), *args], text=True, capture_output=True)

    def test_discover_and_guarded_update(self):
        result = self.call('find', '--type', 'character', '--name', 'cLawyer', '--match', 'speech')
        self.assertEqual(result.returncode, 0)
        self.assertIn('SpeechColor = 65535', result.stdout)
        self.assertIn('SpeechView = 2', result.stdout)
        hash_ = hashlib.sha256(self.original).hexdigest()
        result = self.call('set', '--type', 'character', '--name', 'cLawyer', '--property', 'SpeechColor', '--value', '31', '--expect', '65535', '--sha256', hash_)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b'<SpeechColor>31</SpeechColor>', self.game.read_bytes())
        self.assertIn(b'<![CDATA[@S\nreturn]]>', self.game.read_bytes())
        self.assertEqual(list((self.root / '.ags-property-backups').glob('Game-*.agf'))[0].read_bytes(), self.original)
        self.assertNotEqual(self.call('set', '--type', 'character', '--name', 'cLawyer', '--property', 'SpeechColor', '--value', '1', '--expect', '65535', '--sha256', hash_).returncode, 0)

    def test_refuses_structural_or_wrong_type(self):
        hash_ = hashlib.sha256(self.original).hexdigest()
        for prop, value, old in [('ID', '3', '2'), ('SpeechView', '3', '2'), ('SpeechColor', 'blue', '65535'), ('Clickable', 'yes', 'True')]:
            result = self.call('set', '--type', 'character', '--name', 'cLawyer', '--property', prop, '--value', value, '--expect', old, '--sha256', hash_)
            self.assertNotEqual(result.returncode, 0, prop)
            self.assertEqual(self.game.read_bytes(), self.original)

    def test_structured_pointer_and_direct_references(self):
        (self.root / 'room3.asc').write_text('function f() {\n  cLawyer.SpeechColor = 31;\n}\n')
        result = self.call('find', '--type', 'character', '--name', 'cLawyer', '--match', 'SpeechColor', '--json')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        item = data['properties'][0]
        self.assertEqual(item['address'], {'file': 'Game.agf', 'resource_type': 'character', 'resource_name': 'cLawyer', 'property_path': 'SpeechColor'})
        self.assertEqual(item['value'], '65535')
        self.assertTrue(item['editable_by_tool'])
        self.assertIn('<NEW_VALUE>', item['update_arguments'])
        self.assertEqual(item['direct_script_references'][0]['file'], 'room3.asc')
        self.assertEqual(item['direct_script_references'][0]['line'], 2)
        self.assertIn('aliases', data['limitations'])

if __name__ == '__main__':
    unittest.main()
