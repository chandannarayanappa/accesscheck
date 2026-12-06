import unittest,threading,urllib.request,urllib.error,urllib.parse
from http.server import ThreadingHTTPServer
from app import Handler,SAMPLE,TITLE,page
class TestHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler); cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start(); cls.url=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join()
    def test_home(self):
        with urllib.request.urlopen(self.url) as r:
            self.assertEqual(r.status,200); self.assertIn(TITLE.encode(),r.read()); self.assertIn('no-store',r.headers['Cache-Control'])
    def test_sample_run(self):
        data=urllib.parse.urlencode({'source':SAMPLE}).encode()
        with urllib.request.urlopen(self.url+'/run',data=data) as r:
            body=r.read(); self.assertEqual(r.status,200); self.assertIn(b'Full JSON report',body); self.assertIn(b'Results',body)
    def test_bad_route(self):
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(self.url+'/bad')
        self.assertEqual(e.exception.code,404); e.exception.close()
    def test_escape(self):
        self.assertNotIn(b'<script>alert(1)</script>',page('<script>alert(1)</script>',error='<script>alert(1)</script>'))
    def test_bad_content_type(self):
        req=urllib.request.Request(self.url+'/run',data=b'bad',headers={'Content-Type':'application/json'})
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req)
        self.assertEqual(e.exception.code,415); e.exception.close()
    def test_invalid_input(self):
        data=urllib.parse.urlencode({'source':'<div>'*130}).encode()
        with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(self.url+'/run',data=data)
        self.assertEqual(e.exception.code,400); self.assertIn(b'Input error',e.exception.read()); e.exception.close()
