import json, secrets, webbrowser, sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from engine import Lab, ROOT

KEY=secrets.token_hex(24)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,body,mime):
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.headers.get('Host')!=host or self.path!='/':return self.send_error(404)
        self.respond((ROOT/'index.html').read_text().replace('LAB_KEY',KEY).encode(),'text/html')
    def do_POST(self):
        if (self.headers.get('Host')!=host or self.headers.get('X-Lab')!=KEY or
            self.headers.get('Origin')!='http://'+host):return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<2048:raise ValueError()
            q=json.loads(self.rfile.read(n))
            with lab.lock:
                out=self.handle_request(q)
            self.respond(json.dumps(out).encode(),'application/json')
        except (TypeError,KeyError,ValueError,OverflowError):self.send_error(400)
    def handle_request(self,q):
        if self.path=='/state':return lab.state(q.get('v'))
        if q['head']!=lab.head():raise ValueError()
        if self.path=='/switch':return lab.change(q['v'])
        task=q.get('task',-1)
        if type(task)!=int or task not in range(-1,4):raise ValueError()
        if self.path=='/step':return lab.step(task)
        path=q['path']
        if task<0 or not isinstance(path,list) or not 1<=len(path)<=6:raise ValueError()
        if self.path=='/save':return lab.step(task,path)
        if self.path!='/visit':raise ValueError()
        _,b=lab.load(lab.head())
        offers=['首页']
        ticket='T-%04d'%lab.db.execute('SELECT coalesce(max(id),0)+1 FROM versions').fetchone()[0]
        trace=[]
        for i,a in enumerate(path):
            if a not in offers:raise ValueError()
            reply=lab.pool.ask('blue','blue',b,path[:i+1],ticket)
            offers=reply['offers']
            trace.append(dict(action=a,reason='人工选择',**reply))
        return trace

if __name__=='__main__':
    lab=Lab(ROOT/'memory.sqlite3')
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    host='127.0.0.1:'+str(server.server_port)
    print('http://'+host,flush=True)
    if '--no-browser' not in sys.argv:webbrowser.open('http://'+host)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        server.server_close()
        with lab.lock:lab.close()
