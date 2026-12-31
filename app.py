"""Launch the offline simulator on the loopback interface only."""
from __future__ import annotations
import argparse,csv,io,json,os,threading,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from engine import manual_budget
from service import Service

ROOT=Path(__file__).resolve().parent;WEB=ROOT/"web"
ALLOWED={"/":"index.html","/styles.css":"styles.css","/app.js":"app.js"}
TYPES={".html":"text/html; charset=utf-8",".css":"text/css; charset=utf-8",".js":"text/javascript; charset=utf-8"}
FIELDS=["episode","sector","strategy","explored","context","fraction","minutes","ore_gain","energy_gain","score","prediction","barriers_added","crews_started","crews_completed","ore","energy"]

def make_handler(service):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def send(self,code,data,ctype,headers=()):
            self.send_response(code);self.send_header("Content-Type",ctype);self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            for key,value in headers:self.send_header(key,value)
            self.end_headers();self.wfile.write(data)
        def js(self,code,obj):self.send(code,json.dumps(obj,allow_nan=False).encode(),"application/json; charset=utf-8")
        def host_ok(self):
            host=self.headers.get("Host");actual=f"127.0.0.1:{self.server.server_address[1]}"
            return host==actual or host==f"localhost:{self.server.server_address[1]}"
        def do_GET(self):
            if not self.host_ok():return self.js(403,{"error":"Local access only."})
            path=urlsplit(self.path).path
            if path=="/api/state":return self.js(200,service.snapshot())
            if path=="/api/export.csv":
                out=io.StringIO();wr=csv.DictWriter(out,fieldnames=FIELDS)
                wr.writeheader();wr.writerows(service.outcomes())
                return self.send(200,out.getvalue().encode(),"text/csv; charset=utf-8",(("Content-Disposition",'attachment; filename="forgelab_results.csv"'),))
            if path in ALLOWED:
                fp=WEB/ALLOWED[path];return self.send(200,fp.read_bytes(),TYPES[fp.suffix])
            return self.js(404,{"error":"Not found."})
        def do_POST(self):
            if not self.host_ok():return self.js(403,{"error":"Local access only."})
            origin=self.headers.get("Origin")
            if origin not in (None,f"http://127.0.0.1:{self.server.server_address[1]}",f"http://localhost:{self.server.server_address[1]}"):
                return self.js(403,{"error":"Origin not permitted."})
            try:
                length=int(self.headers.get("Content-Length","0"))
                if length<0 or length>65536:raise ValueError("Invalid request size.")
                if "application/json" not in self.headers.get("Content-Type",""):raise ValueError("JSON required.")
                data=json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data,dict):raise ValueError("Expected a JSON object.")
                endpoint=urlsplit(self.path).path
                if endpoint=="/api/step":result=service.advance(data.get("steps",1))
                elif endpoint=="/api/run":result=service.run(data.get("episodes",100),data.get("rate",2))
                elif endpoint=="/api/pause":result=service.pause()
                elif endpoint=="/api/reset":result=service.reset(data.get("seed"))
                elif endpoint=="/api/settings":result=service.configure(data)
                elif endpoint=="/api/budget":result=manual_budget(**data)
                else:return self.js(404,{"error":"Not found."})
                return self.js(200,result)
            except (ValueError,TypeError,KeyError,json.JSONDecodeError) as e:return self.js(400,{"error":str(e)})
    return Handler


def main():
    p=argparse.ArgumentParser();p.add_argument("--port",type=int,default=8765);p.add_argument("--db",type=Path,default=ROOT/"data"/"state.sqlite3")
    p.add_argument("--no-browser",action="store_true");a=p.parse_args();a.db.parent.mkdir(parents=True,exist_ok=True)
    service=Service(a.db)
    try:
        server=ThreadingHTTPServer(("127.0.0.1",a.port),make_handler(service))
    except OSError:
        server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(service))
    url=f"http://127.0.0.1:{server.server_address[1]}"
    print(f"ForgeLab V2 — local sandbox\n{url}\nPress Ctrl+C to close the simulator.")
    if not a.no_browser:threading.Timer(.2,lambda:webbrowser.open(url)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close();service.close()

if __name__=="__main__":main()
