"""Independent fixture oracle; scanner receives only the fixture URL."""
import json
import os
from pathlib import Path
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from ghostbutton.scanner import scan
from ghostbutton.server import make_server

ROOT = Path(__file__).resolve().parents[1]


class PlaygroundServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()


class PlaygroundHTTPTests(PlaygroundServer):
    def test_routes(self):
        for path, status, method in [
            ('/playground', 200, 'GET'),
            ('/playground.css', 200, 'GET'),
            ('/playground.js', 200, 'GET'),
            ('/playground/api/success', 200, 'GET'),
            ('/playground/api/failure', 503, 'GET'),
            ('/playground/form?code=test', 422, 'GET'),
            ('/playground/missing', 404, 'HEAD'),
        ]:
            with self.subTest(path=path):
                try:
                    with urlopen(Request(self.base + path, method=method)) as r:
                        self.assertEqual(r.status, status)
                except HTTPError as e:
                    self.assertEqual(e.code, status)
                    e.close()

    def test_session_exposes_playground(self):
        with urlopen(self.base + '/api/session') as r:
            self.assertEqual(json.load(r)['playground_url'], self.base + '/playground')


class PlaygroundBrowserTests(PlaygroundServer):
    def test_fixture_audit(self):
        result = scan(self.base + '/playground', probe=True)
        # Keep actual evidence even when a regression fails so CI can diagnose it.
        if os.getenv('GHOSTBUTTON_PLAYGROUND_REPORT_DIR'):
            out = Path(os.environ['GHOSTBUTTON_PLAYGROUND_REPORT_DIR'])
            out.mkdir(parents=True, exist_ok=True)
            (out / 'playground-report.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        expected = json.loads((ROOT / 'playground/expectations.json').read_text(encoding='utf-8'))
        rows = result['observations']
        for case in expected:
            for view in case['viewports']:
                with self.subTest(case=case, view=view):
                    found = [o for o in rows if o['kind'] == case['kind'] and o['viewport'] == view
                             and ('selector' not in case or o['selector'] == case['selector'])]
                    self.assertEqual(len(found), 1, found)
                    o = found[0]
                    self.assertEqual(o['classification'], case['classification'], o)
                    self.assertEqual(o['status'], case['status'])
                    self.assertTrue(o['expected'] and o['actual'] and o['recommendation'])
                    self.assertIn(o['visual_evidence'], result['visuals'])
                    if o['kind'] == 'interaction':
                        self.assertIn(o['before_evidence'], result['visuals'])
                    if o['classification'] == 'client_side':
                        self.assertEqual(o['network'], [])
                        self.assertFalse(any(i['selector'] == o['selector'] and i['kind']=='ghost' for i in result['issues']))
                    if o['selector'] == '#api-success':
                        self.assertTrue(any(n['status'] == 200 for n in o['network']))
                    if o['selector'] == '#api-failure':
                        self.assertTrue(any(n['status'] == 503 for n in o['network']))
                        self.assertEqual(o['runtime_errors'], [])
                    if o['selector'] == '#form-failure':
                        self.assertTrue(any(n['method']=='GET' and n['status']==422 for n in o['network']))
                    if o['selector'] == '#broken-link':
                        self.assertTrue(any(n['method']=='HEAD' and n['status']==404 for n in o['network']))
                    if o['selector'] == '#runtime':
                        self.assertTrue(any('Playground calculation failed' in e for e in o['runtime_errors']))
                    if o['selector'] == '#dead':
                        self.assertFalse(o['network'] or o['runtime_errors'] or o['console_errors'])
                    if o['selector'] == '#loading':
                        self.assertTrue(o['signals']['loading'])
        self.assertEqual({o['selector'] for o in rows if o['kind']=='interaction'},
                         {e['selector'] for e in expected if e['kind']=='interaction'})
