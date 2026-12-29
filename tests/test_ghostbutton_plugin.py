import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/ghostbutton/scripts/review.py'
SPEC = importlib.util.spec_from_file_location('gb_review', SCRIPT)
review = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review)
EXAMPLES = ROOT / 'docs/plugin-examples'


class PluginTest(unittest.TestCase):
    def setUp(self):
        self.a = review.load(EXAMPLES/'before.json')
        self.b = review.load(EXAMPLES/'after.json')

    def changes(self):
        return [x['change'] for x in review.compare(self.a, self.b)['changes']]

    def test_regression(self):
        self.assertEqual(self.changes(), ['new_failure','not_observed'])

    def test_reverse(self):
        self.a, self.b = self.b, self.a
        self.assertEqual(self.changes(), ['now_passing','new_observation'])

    def test_duplicates(self):
        self.a['observations'].append(self.a['observations'][0])
        self.assertIn('ambiguous', self.changes())

    def test_inconclusive(self):
        self.b['observations'][1]['status'] = 'inconclusive'
        self.assertIn('needs_review', self.changes())

    def test_empty(self):
        self.a['observations'] = []
        self.assertTrue(review.summary(self.a)['empty'])

    def test_url(self):
        self.a['url'] += '/different'
        with self.assertRaises(ValueError):
            self.changes()

    def test_probe(self):
        self.a['probe'] = False
        with self.assertRaises(ValueError):
            self.changes()

    def test_unavailable(self):
        self.a['score'] = None
        with self.assertRaises(ValueError):
            review.validate(self.a)

    def test_no_raw_data(self):
        self.b['observations'][1].update(network=['PRIVATE'], label='PRIVATE', visual_evidence='PRIVATE')
        self.assertNotIn('PRIVATE', json.dumps(review.compare(self.a,self.b)))

    def test_layout(self):
        for obj in (self.a,self.b):
            obj['observations'][1]['kind']='layout'
        self.b['observations'][1]['selector']=None
        self.assertIn('new_failure',self.changes())

    def test_cli(self):
        output=subprocess.check_output([sys.executable,'-I',str(SCRIPT),str(EXAMPLES/'after.json')])
        self.assertEqual(json.loads(output)['observations'],{'pass':1,'fail':1,'inconclusive':1})

    def test_assets(self):
        manifest=json.loads((ROOT/'.cursor-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertTrue((ROOT/manifest['logo']).is_file())
        for cmd in ('scan','playground','report','diff'):
            name='ghost-'+cmd
            self.assertIn('name: '+name,(ROOT/'commands'/(name+'.md')).read_text(encoding='utf-8'))
