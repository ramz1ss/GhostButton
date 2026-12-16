"""Browser fixture tests that do not require navigation to a local server."""
import shutil, unittest
from playwright.sync_api import sync_playwright
from ghostbutton.scanner import DOM_SCRIPT
from ghostbutton.server import STATIC

class OfflineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=sync_playwright().start();exe=shutil.which('chromium') or shutil.which('chromium-browser');cls.browser=cls.p.chromium.launch(**({'executable_path':exe} if exe else {}))
    @classmethod
    def tearDownClass(cls):cls.browser.close();cls.p.stop()
    def test_dom_detection(self):
        p=self.browser.new_page(viewport={'width':390,'height':844})
        try:
            p.set_content('<button id="a" data-ghost-safe="true">Test</button><a href="#">Settings</a><button id="b"></button><p>Coming soon</p><div style="width:700px">wide</div>')
            d=p.evaluate(DOM_SCRIPT);self.assertEqual(len(d['controls']),3);self.assertTrue(d['controls'][0]['safe']);self.assertEqual(d['controls'][1]['href'],'#');self.assertEqual(d['controls'][2]['label'],'');self.assertEqual(d['placeholders'][0]['label'],'Coming soon');self.assertGreater(d['scrollWidth'],d['width'])
        finally:p.close()
    def test_dashboard_render(self):
        for width in (1440,390):
            p=self.browser.new_page(viewport={'width':width,'height':900})
            try:
                html=(STATIC/'index.html').read_text(encoding='utf-8').replace('<link rel="stylesheet" href="/style.css">','<style>'+(STATIC/'style.css').read_text(encoding='utf-8')+'</style>').replace('<script src="/app.js"></script>','<script>'+(STATIC/'app.js').read_text(encoding='utf-8')+'</script>')
                p.set_content(html);p.evaluate('''() => render({url:'https://example.test',duration_seconds:2,score:81,counts:{error:1,warning:1,review:1},issues:[{severity:'error',title:'Network failure',evidence:'HTTP 503',url:'https://example.test'}],checks:[{name:'Page load',status:'passed',detail:'HTTP 200'}],limitations:['Fixture']})''')
                self.assertEqual(p.locator('#score').inner_text(),'81');self.assertEqual(p.locator('.finding').count(),1);p.select_option('#filter','warning');self.assertEqual(p.locator('.finding').count(),0);self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth'),width)
            finally:p.close()
