import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('storyboard', Path(__file__).with_name('storyboard.py'))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def node(ident, kind='room', status='approved', **extra):
    return {'id': ident, 'type': kind, 'title': ident, 'status': status, 'source': 'Part I, lines 1-2', **extra}

def sample():
    return {'version': 1, 'title': 'Example', 'writing_language': 'English', 'target_languages': ['English'], 'nodes': [node('room-a', children=[node('lamp', 'object', prompt='A lamp')]), node('room-b')]}

class StoryboardTests(unittest.TestCase):
    def test_empty_valid_but_cannot_plan(self):
        data = {'version': 1, 'title': 'New adventure', 'writing_language': '', 'target_languages': [], 'nodes': []}
        self.assertEqual(module.validate(data), {})
        with self.assertRaises(ValueError): module.plan(data, art_mode='handoff')

    def test_project_asset_preference_validation(self):
        data = sample(); data['asset_mode'] = 'handoff'
        module.validate(data)
        data['asset_mode'] = 'unexpected'
        with self.assertRaisesRegex(ValueError, 'asset_mode'): module.validate(data)

    def test_approval_and_partial_scope(self):
        data = sample(); data['nodes'][1]['status'] = 'proposed'
        with self.assertRaisesRegex(ValueError, 'room-b'): module.plan(data, art_mode='handoff')
        result = module.plan(data, 'room-a', 'handoff')
        self.assertEqual(result['scope'], 'room-a')
        self.assertEqual([r['room_id'] for r in result['masterplan']['rooms']], ['room-a'])
        self.assertNotIn('integrate-room-b', [x['id'] for x in result['tasks']])
        data['nodes'][0]['depends_on'] = ['room-b']
        with self.assertRaisesRegex(ValueError, 'room-b'): module.plan(data, 'room-a', 'handoff')

    def test_dependencies_and_serial_shared_project(self):
        result = module.plan(sample(), art_mode='generate')
        tasks = {t['id']: t for t in result['tasks']}
        self.assertIn('art-lamp', tasks['integrate-room-a']['depends_on'])
        self.assertIn('integrate-room-a', tasks['integrate-room-b']['depends_on'])
        self.assertEqual(tasks['test-room-a']['depends_on'], ['build'])
        self.assertTrue(tasks['integrate-room-a']['subtasks'])
        self.assertEqual(len(result['masterplan']['rooms']), 2)

    def test_external_art_handoff_requires_choice_and_contains_prompt(self):
        with self.assertRaisesRegex(ValueError, 'asset mode'): module.plan(sample())
        result = module.plan(sample(), art_mode='handoff')
        task = next(t for t in result['tasks'] if t['id'] == 'art-lamp')
        self.assertEqual(task['role'], 'director')
        self.assertEqual(task['artist_brief']['prompt'], 'A lamp')
        self.assertIn('Wait for returned assets', ' '.join(task['subtasks']))
        self.assertIn('art-lamp', next(t for t in result['tasks'] if t['id'] == 'integrate-room-a')['depends_on'])

    def test_duplicate_ids_unresolved_questions_cycles_and_sources(self):
        data = sample(); data['nodes'][1]['id'] = 'room-a'
        with self.assertRaises(ValueError): module.validate(data)
        data = sample(); data['nodes'][0]['questions'] = ['Open?']
        with self.assertRaisesRegex(ValueError, 'unresolved'): module.plan(data, art_mode='handoff')
        data = sample(); data['nodes'][0]['notes'] = 'Adapted from the source.'
        module.plan(data, art_mode='handoff')
        data['nodes'][0]['review_notes'] = 'Please change this.'
        with self.assertRaisesRegex(ValueError, 'review notes'): module.plan(data, art_mode='handoff')
        data = sample(); data['nodes'][0]['source'] = ''
        with self.assertRaisesRegex(ValueError, 'source'): module.plan(data, art_mode='handoff')
        data = sample(); data['nodes'][0]['depends_on'] = ['room-b']; data['nodes'][1]['depends_on'] = ['room-a']
        with self.assertRaisesRegex(ValueError, 'cycle'): module.validate(data)

    def test_html_escapes_script_termination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'template.html').write_text('__INLINE_CSS__<script>__STORYBOARD_JSON__</script>__INLINE_JS__', encoding='utf-8')
            (root / 'style.css').write_text('css', encoding='utf-8'); (root / 'app.js').write_text('js', encoding='utf-8')
            data = sample(); data['title'] = '</script><script>alert(1)</script> __INLINE_JS__'
            output = root / 'page.html'; module.render(data, output, root)
            text = output.read_text(encoding='utf-8')
            self.assertNotIn('</script><script>alert', text)
            self.assertIn('\\u003c/script>', text)
            self.assertIn('__INLINE_JS__', text)
            with self.assertRaises(FileExistsError): module.render(data, output, root)

    def test_puzzle_and_safe_asset_paths(self):
        data = sample()
        data['nodes'][0]['children'].append(node('puzzle-a', 'puzzle', puzzle={'goal':'Open the door', 'clues':'Inscription'}, assets=[{'label':'Background','path':'assets/room.png','kind':'background'}]))
        module.validate(data)
        data['nodes'][0]['children'][-1]['assets'][0]['path'] = '../outside.png'
        with self.assertRaisesRegex(ValueError, 'safe project-relative'): module.validate(data)

if __name__ == '__main__': unittest.main()
