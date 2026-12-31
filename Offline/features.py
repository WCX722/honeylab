"""统计特征，不保留请求文本。"""
from math import log2
import hashlib,json
from pathlib import Path
MODEL=Path(__file__).with_name('classifier.json')

def features(method,path,body):
    def shape(s):
        s=s[:4096]
        size=len(s)
        return [round(log2(1+size),2),s.count('/'),s.count('='),s.count('&'),s.count('%'),
                sum(c.isdigit() for c in s),sum(not c.isalnum() for c in s),len(set(s))]
    return [int(method=='GET'),int(method=='POST')]+shape(path)+shape(body)

def predict(x,model):
    def score(tree):
        i=0
        while len(tree[i])>1:
            j,v,left,right=tree[i]
            i=left if x[j]<=v else right
        return tree[i][0]
    return sum(score(t) for t in model['trees'])/len(model['trees'])>=model['threshold']

def audit(path):
    model=json.loads(MODEL.read_text())
    total=alerts=skipped=0
    if path.exists():
        with path.open('rb') as f:
            for line in f:
                if not line.endswith(b'\n'):break
                try:
                    r=json.loads(line)['httpRequest']
                    m,p,b=r['method'],r['request'],r.get('body') or ''
                    if not all(isinstance(v,str) for v in (m,p,b)) or not m or not p.startswith('/'):
                        raise ValueError()
                    alerts+=int(predict(features(m,p,b),model))
                    total+=1
                except (TypeError,KeyError,ValueError,AttributeError,RecursionError):skipped+=1
    return total,alerts,skipped
