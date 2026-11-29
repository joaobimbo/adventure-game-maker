import copy
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('storyboard', Path(__file__).with_name('storyboard.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class Improvements(unittest.TestCase):
    def setUp(self):
        self.data = {'version': 1, 'title': 'Test', 'nodes': [{'id': 'room', 'type': 'room', 'title': 'Room', 'status': 'approved', 'source': 'line 1', 'prompt': 'A room', 'art': {'kind': 'background', 'width': 640, 'height': 400}, 'source_anchors': ['a passage'], 'actions': [{'origin': 'original', 'anchor': 'a passage'}]}], 'writing_language': 'English', 'target_languages': ['English']}

    def test_validate_and_plan_art(self):
        module.validate(self.data)
        plan = module.plan(self.data, art_mode='handoff')
        brief = next(t['artist_brief'] for t in plan['tasks'] if 'artist_brief' in t)
        self.assertEqual(brief['art'], self.data['nodes'][0]['art'])

    def test_production_placeholders(self):
        node = self.data['nodes'][0]
        node['production_status'] = 'in_progress'
        node['production_notes'] = 'Artwork in progress'
        node['assets'] = [{'label': 'Background', 'kind': 'background', 'path': '', 'status': 'planned'}]
        module.validate(self.data)
        node['assets'][0]['status'] = 'available'
        with self.assertRaises(ValueError):
            module.validate(self.data)
        node['assets'][0]['path'] = 'assets/background.png'
        module.validate(self.data)
        node['production_status'] = 'unknown'
        with self.assertRaises(ValueError):
            module.validate(self.data)

    def test_invalid_metadata(self):
        for key, value in [('source_anchors', 'bad'), ('art', {'kind': 'background', 'width': True, 'height': 400}), ('actions', [{'origin': 'invented'}])]:
            data = copy.deepcopy(self.data)
            data['nodes'][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                module.validate(data)

class EdgeCases(unittest.TestCase):
    def test_blank_native_sizes(self):
        spec = importlib.util.spec_from_file_location('art_handoff', Path(__file__).with_name('art-handoff.py'))
        handoff = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(handoff)
        self.assertIsNone(handoff.sizing('   ', 640, 400))

    def test_mojibake_capitals_and_multiplication(self):
        spec = importlib.util.spec_from_file_location('check_text', Path(__file__).parent.parent / 'check-text.py')
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        for original in ('\u00c9', '\u00c7', '\u00c0', '\u00d3', '\u00dc', '\u00df', '\u00d7'):
            garbled = original.encode('utf-8').decode('cp1252')
            with self.subTest(original=original):
                self.assertIsNotNone(check.MOJIBAKE.search(garbled))
        self.assertIsNone(check.MOJIBAKE.search('\u00c9 \u00c7 \u00c0 \u00d3 \u00dc \u00df \u00d7'))

if __name__ == '__main__':
    unittest.main()
