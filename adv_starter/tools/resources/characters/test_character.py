import importlib.util
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

stage = load('stage_character', 'stage-character.py')
integrate = load('integrate_character', 'integrate-character.py')

class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.project = self.root / 'game'; self.project.mkdir()
        tags = ['ID','ScriptName','RealName','NormalView','StartingRoom','StartX','StartY','Baseline','Clickable','Solid','Transparency','SpeechView','ThinkingView','BlinkingView','IdleView','DiagonalLoops']
        char = ''.join(f'<{tag}>0</{tag}>' for tag in tags)
        xml = f'<AGSEditorDocument><Game><Settings><GUIDAsString>test</GUIDAsString></Settings><Rooms><UnloadedRoom><Number>1</Number></UnloadedRoom></Rooms><Characters><CharacterFolder><Characters><Character>{char}<Interactions><Event Index="4">Old</Event></Interactions><Properties/></Character></Characters></CharacterFolder></Characters><Views><ViewFolder><Views><View><ID>1</ID><Name>vOld</Name></View></Views></ViewFolder></Views><Dialogs><Dialog><Script><![CDATA[@S\nreturn]]></Script></Dialog></Dialogs></Game></AGSEditorDocument>'
        (self.project / 'Game.agf').write_text(xml)
        (self.project / 'acsprset.spr').write_bytes(b'sprites')
        self.spec = self.root / 'character.json'
        self.spec.write_text(json.dumps({'scriptName':'cNew','viewName':'vNew','displayName':'New','description':'A person','style':'approved','spriteId':0,'allowPlaceholder':True,'room':1,'x':10,'y':10,'artWidth':32,'artHeight':64}))

    def tearDown(self):
        self.temp.cleanup()

    def test_stage_and_guarded_merge(self):
        out = self.root / 'stage'
        stage.stage(self.project, self.spec, out)
        integrate.integrate(self.project, out)
        data = (self.project / 'Game.agf').read_bytes()
        self.assertIn(b'<![CDATA[@S\nreturn]]>', data)
        root = ET.fromstring(data)
        self.assertEqual(root.findtext('.//Character[ScriptName="cNew"]/NormalView'), '2')
        self.assertIsNone(root.find('.//Character[ScriptName="cNew"]/Interactions/Event').text)
        with self.assertRaises(ValueError):
            integrate.integrate(self.project, out)

    def test_stale_and_placeholder_rejected(self):
        out = self.root / 'stage'
        stage.stage(self.project, self.spec, out)
        (self.project / 'acsprset.spr').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            integrate.integrate(self.project, out)
        data = json.loads(self.spec.read_text()); data['allowPlaceholder'] = False; self.spec.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            stage.stage(self.project, self.spec, self.root / 'stage2')

if __name__ == '__main__':
    unittest.main()
