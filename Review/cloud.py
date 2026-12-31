"""仅手动发送已核验的整数计数。"""
import getpass,os,json,hashlib
from pathlib import Path
import judge
out=Path(__file__).resolve().parent/'reports'
s=json.loads((out/'评测统计.json').read_text())
if set(s)!=set(judge.summary([],[],0,[])) or not all(type(v) is int and v>=0 for v in s.values()):
    raise SystemExit('统计格式异常，已取消')
print('将向 OpenRouter 免费模型发送以下计数以及固定评判规则',s)
token=getpass.getpass('输入新密钥进行单次评测，直接回车取消 ')
if not token:raise SystemExit('已取消')
config=json.loads((Path.home()/'.strix/cli-config.json').read_text())['env']
if token==config.get('LLM_API_KEY'):raise SystemExit('请使用单独的新密钥')
os.environ['HONEYLAB_NEW_KEY']=token
key=hashlib.sha256(json.dumps(s,sort_keys=True).encode()).hexdigest()[:16]
if not judge.grade(out,s,'cloud-'+key,True):raise SystemExit('云端评测失败，请查看云端评测.md')
print(out/'云端评测.md')
