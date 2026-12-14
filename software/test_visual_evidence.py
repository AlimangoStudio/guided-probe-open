"""HTTP integration for the camera panel; no camera or physical device is opened."""
from pathlib import Path
from html.parser import HTMLParser
import tempfile,threading,unittest,urllib.request,urllib.error,json
from visual_app import demo_session,make_server


class IDs(HTMLParser):
    def __init__(self):super().__init__();self.ids=[]
    def handle_starttag(self,tag,attrs):
        data=dict(attrs)
        if 'id' in data:self.ids.append(data['id'])


class VisualEvidenceHTTPTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.session=demo_session(Path(self.folder.name))
        self.server=make_server(self.session,0);self.worker=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.worker.start();self.base=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.server.shutdown();self.server.stop_worker();self.server.server_close();self.worker.join();self.folder.cleanup()
    def test_panel_script_is_served_once_without_replacing_workflow_ids(self):
        with urllib.request.urlopen(self.base) as r:html=r.read().decode()
        self.assertEqual(html.count('src="/evidence.js"'),1);self.assertEqual(html.count('src="/app.js"'),1)
        parser=IDs();parser.feed(html);self.assertEqual(len(parser.ids),len(set(parser.ids)))
        self.assertTrue({'photo','start','stop','expert-test','import-photo'}.issubset(parser.ids))
        with urllib.request.urlopen(self.base+'/evidence.js') as r:
            self.assertEqual(r.read(),(Path(__file__).parent/'visual/evidence.js').read_bytes())
            self.assertIn('javascript',r.headers['Content-Type'])
    def test_camera_gets_do_not_start_measurement_or_change_control_revision(self):
        before=self.session.state()
        for path in ('/','/evidence.js','/state'):
            with urllib.request.urlopen(self.base+path) as r:r.read()
        after=self.session.state();self.assertEqual(after['status'],'READY')
        self.assertEqual(after['controls']['revision'],before['controls']['revision']);self.assertEqual(after['history'],[])
    def test_policy_allows_local_media_and_denies_microphone(self):
        with urllib.request.urlopen(self.base) as r:
            self.assertIn("media-src 'self' blob:",r.headers['Content-Security-Policy'])
            self.assertIn('microphone=()',r.headers['Permissions-Policy'])
            self.assertEqual(r.headers['Cache-Control'],'no-store')
    def test_asset_path_does_not_open_arbitrary_files(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:urllib.request.urlopen(self.base+'/evidence.js/../../engineering_baseline.json')
        self.assertEqual(caught.exception.code,404);caught.exception.close()


if __name__=='__main__':unittest.main()
