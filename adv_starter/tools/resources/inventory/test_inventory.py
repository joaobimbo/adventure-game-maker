import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.dom import minidom

SCRIPT = Path(__file__).with_name('inventory.py')
SPEC = {'scriptName': 'iFixture', 'displayName': 'Fixture', 'description': 'A small item.', 'style': 'Test', 'artWidth': 64, 'artHeight': 64, 'spriteId': 0, 'allowPlaceholder': True, 'startsWith': False}
GAME = b'''<?xml version="1.0" encoding="utf-8"?><AGSEditorDocument><Game><Settings><GUIDAsString>{FE738DD6-A42D-42DC-81AD-57235CBEBB3C}</GUIDAsString></Settings><InventoryItems><InventoryItemFolder Name="Main"><SubFolders/><InventoryItems><InventoryItem><ID>1</ID><Name>iExisting</Name></InventoryItem></InventoryItems></InventoryItemFolder></InventoryItems></Game></AGSEditorDocument>'''


class InventoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.project = self.base / 'project'; self.project.mkdir()
        self.game = self.project / 'Game.agf'; self.game.write_bytes(GAME)
        self.spec = self.base / 'spec.json'; self.spec.write_text(json.dumps(SPEC))
        self.out = self.base / 'stage'
    def tearDown(self): self.tmp.cleanup()
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], text=True, capture_output=True)
    def stage(self):
        return self.run_cli('stage', '--project', self.project, '--spec', self.spec, '--out', self.out)
    def integrate(self):
        return self.run_cli('integrate', '--project', self.project, '--stage', self.out)
    def test_stage_integrate_backup_and_duplicate(self):
        self.assertEqual(self.stage().returncode, 0)
        self.assertEqual(self.game.read_bytes(), GAME)
        m = json.loads((self.out/'item-manifest.json').read_text())
        self.assertEqual((m['inventoryId'], m['scriptName'], m['spriteId']), (2, 'iFixture', 0))
        self.assertEqual(self.integrate().returncode, 0)
        dom = minidom.parse(str(self.game))
        self.assertEqual(len(dom.getElementsByTagName('InventoryItem')), 2)
        self.assertEqual(len(list((self.project/'.inventory-backups').glob('*.agf'))), 1)
        self.assertNotEqual(self.integrate().returncode, 0)
    def test_stale_and_tamper_rejected(self):
        self.assertEqual(self.stage().returncode, 0)
        self.game.write_bytes(GAME+b'\n')
        self.assertNotEqual(self.integrate().returncode, 0)
        self.game.write_bytes(GAME)
        with (self.out/'Game.agf').open('ab') as f: f.write(b'\n')
        self.assertNotEqual(self.integrate().returncode, 0)
        self.assertEqual(self.game.read_bytes(), GAME)
    def test_placeholder_and_collision_rejected(self):
        s = dict(SPEC, allowPlaceholder=False); self.spec.write_text(json.dumps(s))
        self.assertNotEqual(self.stage().returncode, 0)
        s = dict(SPEC, scriptName='iExisting'); self.spec.write_text(json.dumps(s))
        self.assertNotEqual(self.stage().returncode, 0)


if __name__ == '__main__': unittest.main()
