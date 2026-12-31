import json, tempfile, threading, unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from app import make_handler
from service import Service

class TestHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.svc=Service(Path(cls.tmp.name)/"api.db")
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(cls.svc))
        cls.url=f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.svc.close();cls.tmp.cleanup()
    def test_static_assets(self):
        for p,mime in (("/","text/html"),("/styles.css","text/css"),("/app.js","text/javascript")):
            with urlopen(self.url+p) as r:
                self.assertEqual(r.status,200);self.assertIn(mime,r.headers["Content-Type"]);self.assertGreater(len(r.read()),100)
    def test_api(self):
        def post(path,obj):
            req=Request(self.url+path,data=json.dumps(obj).encode(),headers={"Content-Type":"application/json"})
            return json.load(urlopen(req))
        self.assertEqual(post("/api/reset",{"seed":123})["data"]["episode"],0)
        self.assertEqual(post("/api/step",{"steps":3})["data"]["episode"],3)
        self.assertEqual(json.load(urlopen(self.url+"/api/state"))["data"]["episode"],3)
        self.assertIn("episode,sector,strategy",urlopen(self.url+"/api/export.csv").read().decode())
        self.assertEqual(post("/api/settings",{"crew_target":4})["data"]["settings"]["crew_target"],4)
    def test_path_reject(self):
        with self.assertRaises(HTTPError) as e:urlopen(self.url+"/../engine.py")
        self.assertEqual(e.exception.code,404)
    def test_cross_origin_reject(self):
        req=Request(self.url+"/api/reset",data=b"{}",headers={"Content-Type":"application/json","Origin":"https://example.com"})
        with self.assertRaises(HTTPError) as e:urlopen(req)
        self.assertEqual(e.exception.code,403)
    def test_invalid_actions(self):
        req=Request(self.url+"/api/run",data=b'{"episodes":0}',headers={"Content-Type":"application/json"})
        with self.assertRaises(HTTPError) as e:urlopen(req)
        self.assertEqual(e.exception.code,400)
if __name__=="__main__":unittest.main(verbosity=2)
