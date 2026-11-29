import unittest
import xml.etree.ElementTree as ET
from dialogue import render, validate


class DialogueTests(unittest.TestCase):
    def test_render_escapes_text_and_retries(self):
        spec = {"name": "dTest", "function": "RunTest", "options": [
            {"text": "Fish & chips?", "next": "retry", "lines": [{"speaker": "cTest", "text": 'A "quote".'}]},
            {"text": "Go", "next": "end", "lines": []}]}
        self.assertEqual(validate(spec), [])
        xml, script = render(spec)
        self.assertEqual(ET.fromstring(xml).find('./DialogOptions/DialogOption/Text').text, 'Fish & chips?')
        self.assertIn('cTest.Say("A \\"quote\\".");', script)
        self.assertEqual(script.count('active = false;'), 2)

    def test_rejects_bad_input(self):
        spec = {"name": "bad name", "function": "Run", "options": [
            {"text": "x\n", "next": "retry", "lines": [{"speaker": "x;", "text": "ok"}]}]}
        errors = validate(spec)
        self.assertGreaterEqual(len(errors), 4)


if __name__ == '__main__':
    unittest.main()
