import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('brief', Path(__file__).with_name('asset-brief.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class BriefTests(unittest.TestCase):
    def test_room_and_object_contract(self):
        data = {'kind': 'room', 'name': 'Study', 'description': 'A room', 'style': 'approved', 'width': 640, 'height': 400}
        self.assertIn('walkable space', module.brief(data))
        data['kind'] = 'object'
        self.assertIn('transparent background', module.brief(data))

    def test_invalid_dimensions_and_kind(self):
        with self.assertRaises(ValueError):
            module.brief({'kind': 'room', 'name': 'x', 'description': 'x', 'style': 'x', 'width': 0, 'height': 10})
        with self.assertRaises(ValueError):
            module.brief({'kind': 'invalid'})


if __name__ == '__main__':
    unittest.main()
