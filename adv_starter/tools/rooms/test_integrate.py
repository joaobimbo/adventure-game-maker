"""Tests for guarded integration; uses tiny synthetic AGS XML, no editor required."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

TOOL = Path(__file__).with_name('Integrate-Room.ps1').resolve()
GAME = '''<?xml version="1.0"?><AGSEditorDocument><Game><Settings><GUIDAsString>{game-a}</GUIDAsString></Settings><Rooms><UnloadedRoomFolder><UnloadedRooms><UnloadedRoom><Description>Original</Description><Number>1</Number></UnloadedRoom></UnloadedRooms></UnloadedRoomFolder></Rooms><Dialogs><Dialog><Name>dPreserve</Name></Dialog></Dialogs></Game></AGSEditorDocument>'''
STAGED = GAME.replace('</UnloadedRooms>', '<UnloadedRoom><Description>New</Description><Number>2</Number></UnloadedRoom></UnloadedRooms>')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.project, self.stage = root / 'game', root / 'stage'
        self.project.mkdir()
        self.stage.mkdir()
        (self.project / 'Game.agf').write_text(GAME, encoding='utf-8')
        (self.stage / 'Game.agf').write_text(STAGED, encoding='utf-8')
        (self.stage / 'room2.crm').write_bytes(b'room')
        (self.stage / 'room2.asc').write_text('// room', encoding='utf-8')
        self.manifest = dict(version=1, roomNumber=2, gameUniqueId='{game-a}',
                             sourceGameSha256=digest(self.project / 'Game.agf'),
                             stagedGameSha256=digest(self.stage / 'Game.agf'),
                             roomCrmSha256=digest(self.stage / 'room2.crm'),
                             roomAscSha256=digest(self.stage / 'room2.asc'))
        self.save_manifest()

    def tearDown(self):
        self.tmp.cleanup()

    def save_manifest(self):
        (self.stage / 'stage-manifest.json').write_text(json.dumps(self.manifest), encoding='utf-8')

    def run_tool(self, *args):
        return subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(TOOL),
                               '-Project', str(self.project), '-Stage', str(self.stage), *args],
                              capture_output=True, text=True)

    def test_merge_stale_and_collision(self):
        game = self.project / 'Game.agf'
        game.write_text(GAME.replace('dPreserve', 'dEdited'), encoding='utf-8')
        self.assertNotEqual(self.run_tool().returncode, 0)
        self.assertFalse((self.project / 'room2.crm').exists())
        self.assertEqual(self.run_tool('-ExpectedProjectSha256', digest(game)).returncode, 0)
        text = game.read_text(encoding='utf-8-sig')
        self.assertIn('dEdited', text)
        self.assertIn('<Number>2</Number>', text)
        self.assertTrue(list((self.project / '.room-integration-backups').rglob('Game.agf')))
        before = game.read_bytes()
        self.assertNotEqual(self.run_tool().returncode, 0)
        self.assertEqual(game.read_bytes(), before)

    def test_tamper_and_wrong_game_rejected(self):
        (self.stage / 'room2.asc').write_text('changed', encoding='utf-8')
        self.assertNotEqual(self.run_tool().returncode, 0)
        (self.stage / 'room2.asc').write_text('// room', encoding='utf-8')
        self.manifest['gameUniqueId'] = '{different}'
        self.save_manifest()
        self.assertNotEqual(self.run_tool().returncode, 0)
        self.assertFalse((self.project / 'room2.crm').exists())


if __name__ == '__main__':
    unittest.main()
