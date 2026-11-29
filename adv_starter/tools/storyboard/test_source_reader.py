import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = str(Path(__file__).with_name('source-reader.py'))


class SourceReaderTest(unittest.TestCase):
    def test_line_references_and_bounds(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'book.txt'
            source.write_text('Part I\nA river.\nA ship.\n', encoding='utf-8')
            run = lambda *args: subprocess.run([sys.executable, TOOL, '--source', str(source), *args], capture_output=True, text=True)
            self.assertIn('1: Part I', run('inspect').stdout)
            self.assertIn('2: A river.', run('search', 'RIVER').stdout)
            self.assertIn('3: A ship.', run('show', '--start', '2', '--end', '3').stdout)
            self.assertNotEqual(run('show', '--start', '0', '--end', '3').returncode, 0)
            self.assertEqual(source.read_text(encoding='utf-8'), 'Part I\nA river.\nA ship.\n')


if __name__ == '__main__':
    unittest.main()
