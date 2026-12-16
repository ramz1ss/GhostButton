import threading, unittest
from ghostbutton.scanner import scan, validate_url
from ghostbutton.server import make_server

class ScannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=make_server(0);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.url=f'http://127.0.0.1:{cls.server.server_port}/demo'
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def test_invalid_url(self):
        for url in ('file:///etc/passwd','ftp://example.com','http://user:pass@localhost'):
            with self.assertRaises(ValueError):validate_url(url)
    def test_real_browser(self):
        r=scan(self.url,probe=True);kinds={i['kind'] for i in r['issues']};self.assertTrue({'network','runtime','link','ghost','mobile','placeholder','accessibility'}<=kinds);self.assertTrue(any(i['selector']=='#upgrade' and i['title']=='No observable button response' for i in r['issues']));self.assertFalse(any(i['selector']=='#working' and i['title']=='No observable button response' for i in r['issues']));self.assertIsNotNone(r['score'])
    def test_passive(self):
        r=scan(self.url,probe=False,max_links=0);self.assertIsNotNone(r['score']);self.assertFalse(any(i['title']=='No observable button response' for i in r['issues']))
