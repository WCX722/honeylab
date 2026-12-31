"""防守记录复核。只发送计数，模型仅可选择已有证据支持的判断。"""
import hashlib,json,os,time,re
from pathlib import Path
from urllib.request import Request,ProxyHandler,build_opener,HTTPRedirectHandler
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import tempfile

BASE='https://openrouter.ai/api/v1'
LABELS={
'classify':'分类器提出复核提示，需用本地标注确认。',
'port':'端口不一致，保留独立记录，不能合并统计。',
'incomplete':'存在未完成轮次，缺少完整观察时间。',
'missing':'存在日志缺字段或解析失败，请核对采集格式。',
'limited':'可比较轮次不足，暂时不能判断两轮变化。',
'review':'有待复核的报告条目，需核对原始证据。',
'coverage':'可以比较记录完整率，拦截效果仍需单独的阻断日志。'}
pool=ThreadPoolExecutor(1)
future=None
retry=0
last=None

def summary(rows,events,bad,pairs):
    return dict(分类样本=0,分类待复核=0,分类跳过=0,轮数=len(rows),未完成=sum(r['status']!='已完成' for r in rows),
        端口不符=sum('端口不符' in r['verdict'] for r in rows),
        可比较轮数=len(pairs),有效事件=len(events),无法解析=bad,
        字段缺失=sum(m=='缺失' or not resp for _,_,m,resp in events),
        有报告=sum(r['sarif'] is not None for r in rows),
        待复核条目=sum(r['sarif']['fail']+r['sarif']['review'] for r in rows if r['sarif']))

def options(s):
    return [k for k,n in [('classify',s['分类待复核']),('port',s['端口不符']),('incomplete',s['未完成']),
        ('missing',s['字段缺失']+s['无法解析']),('review',s['待复核条目']),
        ('limited' if s['可比较轮数']<2 else 'coverage',1)] if n]

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def infer(s,cloud):
    choices=options(s)
    prompt='你审查防守日志质量。按对证据可信度的影响，选出最优先复核的一项，重点考虑能否关联记录。只返回一个英文代号。'+json.dumps(s,ensure_ascii=False)+json.dumps({k:LABELS[k] for k in choices},ensure_ascii=False)
    data={'messages':[{'role':'user','content':prompt}],'temperature':0,'max_tokens':64,'stream':False}
    headers={'Content-Type':'application/json'}
    if cloud:
        config=json.loads((Path.home()/'.strix/cli-config.json').read_text())['env']
        name=config['STRIX_LLM']
        if config['LLM_API_BASE'].rstrip('/')!=BASE or not re.fullmatch(r'openrouter/[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+:free',name):
            raise ValueError('模型或接口不符合限制')
        data['model']=name.split('/',1)[1]
        url=BASE+'/chat/completions'
        headers['Authorization']='Bearer '+os.environ['HONEYLAB_NEW_KEY']
    else:
        url='http://127.0.0.1:11539/api/chat'
        data={'model':'qwen3:1.7b','messages':data['messages'],'stream':False,'think':False,
              'format':{'type':'object','properties':{'priority':{'type':'string','enum':choices}},'required':['priority']},
              'options':{'temperature':0,'num_predict':64}}
    req=Request(url,json.dumps(data).encode(),headers)
    with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=45) as f:
        res=json.load(f)
    k=res['choices'][0]['message']['content'].strip() if cloud else json.loads(res['message']['content'])['priority']
    if k not in choices:raise ValueError('未通过证据校验')
    return data['model'],k

def write(path,text):
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as tmp:tmp.write(text)
    os.replace(tmp.name,path)

def grade(out,s,key,cloud):
    try:
        model,k=infer(s,cloud)
    except Exception as exc:
        write(out/('云端评测.md' if cloud else '模型评测.md'),'# 模型评测暂不可用\n\n本次没有模型结论。错误类型 '+type(exc).__name__+'。规则评估仍在总览中。\n')
        return False
    now=datetime.now().astimezone().isoformat(timespec='seconds')
    report=['# 防守日志 · 模型评测','',f'{now} · {model}','','## 模型选出的首要复核项','',LABELS[k],'',
        '## 规则核对','']+['- '+LABELS[c] for c in options(s)]+['','## 输入统计','','| 指标 | 数量 |','|---|---:|']+[f'| {n} | {v} |' for n,v in s.items()]+['','模型负责排序，说明来自固定规则。未向模型提供请求内容或密钥。不能据此确认攻击成功、阻断或防御提升。']
    text='\n'.join(report)+'\n'
    archive=out/'模型归档'
    archive.mkdir(exist_ok=True)
    write(archive/(key+'.md'),text)
    write(out/('云端评测.md' if cloud else '模型评测.md'),text)
    if cloud:return True
    write(out/'模型版本.txt',key)
    return True

def update(out,s):
    global future,retry,last
    cloud=False
    key=hashlib.sha256(json.dumps([s,cloud,2],sort_keys=True).encode()).hexdigest()[:16]
    if future:
        if not future.done():return
        try:ok=future.result()
        except Exception:ok=False
        future=None
        retry=time.monotonic()+(30 if ok else 300)
        if not ok:last=None
    if time.monotonic()<retry or key==last:return
    marker=out/'模型版本.txt'
    if not (out/'评测统计.json').exists():write(out/'评测统计.json',json.dumps(s,ensure_ascii=False))
    if marker.exists() and marker.read_text()==key and (out/'模型评测.md').exists():
        last=key
        return
    if marker.exists():write(marker,'')
    write(out/'评测统计.json',json.dumps(s,ensure_ascii=False))
    last=key
    future=pool.submit(grade,out,s,key,cloud)
