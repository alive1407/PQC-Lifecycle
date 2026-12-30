"""Loopback-only, read-only viewer. The first page load starts a single disposable run."""
import csv,json,os,subprocess,threading,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from study import ROOT
from panel_study import JAVA
from pathlib import Path

events=[]
started=threading.Event()
status='running'
def stream():
    global status
    started.wait()
    command=JAVA.copy()
    command.insert(1,'-Xcheck:jni')
    pos=command.index('-cp')+1
    command[pos]=str(ROOT/'build/lab')+':'+command[pos]
    command+=['lab.pqc.RotationLab',str(ROOT/'evidence/sessions/calibration.csv'),'20','750']
    try:
        with subprocess.Popen(command,stdout=subprocess.PIPE,text=True,cwd=ROOT) as proc:
            for r in csv.DictReader(proc.stdout):
                events.append({k:int(v) if v.isdigit() else v for k,v in r.items()})
            if proc.wait()!=0 or len(events)!=40: raise RuntimeError('Incomplete demo')
        status='done'
    finally:
        if status!='done': status='failed'

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        port=self.server.server_port
        if self.headers.get('Host')!=f'127.0.0.1:{port}' or self.headers.get('Sec-Fetch-Site')=='cross-site':
            self.send_error(403);return
        if self.path=='/live':
            started.set()
            payload=(ROOT/'panel/Panel.html').read_bytes()
            mime='text/html; charset=utf-8'
        elif self.path=='/events':
            payload=json.dumps(dict(status=status,events=events.copy())).encode()
            mime='application/json'
        elif self.path=='/favicon.ico':
            self.send_response(204);self.end_headers();return
        else: self.send_error(404);return
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers(); self.wfile.write(payload)
if __name__=='__main__':
    os.umask(0o077)
    with ThreadingHTTPServer(('127.0.0.1',int(sys.argv[1])),Handler) as s:
        threading.Thread(target=stream,daemon=True).start()
        print(f'Open http://127.0.0.1:{s.server_port}/live  |  Ctrl+C to finish',flush=True)
        try:s.serve_forever()
        except KeyboardInterrupt:pass
