import importlib.util
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

spec = importlib.util.spec_from_file_location('wiring', Path(__file__).with_name('character-wiring.py'))
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)

class WiringTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(); self.root = Path(self.temp.name)
        (self.root / 'GlobalScript.asc').write_text('function cA_AnyClick(Character *c, CursorMode mode) {}')
        (self.root / 'acsprset.spr').write_bytes(b'sprites')
        self.xml = b'<Game><GUIDAsString>abc</GUIDAsString><Character><ScriptName>cA</ScriptName><NormalView>1</NormalView><Interactions><ScriptModule>GlobalScript.asc</ScriptModule><Event Index="4"/></Interactions></Character><Sprites><Sprite Slot="7"/></Sprites><ViewFolder Name="Default"><Views><View><ID>1</ID><Name>vOld</Name></View></Views></ViewFolder><Dialog><Script><![CDATA[dialog text]]></Script></Dialog></Game>'
        (self.root / 'Game.agf').write_bytes(self.xml)
    def tearDown(self): self.temp.cleanup()
    def test_event_and_view(self):
        result, _, deps, changes = module.apply_spec(self.root, self.xml, {'character':'cA','event':{'type':'AnyClick','handler':'cA_AnyClick'},'animation':{'viewName':'vNew','loops':[[7],[7],[7],[7]],'assignNormalView':True}})
        self.assertIn(b'<Event Index="4">cA_AnyClick</Event>', result)
        self.assertIn(b'<NormalView>2</NormalView>', result)
        self.assertIn(b'<![CDATA[dialog text]]>', result)
        self.assertEqual(len(changes), 2)
        self.assertIn('GlobalScript.asc', deps); self.assertIn('acsprset.spr', deps)
    def test_missing_sprite_and_handler_rejected(self):
        with self.assertRaises(ValueError): module.apply_spec(self.root, self.xml, {'character':'cA','event':{'type':'AnyClick','handler':'Missing'}})
        with self.assertRaises(ValueError): module.apply_spec(self.root, self.xml, {'character':'cA','animation':{'viewName':'vNew','loops':[[999]]}})

if __name__ == '__main__': unittest.main()
