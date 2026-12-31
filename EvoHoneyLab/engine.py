import json, sqlite3, sys, subprocess, threading, random
from pathlib import Path

ROOT=Path(__file__).resolve().parent
POLICY='(version 1)(allow default)(deny network*)(deny file-write*)(deny process-fork)'
class Pool:
    def __init__(self):
        self.jobs={}
        for role in ('red','blue','judge'):
            cmd=['/usr/bin/sandbox-exec','-p',POLICY,sys.executable,'-I','-B',str(ROOT/'worker.py'),role]
            self.jobs[role]=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env={'PATH':'/usr/bin:/bin'})
        self.cases=self.ask('judge','suite')
    def ask(self,role,method,*args):
        p=self.jobs[role]
        p.stdin.write(json.dumps([method,args])+'\n')
        p.stdin.flush()
        return json.loads(p.stdout.readline())
    def close(self):
        for p in self.jobs.values():
            p.stdin.close()
            p.wait()
            p.stdout.close()

class Lab:
    def __init__(self,db):
        self.pool=Pool()
        self.lock=threading.Lock()
        self.db=sqlite3.connect(db,check_same_thread=False)
        self.db.executescript("""CREATE TABLE IF NOT EXISTS versions(
        id INTEGER PRIMARY KEY,parent INTEGER,red TEXT,blue TEXT,report TEXT);
        CREATE TABLE IF NOT EXISTS head(v INTEGER);
        INSERT INTO head SELECT 0 WHERE NOT EXISTS(SELECT 1 FROM head);""")
    def close(self):
        self.db.close()
        self.pool.close()
    def head(self):
        return self.db.execute('SELECT v FROM head').fetchone()[0]
    def load(self,v):
        if v==0:return {},[{},{}]
        row=self.db.execute('SELECT red,blue FROM versions WHERE id=?',(v,)).fetchone()
        if not row:raise ValueError()
        return tuple(map(json.loads,row))
    def state(self,v=None):
        h=self.head()
        if v is None:v=h
        red,blue=self.load(v)
        report=json.loads(self.db.execute('SELECT report FROM versions WHERE id=?',(v,)).fetchone()[0]) if v else None
        recent=self.db.execute('SELECT id,parent FROM versions ORDER BY id DESC LIMIT 100').fetchall()
        return dict(head=h,v=v,report=report,recent=recent,red=len(red),blue=len(set(blue[0])|set(blue[1])))
    def change(self,v):
        self.load(v)
        with self.db:self.db.execute('UPDATE head SET v=?',(v,))
        return self.state()
    def step(self,task=-1,manual=None):
        h=self.head()
        r,b=self.load(h)
        ask=self.pool.ask
        new=self.db.execute('SELECT coalesce(max(id),0)+1 FROM versions').fetchone()[0]
        if task==-1:task=random.Random(new*421).randrange(4)
        path,trace,offers=[],[],['首页']
        ticket='T-%04d'%new
        for i in range(6):
            if manual is None:
                a,reason=ask('red','red',r,task,path,offers,new*100+i)
            else:
                if i>=len(manual):break
                a,reason=manual[i],'人工选择'
                if a not in offers:raise ValueError()
            path.append(a)
            reply=ask('blue','blue',b,path,ticket)
            offers=reply['offers']
            trace.append(dict(action=a,reason=reason,**reply))
        # Predictions are locked before the judge releases any labels.
        probs=ask('blue','predict',b,self.pool.cases)
        j=ask('judge','judge',path,task,reply['risk'],probs)
        if manual is None:r=ask('red','red_update',r,task,path)
        b=ask('blue','blue_update',b,path,j['truth'])
        after=ask('blue','predict',b,self.pool.cases)
        post=ask('judge','judge',path,task,reply['risk'],after)
        record=dict(trace=trace,task=task,parent=h,manual=manual is not None,judge=j,
                    after={k:post[k] for k in ('tp','fp','f1')})
        with self.db:
            self.db.execute('INSERT INTO versions VALUES(?,?,?,?,?)',(new,h,*map(json.dumps,(r,b,record))))
            self.db.execute('UPDATE head SET v=?',(new,))
        return self.state()
