"""Local dashboard server; not intended for internet exposure."""
import json, secrets, threading, tempfile, base64
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from .scanner import scan

STATIC=Path(__file__).parent/'static'

def make_server(port=8765):
    token=secrets.token_urlsafe(24); lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def _send(self,code,body,typ='application/json; charset=utf-8'):
            if isinstance(body,dict):body=json.dumps(body).encode()
            if isinstance(body,str):body=body.encode()
            self.send_response(code);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','no-referrer');self.end_headers()
            if self.command!='HEAD':self.wfile.write(body)
        def _host_ok(self):return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
        def do_HEAD(self):self.do_GET()
        def do_GET(self):
            if not self._host_ok():return self._send(403,{'error':'Invalid host'})
            path=urlsplit(self.path).path
            if path=='/favicon.ico':return self._send(204,b'','image/x-icon')
            if path=='/api/session':return self._send(200,{'token':token,'demo_url':f'http://127.0.0.1:{self.server.server_port}/demo','playground_url':f'http://127.0.0.1:{self.server.server_port}/playground'})
            if path=='/demo/api/revenue':return self._send(503,{'error':'Demo service unavailable'})
            if path=='/playground/api/success':return self._send(200,{'account':'fixture'})
            if path=='/playground/api/failure':return self._send(503,{'error':'Intentional fixture outage'})
            if path=='/playground/form':return self._send(422,'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Form rejected</title><body><h1>Form rejected</h1><p>HTTP 422: intentional fixture rejection.</p><a href="/playground">Return to Playground</a></body></html>','text/html; charset=utf-8')
            files={'/playground':'playground.html','/playground.css':'playground.css','/playground.js':'playground.js','/':'index.html','/style.css':'style.css','/app.js':'app.js','/demo':'demo.html','/demo.js':'demo.js'}
            if path in files:
                f=STATIC/files[path];typ={'html':'text/html','css':'text/css','js':'application/javascript'}[f.suffix[1:]]
                return self._send(200,f.read_bytes(),typ+'; charset=utf-8')
            return self._send(404,{'error':'Not found'})
        def do_POST(self):
            if not self._host_ok() or self.headers.get('X-Ghost-Token')!=token or self.headers.get('Origin') not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):
                return self._send(403,{'error':'Local dashboard session required'})
            if self.path!='/api/scan':return self._send(404,{'error':'Not found'})
            if not lock.acquire(blocking=False):return self._send(409,{'error':'A scan is already running'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=4096:raise ValueError('Invalid request size')
                data=json.loads(self.rfile.read(n));url=data.get('url','');probe=data.get('probe') is True
                if not isinstance(url,str) or data.get('authorized') is not True:raise ValueError('Confirm that you are authorized to scan this site.')
                with tempfile.TemporaryDirectory() as tmp:
                    path=Path(tmp)/'capture.png';result=scan(url,probe=probe,screenshot=path)
                    if path.exists():result['screenshot']='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
                self._send(200,result)
            except (ValueError,TypeError,AttributeError) as e:self._send(400,{'error':str(e)})
            except Exception as e:self._send(500,{'error':f'Scan failed: {str(e)[:500]}'})
            finally:lock.release()
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)

def serve(port=8765):
    server=make_server(port)
    print(f'GhostButton dashboard: http://127.0.0.1:{server.server_port}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
