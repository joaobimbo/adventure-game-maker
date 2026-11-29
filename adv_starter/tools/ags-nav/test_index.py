import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('ags_index', Path(__file__).with_name('ags-index.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class IndexTests(unittest.TestCase):
    def test_binding_is_distinct_from_heuristic_call(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Game.agf').write_text('<Game><Characters><Folder><Characters><Character><ScriptName>cA</ScriptName><Interactions><ScriptModule>GlobalScript.asc</ScriptModule><Event Index="4">cA_AnyClick</Event></Interactions></Character></Characters></Folder></Characters></Game>')
            (root / 'GlobalScript.asc').write_text('function cA_AnyClick(Character *c, CursorMode m) { Helper(); }\nvoid Helper() { }\n')
            result = module.scan(root)
            self.assertEqual(len([n for n in result['nodes'] if n['kind'] == 'character']), 1)
            binding = [e for e in result['edges'] if e['kind'] == 'character-event']
            self.assertEqual(len(binding), 1)
            self.assertEqual(binding[0]['event_index'], '4')
            self.assertEqual(binding[0]['confidence'], 'explicit')
            self.assertEqual([e['confidence'] for e in result['edges'] if e['kind'] == 'possible-call'], ['heuristic'])

    def test_stale_index_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Game.agf').write_text('<Game/>')
            script = root / 'room1.asc'
            script.write_text('function room_Load() {}')
            cli = str(Path(__file__).with_name('ags-index.py'))
            subprocess.run([sys.executable, cli, 'build', '--project', str(root)], check=True, capture_output=True)
            script.write_text('function room_Load() { Changed(); }')
            status = subprocess.run([sys.executable, cli, 'status', '--project', str(root)], capture_output=True, text=True)
            self.assertNotEqual(status.returncode, 0)
            self.assertIn('room1.asc', status.stdout)


if __name__ == '__main__':
    unittest.main()
