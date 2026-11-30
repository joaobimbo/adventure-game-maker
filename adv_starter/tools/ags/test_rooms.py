import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from roomfile import Room  # noqa: E402
import rooms  # noqa: E402


class RoomFiles(unittest.TestCase):
    def test_template_roundtrip(self):
        data = (HERE / 'template-room.crm').read_bytes()
        self.assertEqual(Room.read_bytes(data).to_bytes(), data)

    def test_create_from_spec(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'Game.agf').write_text('<Game><Rooms><UnloadedRooms /></Rooms><UniqueID>123</UniqueID></Game>', encoding='utf-8')
            Image.new('RGB', (960, 600), (10, 20, 30)).save(d / 'bg.png')
            Image.new('RGB', (960, 600), (40, 50, 60)).save(d / 'bg2.png')
            spec = {'number': 7, 'description': 'Test', 'background': 'bg.png', 'backgroundFrames': ['bg2.png'],
                    'roomEvents': {'Load': 'room_Load'},
                    'walkableAreas': [{'id': 2, 'rectangles': [{'x1': 10, 'y1': 400, 'x2': 900, 'y2': 470}], 'minScale': 50, 'maxScale': 100}],
                    'hotspots': [{'id': 3, 'name': 'hDoor', 'description': 'the door', 'anyClick': True,
                                  'rectangles': [{'x1': 100, 'y1': 100, 'x2': 199, 'y2': 199}]}]}
            (d / 'spec.json').write_text(json.dumps(spec))
            room = Room.read(rooms.TEMPLATE)
            rooms.apply_spec(room, spec, d)
            room.write(d / 'room7.crm')
            rooms.write_stubs(d / 'room7.asc', room, 'Test')
            self.assertTrue(rooms.register(d, 7, 'Test'))
            self.assertFalse(rooms.register(d, 7, 'Test'))
            r = Room.read(d / 'room7.crm')
            self.assertEqual(len(r.backgrounds), 2)
            self.assertTrue(all(abs(a - b) <= 4 for a, b in zip(r.backgrounds[1].getpixel((5, 5)), (40, 50, 60))))  # 16-bit rounding
            self.assertEqual(r.masks['hotspot'].getpixel((150, 150)), 3)
            self.assertEqual(r.masks['walkable'].getpixel((500, 450)), 2)
            self.assertEqual(r.hotspots[3].events[5], 'hDoor_AnyClick')
            self.assertEqual((r.main['walk_arrays'][0][2], r.main['walk_arrays'][2][2]), (-50, 0))
            self.assertEqual((r.main['walk_arrays'][3][2], r.main['walk_arrays'][4][2]), (400, 470))
            self.assertIn('function hDoor_AnyClick(Hotspot *theHotspot, CursorMode mode)', (d / 'room7.asc').read_text())

    def test_preserves_unsupported_masks_on_update(self):
        room = Room.read(rooms.TEMPLATE)
        room.masks['region'].putpixel((10, 10), 2)
        room.masks['walkbehind'].putpixel((20, 20), 1)
        room.main['walkbehind_baselines'][1] = 300
        with tempfile.TemporaryDirectory() as d:
            Image.new('RGB', (960, 600)).save(Path(d) / 'bg.png')
            rooms.apply_spec(room, {'number': 1, 'background': 'bg.png'}, Path(d))
        self.assertEqual(room.masks['region'].getpixel((10, 10)), 2)
        self.assertEqual(room.masks['walkbehind'].getpixel((20, 20)), 1)
        self.assertEqual(room.main['walkbehind_baselines'][1], 300)

    def test_overlap_refused(self):
        room = Room.read(rooms.TEMPLATE)
        with tempfile.TemporaryDirectory() as d:
            Image.new('RGB', (960, 600)).save(Path(d) / 'bg.png')
            spec = {'number': 1, 'background': 'bg.png', 'hotspots': [
                {'id': 1, 'name': 'hA', 'description': 'a', 'rectangles': [{'x1': 0, 'y1': 0, 'x2': 50, 'y2': 50}]},
                {'id': 2, 'name': 'hB', 'description': 'b', 'rectangles': [{'x1': 40, 'y1': 40, 'x2': 90, 'y2': 90}]}]}
            with self.assertRaises(SystemExit):
                rooms.apply_spec(room, spec, Path(d))


if __name__ == '__main__':
    unittest.main()
