import struct
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spritefile import (SpriteFile, Sprite, rle_encode, rle_decode, lzw_decode,  # noqa: E402
                        NONE, RLE, DEFLATE, KEY16, STORE_OPTIMIZE)


def sample_image():
    im = Image.new('RGBA', (40, 30), (0, 0, 0, 0))
    for x in range(8, 32):
        for y in range(5, 25):
            im.putpixel((x, y), (x * 6, y * 8, 120, 255))
    im.putpixel((20, 20), (255, 0, 255, 255))  # real magenta must stay visible
    return im


class Codecs(unittest.TestCase):
    def test_rle_roundtrip_units(self):
        for unit in (1, 2, 4):
            raw = (b'\x01\x02\x03\x04' * 3)[:unit * 3] * 50 + bytes(range(200))[:unit * 40] + b'\xff' * unit
            self.assertEqual(rle_decode(rle_encode(raw, unit), len(raw) // unit, unit), raw)

    def test_lzw_short_is_raw(self):
        self.assertEqual(lzw_decode(b'abc', 3), b'abc')

    def test_lzw_literals_and_match(self):
        # flags 0b00001000: three literals 'a','b','c', then a match of length 3 at distance 3
        r = 4080 + 3
        tok = (0 << 12) | ((r - (4080) - 1) & 0xFFF)
        data = bytes([0b1000]) + b'abc' + struct.pack('<H', tok)
        self.assertEqual(lzw_decode(data + b'\x00' * 10, 16)[:6], b'abcabc')


class Files(unittest.TestCase):
    def roundtrip(self, compress, flags):
        f = SpriteFile(store_flags=flags)
        f.sprites[0] = Sprite.from_image(sample_image(), 16)
        f.sprites[3] = Sprite.from_image(sample_image(), 32)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'acsprset.spr'
            (Path(d) / 'sprindex.dat').write_bytes(b'stale')
            f.write(p, compress)
            self.assertFalse((Path(d) / 'sprindex.dat').exists())
            g = SpriteFile.read(p)
        self.assertEqual(sorted(g.sprites), [0, 3])
        for k in (0, 3):
            self.assertEqual(g.sprites[k].pixels, f.sprites[k].pixels)
        return g

    def test_roundtrips(self):
        for compress in (NONE, RLE, DEFLATE):
            for flags in (0, STORE_OPTIMIZE):
                self.roundtrip(compress, flags)

    def test_16bit_keying(self):
        s = Sprite.from_image(sample_image(), 16)
        self.assertEqual(int.from_bytes(s.pixels[:2], 'little'), KEY16)          # transparent corner -> key
        i = 2 * (20 * 40 + 20)
        self.assertNotEqual(int.from_bytes(s.pixels[i:i + 2], 'little'), KEY16)  # real magenta nudged
        self.assertEqual(s.to_image().getpixel((0, 0))[3], 0)


if __name__ == '__main__':
    unittest.main()
