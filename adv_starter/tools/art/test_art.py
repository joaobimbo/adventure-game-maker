"""Unit tests for the art tools, on synthetic figures (no project files needed).

    python tools/art/test_art.py
"""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import artlib  # noqa: E402


def tool(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), HERE / f'{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def figure(size=(200, 400), box=(60, 40, 140, 380), colour=(120, 80, 60), mouth=False):
    im = Image.new('RGBA', size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle(box, fill=colour + (255,))
    if mouth:
        d.rectangle((90, 70, 110, 80), fill=(20, 10, 10, 255))
    return im


class FitSet(unittest.TestCase):
    def test_frames_share_crop_and_size(self):
        stand = figure()
        talk = figure(box=(62, 44, 138, 380), mouth=True)   # its own bounds are smaller
        frames, _ = tool('fit-set').fit_set([stand, talk], 100)
        self.assertEqual(frames[0].size, frames[1].size)
        self.assertEqual(frames[0].height, 100)

    def test_refuses_different_canvases(self):
        with self.assertRaises(SystemExit):
            tool('fit-set').fit_set([figure(), figure(size=(210, 400))], 100)


class TalkFrame(unittest.TestCase):
    def test_only_the_head_changes_and_alpha_is_kept(self):
        stand = figure()
        talk = figure(colour=(200, 40, 40), mouth=True)
        noisy = talk.copy()
        noisy.putalpha(128)   # a noisy half-transparent background everywhere
        out = tool('talk-frame').talk_frame(stand, noisy)
        self.assertEqual(out.getchannel('A').tobytes(), stand.getchannel('A').tobytes())
        self.assertEqual(out.getpixel((100, 75))[:3], (20, 10, 10))      # mouth from the talk image
        self.assertEqual(out.getpixel((100, 300)), stand.getpixel((100, 300)))   # body untouched


class WalkSheet(unittest.TestCase):
    def test_frames_match_the_standing_height_and_foot_line(self):
        sheet = Image.new('RGBA', (800, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(sheet)
        for i, top in enumerate((20, 30, 20, 30)):
            d.rectangle((i * 200 + 60, top, i * 200 + 120 + i * 5, 280), fill=(90, 90, 90, 255))
        standing = figure(size=(80, 210), box=(20, 10, 60, 205))
        right, left, _ = tool('walk-sheet').walk_frames(sheet, standing)
        self.assertEqual(len(right), 4)
        tallest = max(artlib.bbox(f, 128)[3] - artlib.bbox(f, 128)[1] for f in right)
        self.assertEqual(tallest, 196)                     # the standing figure's height
        for f in right + left:
            self.assertEqual(f.height, standing.height)
            self.assertEqual(artlib.bbox(f, 128)[3], 206)  # feet on the standing foot line
        self.assertEqual(right[3].transpose(Image.FLIP_LEFT_RIGHT).tobytes(), left[3].tobytes())

    def test_alpha_cut_cleans_a_noisy_sheet(self):
        sheet = Image.new('RGBA', (400, 200), (200, 200, 200, 120))
        d = ImageDraw.Draw(sheet)
        for i in range(4):
            d.rectangle((i * 100 + 30, 20, i * 100 + 60, 190), fill=(50, 50, 50, 255))
        right, _, _ = tool('walk-sheet').walk_frames(sheet, figure(size=(60, 180), box=(15, 5, 45, 175)), alpha_cut=240)
        self.assertLess(artlib.bbox(right[0], 128)[2] - artlib.bbox(right[0], 128)[0], 40)


class ColourMatch(unittest.TestCase):
    def test_moves_the_colours_to_the_reference(self):
        ref = figure(colour=(120, 80, 60))
        ImageDraw.Draw(ref).rectangle((60, 40, 140, 100), fill=(140, 100, 80, 255))
        off = figure(colour=(90, 60, 50))
        ImageDraw.Draw(off).rectangle((60, 40, 140, 100), fill=(110, 80, 70, 255))
        out = tool('colour-match').match(off, ref)
        self.assertLessEqual(abs(out.getpixel((100, 300))[0] - 120), 2)
        self.assertEqual(out.getchannel('A').tobytes(), off.getchannel('A').tobytes())


class SteadyFrames(unittest.TestCase):
    def test_only_the_moving_part_comes_from_the_frame(self):
        ref = figure(colour=(120, 80, 60))
        ImageDraw.Draw(ref).rectangle((60, 40, 140, 100), fill=(160, 120, 100, 255))   # some texture (a head)
        frame = figure(colour=(126, 84, 63))                      # repainted a little lighter everywhere
        ImageDraw.Draw(frame).rectangle((60, 40, 140, 100), fill=(166, 124, 103, 255))
        ImageDraw.Draw(frame).rectangle((60, 200, 100, 240), fill=(240, 220, 200, 255))   # the hand moved
        out, share = tool('steady-frames').steady(ref, frame)
        self.assertEqual(out.getpixel((120, 320)), ref.getpixel((120, 320)))   # body: the reference's pixels
        self.assertGreater(out.getpixel((80, 220))[0] - ref.getpixel((80, 220))[0], 40)   # the moved hand is kept
        self.assertLess(share, 0.1)

    def test_no_key_colour_leaks_where_the_frame_is_transparent(self):
        ref = figure()
        frame = Image.new('RGBA', ref.size, (255, 0, 255, 0))      # magenta key, transparent
        frame.paste(figure(box=(60, 40, 120, 380)), (0, 0))
        out, _ = tool('steady-frames').steady(ref, frame)
        for x in range(ref.width):
            for y in range(0, ref.height, 7):
                p = out.getpixel((x, y))
                self.assertFalse(p[3] and p[:3] == (255, 0, 255))


    def test_align_removes_a_small_misregistration(self):
        ref = figure(colour=(120, 80, 60))
        ImageDraw.Draw(ref).rectangle((60, 40, 140, 100), fill=(160, 120, 100, 255))
        shifted = Image.new('RGBA', ref.size, (0, 0, 0, 0))
        shifted.paste(ref, (2, 1))
        _, loose = tool('steady-frames').steady(ref, shifted)
        _, aligned = tool('steady-frames').steady(ref, shifted, align=3)
        self.assertLess(aligned, loose / 5)


class RoomPreview(unittest.TestCase):
    def test_scale_follows_the_walkable_area(self):
        rp = tool('room-preview')
        spec = {'walkableAreas': [{'id': 1, 'minScale': 120, 'maxScale': 150,
                                   'rectangles': [{'x1': 0, 'y1': 400, 'x2': 900, 'y2': 470}]}]}
        self.assertEqual(rp.area_scale(spec, 10, 400), 120)
        self.assertEqual(rp.area_scale(spec, 10, 470), 150)
        self.assertEqual(rp.area_scale(spec, 10, 100), 100)

    def test_draws_the_room(self):
        rp = tool('room-preview')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            Image.new('RGB', (320, 200), (40, 40, 40)).save(d / 'bg.png')
            figure(size=(40, 80), box=(10, 5, 30, 78)).save(d / 'fig.png')
            spec = {'background': 'bg.png', 'walkableAreas': [{'id': 1, 'rectangles': [{'x1': 0, 'y1': 150, 'x2': 319, 'y2': 199}]}],
                    'hotspots': [{'id': 1, 'name': 'hDoor', 'rectangles': [{'x1': 10, 'y1': 10, 'x2': 60, 'y2': 100}], 'walkTo': {'x': 40, 'y': 160}}]}
            out = rp.preview(spec, d, [(d / 'fig.png', 160, 190, None)])
            self.assertEqual(out.size, (320, 200))


class CheckDelivery(unittest.TestCase):
    def test_missing_noisy_and_extra_files(self):
        cd = tool('check-delivery')
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'handoff.md').write_text('Files: `a-master.png`, `b-master.png`, `c-master.png`.', encoding='utf-8')
            figure().save(d / 'a-master.png')
            noisy = figure()
            noisy.putalpha(100)
            noisy.save(d / 'b-master.png')
            figure().save(d / 'z-master.png')
            rows, extra, problems = cd.check(d / 'handoff.md', d)
            self.assertIn('transparent background ok', rows[0])
            self.assertIn('NOISY', rows[1])
            self.assertTrue(rows[2].startswith('MISSING'))
            self.assertEqual(extra, ['z-master.png'])
            self.assertEqual(problems, 2)


if __name__ == '__main__':
    unittest.main()
