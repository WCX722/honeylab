"""Local-only HTTP tripwire and DeepSeek aggregate incident review."""
from collections import Counter
from pathlib import Path
import os,sys,json,time,getpass,urllib.request,urllib.error
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'records'
DATA.mkdir(exist_ok=True,mode=0o700)
os.umask(0o077)
METHODS=('GET','POST','HEAD','PUT','PATCH','DELETE','OPTIONS')
def append(file,data):
    with (DATA/file).open('a',encoding='utf8') as out:
        out.write(json.dumps(data,ensure_ascii=False)+'\n')
def stats():
    counts=Counter()
    for file in ('local.jsonl','galah.jsonl'):
        p=DATA/file
        if not p.exists():continue
        with p.open() as f:
            for line in f:
                try:
                    e=json.loads(line)
                    if file=='local.jsonl':
                        method=e['method']
                        kind='root' if e['category']=='root' else 'other'
                    else:
                        method=e['httpRequest']['method']
                        kind=e.get('responseMetadata',{}).get('generationSource')
                        if kind not in ('llm','cache','static'):kind='other'
                    counts[file+'/'+(method if method in METHODS else 'OTHER')+'/'+kind]+=1
                except (ValueError,KeyError,TypeError,AttributeError):continue
    return counts

def review():
    current=stats()
    if not current:sys.exit('尚无事件，未调用模型。')
    prev=DATA/'baseline.json'
    old=json.loads(prev.read_text()) if prev.exists() else {}
    if current==old:sys.exit('没有新增事件。')
    key=os.getenv('DEEPSEEK_API_KEY') or getpass.getpass('本机输入 DeepSeek API Key（不显示）：').strip()
    if not key:sys.exit('没有密钥，未调用模型。')
    req=urllib.request.Request('https://api.deepseek.com/chat/completions',
        data=json.dumps(dict(model='deepseek-flash',messages=[
        dict(role='system',content='你是防守审计员。用中文比较两次累计计数，区分观测、局限和人工复核建议。不能断言攻击或身份。不提供攻击方法。'),
        dict(role='user',content=json.dumps(dict(previous=old,current=current)))],max_tokens=1500)).encode(),
        headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=90) as f:
            result=json.load(f)['choices'][0]['message']['content'].strip()
            if not result:sys.exit('模型没有返回正文，未更新。')
    except urllib.error.HTTPError as err:sys.exit('DeepSeek HTTP '+str(err.code))
    except (OSError,KeyError,ValueError,IndexError):sys.exit('调用失败，未更新。')
    append('reviews.jsonl',dict(time=int(time.time()),counts=current,review=result))
    prev.write_text(json.dumps(current))
    print(json.dumps(result,ensure_ascii=False).replace('\\n','\n'))
if __name__=='__main__':review()
