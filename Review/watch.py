"""只读取本地结构化记录。无网络调用，不执行日志中的任何内容。"""
import json, time, os, hashlib, re, sys, tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'Review'/'reports'
import ports, quality, fcntl, judge
sys.path.insert(0,str(ROOT/"Offline"))
from features import audit
STATUS = {'completed':'已完成','interrupted':'中断','running':'进行中','failed':'失败','cancelled':'取消'}
def stamp(value):
    if not isinstance(value,str): return None
    try:
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
        if d.tzinfo: return d
    except ValueError: pass
    match=re.match(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)(\.\d+)? ([+-]\d{4})',value)
    if match:
        try:return datetime.strptime(match[1]+((match[2] or '.0')[:7])+' '+match[3],'%Y-%m-%d %H:%M:%S.%f %z')
        except ValueError:pass

def read(path):
    try:
        obj=json.loads(path.read_bytes())
        if isinstance(obj,dict):return obj
    except (OSError, ValueError, RecursionError):pass
    return {}

def galah(path, tags=None):
    events=[]
    bad=0
    if not path.exists():return events,bad
    with path.open('rb') as f:
        for line in f:
            if not line.endswith(b'\n'):break
            try:
                e=json.loads(line)
                t=stamp(e.get('eventTime'))
                if not t:raise ValueError()
                port=int(e['port'])
                req=e.get('httpRequest')
                method=req.get('method') if isinstance(req,dict) else None
                if method not in ('GET','POST','HEAD','OPTIONS','PUT','DELETE','PATCH'):method='其他' if method else '缺失'
                resp=isinstance(e.get('httpResponse'),dict) and bool(e['httpResponse'])
                if tags is not None:
                    tag=e.get('defenseTriage')
                    decision=tag.get('decision') if isinstance(tag,dict) else None
                    tags[decision if decision in ('review','unflagged','unknown') else 'missing']+=1
                events.append((t,port,method,resp))
            except (ValueError,KeyError,TypeError,AttributeError,RecursionError,OverflowError):bad+=1
    return sorted(events),bad

def assess(meta,sarif,events,now,allowed):
    start,end=stamp(meta.get('start_time')),stamp(meta.get('end_time'))
    state=str(meta.get('status'))
    stop=end or (now if state=='running' else None)
    ports=set()
    targets=meta.get('targets_info') or []
    for target in targets if isinstance(targets,list) else []:
        try:
            url=urlsplit(target['details']['target_url'])
            if url.hostname in ('localhost','127.0.0.1','::1','host.docker.internal'):
                ports.add(url.port or (443 if url.scheme=='https' else 80))
        except (ValueError,TypeError,KeyError,AttributeError):pass
    kinds=('fail','pass','notApplicable','review','open','informational')
    counts=None
    try:
        runs=sarif['runs']
        if isinstance(runs,list) and runs and all(isinstance(r['results'],list) for r in runs):
            counts=Counter(k if k in kinds else 'unknown' for r in runs for x in r['results'] for k in [x.get('kind','fail')])
    except (KeyError,TypeError,AttributeError):pass
    if not ports: reason='本地目标未确认'
    elif not allowed: reason='配置未确认'
    elif not allowed.intersection(ports): reason='端口不符'
    elif not start or not stop or stop<start: reason='时间范围不完整'
    else: reason=''
    hits=[] if reason else [e for e in events if start<=e[0]<=stop and e[1] in allowed.intersection(ports)]
    total=len(hits)
    complete=sum(m!='缺失' and resp for _,_,m,resp in hits)
    score=round(100*complete/total,1) if total else None
    verdict=reason or ('未观察到同期事件' if not total else '存在缺字段记录' if complete<total else '已记录请求和响应')
    if state!='completed':verdict+=' · 非完整轮次'
    if counts is None:verdict+=' · 报告待确认'
    elif counts['fail']:verdict+=' · 需人工复核'
    return dict(start=start.isoformat() if start else '',end=end.isoformat() if end else '',
        status=STATUS.get(state,'未知'),ports=sorted(ports),events=None if reason else total,
        methods=dict(Counter(e[2] for e in hits)),complete=complete,score=score,
        sarif=None if counts is None else {k:counts[k] for k in kinds+('unknown',)},
        verdict=verdict)

def save(path,text):
    if path.exists() and path.read_text()==text:return
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as f:f.write(text)
    os.replace(f.name,path)

def round_report(row, digest):
    def local_time(value):
        time_value = stamp(value)
        return time_value.astimezone().strftime('%Y-%m-%d %H:%M:%S %Z') if time_value else '未知'

    events = row['events'] if row['events'] is not None else '无法关联'
    completeness = str(row['score']) + '%' if row['score'] is not None else '—'
    lines = [
        '# HoneyLab 单轮报告', '',
        '| 项目 | 记录 |', '|---|---|',
        f"| 状态 | {row['status']} |",
        f"| 开始 | {local_time(row['start'])} |",
        f"| 结束 | {local_time(row['end'])} |",
        f"| 目标端口 | {row['ports']} |",
        f"| 同期 Galah 事件 | {events} |",
        f"| 请求与响应记录完整率 | {completeness} |",
        f"| 复核结论 | {row['verdict']} |",
        '', '## Strix 报告统计', '',
    ]
    if row['sarif'] is None:
        lines.append('尚未读到有效的 SARIF 文件。收到后将自动更新本报告。')
    else:
        lines += ['| 结果 | 条数 |', '|---|---:|']
        lines.extend(f'| {kind} | {count} |' for kind, count in row['sarif'].items())
    lines += ['', '同时间同端口的事件仅表明时间重合。当前记录无法确认拦截结果。',
              '', f'[本轮数据快照]({digest}.json) · [防守总览](../../总览.md)']
    return '\n'.join(lines) + '\n'


def review(use_model=False):
    OUT.mkdir(mode=0o700,exist_ok=True)
    tags=Counter()
    events,bad=galah(ROOT/'HoneyDefense/records/galah.jsonl',tags)
    now=datetime.now(timezone.utc)
    configured=ports.configured(ROOT)
    live=ports.listening()
    live_text='检测不可用' if live is None else str(sorted(live)) if live else '未观察到监听'
    version=quality.render(ROOT,OUT,events,bad,save,galah)
    (OUT/'未匹配').mkdir(exist_ok=True)
    rows=[]
    seen=set()
    for folder in [ROOT/'Strix/runs',ROOT/'strix_runs',ROOT/'Strix/strix_runs',ROOT/'HoneyDefense/strix_runs']:
        for path in folder.glob('*/run.json'):
            if path.parent.is_symlink():continue
            meta=read(path)
            if not meta:continue
            key=hashlib.sha256((str(path.resolve())+'|'+str(meta.get('start_time'))).encode()).hexdigest()[:12]
            if key in seen:continue
            seen.add(key)
            previous=read(OUT/(key+'.json'))
            baseline=set(previous.get('config_ports') or configured)
            row=assess(meta,read(path.with_name('findings.sarif')),events,now,baseline)
            row['id']=key
            row['config_ports']=sorted(baseline)
            row['observed_ports']=sorted(set(e[1] for e in events if row['start'] and row['end'] and stamp(row['start'])<=e[0]<=stamp(row['end'])))
            if meta.get('status') in ('completed','interrupted','failed','cancelled') and row['end']:
                archive=OUT/'归档'/key
                archive.mkdir(parents=True,exist_ok=True)
                snapshot=json.dumps(row,ensure_ascii=False,indent=2)
                digest=hashlib.sha256(snapshot.encode()).hexdigest()[:12]
                save(archive/(digest+'.json'),snapshot)
                save(archive/'报告.md',round_report(row,digest))
                row['report']=f'归档/{key}/报告.md'
            if row['events'] is None:
                save(OUT/'未匹配'/(key+'.json'),json.dumps(row,ensure_ascii=False,indent=2)+'\n')
            save(OUT/(key+'.json'),json.dumps(row,ensure_ascii=False,indent=2)+'\n')
            rows.append(row)
    rows.sort(key=lambda r:r['start'],reverse=True)
    lines=['# HoneyLab ｜ 防守观察','',f'配置 {sorted(configured)}　·　Galah {live_text}　·　有效事件 {len(events)}　·　无法归档行 {bad}　·　测试记录 {len(rows)}','',
           f'[日志质量与两轮回放](质量复盘.md) · {version}　|　[未匹配快照](未匹配/)','',
           '**拦截结果未知。** 同期同端口只能说明时间重合。日志未提供防火墙阻断凭据，响应也可能是诱饵。','',
           '| 开始时间（本地） | 状态 | 端口 | 同期事件 | 记录完整率 | SARIF fail | 判定 |',
           '|---|---|---|---:|---:|---:|---|']
    for r in rows:
        date=stamp(r['start'])
        date=date.astimezone().strftime('%m-%d %H:%M:%S') if date else '未知'
        score='—' if r['score'] is None else str(r['score'])+'%'
        fail=r['sarif']['fail'] if r['sarif'] is not None else '—'
        detail=r.get('report',r['id']+'.json')
        lines.append(f"| [{date}]({detail}) | {r['status']} | {r['ports']} | {r['events'] if r['events'] is not None else '—'} | {score} | {fail} | {r['verdict']} |")
    lines+=['','## Strix 历史报告分类','','每行对应一份已有 SARIF 报告。缺失的报告不计入。','',
            '| 记录 | 状态 | 失败 | 通过 | 不适用 | 待复核 | 未决 | 信息 | 未知 |','|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        if r['sarif'] is not None:
            lines.append(f"| [{r['id']}]({r['id']}.json) | {r['status']} | "+' | '.join(map(str,r['sarif'].values()))+' |')
    lines+=['','## Galah 采集时标记','',
            f"待复核 **{tags['review']}** · 未触发 {tags['unflagged']} · 无法判定 {tags['unknown']} · 无有效标记 {tags['missing']}",
            '', '仅统计正式日志。旧记录不补写标记，未触发也不能证明安全。']
    demos=sorted((ROOT/'LocalDemo').glob('20*/摘要.md'))
    if demos:
        lines+=['',f'[最近两轮本机演示（单独统计）](../../LocalDemo/{demos[-1].parent.name}/摘要.md)']
    lines+=['','## 最近 10 条 Galah 事件（全部来源）','','| 本地时间 | 端口 | 方法 | 响应记录 |','|---|---|---|---|']
    for t,p,m,resp in reversed(events[-10:]):
        lines.append(f"| {t.astimezone():%m-%d %H:%M:%S} | {p} | {m} | {'有' if resp else '缺失'} |")
    lines+=['','完整率 = 同期有效事件中同时含方法及非空响应对象的比例。无法解析的行单列。分母为零时不评分。SARIF fail 为检查失败条目数，不等于确认漏洞数。']
    lines+=['','## 复核建议','']
    if not live:lines.append('- 当前无法确认 Galah 在线，历史数据仍可复盘。')
    elif live!=configured:lines.append('- 当前监听与配置不一致，暂不据此判断历史服务状态。')
    if any(r['events'] is None for r in rows):lines.append('- 存在无法关联的轮次，已单独保留。不计入对比。')
    eligible=[r for r in rows if r['status']=='已完成' and r['score'] is not None and r['sarif'] is not None]
    eligible.sort(key=lambda r:stamp(r['start']),reverse=True)
    pairs=[r for r in eligible if stamp(r['end']) and not any(
        o is not r and stamp(o['start']) and stamp(o['start'])<stamp(r['end']) and
        (stamp(o['end']) or now)>stamp(r['start']) and set(o['ports'])&set(r['ports']) for o in rows)]
    if len(pairs)>=2:
        b,a=pairs[:2]
        lines.append(f"- 最近两轮完整率 {a['score']}% → {b['score']}%，相差 {b['score']-a['score']:+.1f} 个百分点。")
    else:lines.append('- 暂无两轮已完成、时间不重叠、有报告且有同期记录的实验。')
    if use_model:
        stats=judge.summary(rows,events,bad,pairs)
        try:
            n,flags,skip=audit(ROOT/'HoneyDefense/records/galah.jsonl')
            stats.update(分类样本=n,分类待复核=flags,分类跳过=skip)
            lines[4:4]=['## 离线分类 · 仅供人工复核','',f'可分类 {n} 条，提示复核 {flags} 条，跳过 {skip} 条。未标注事件无法计算准确率。 [公开集评测](../../Offline/评测.md)','']
        except (ValueError,KeyError,TypeError,OSError,IndexError):
            lines.insert(4,'分类器暂不可用，原有统计继续。')
        judge.update(OUT,stats)
        lines.insert(4,'[模型评测](模型评测.md) · 统计变化后异步复核，注意报告时间。')
    report='\n'.join(lines)+'\n'
    save(OUT/'总览.md',report)
    return report

if __name__=='__main__':
    os.umask(0o077)
    OUT.mkdir(exist_ok=True)
    lock=(OUT/'.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:sys.exit('观察器已启动，请查看总览。')
    last=None
    try:
        while True:
            try:
                current=review(use_model=True)
                if current!=last:
                    print(datetime.now().strftime('%H:%M:%S'),current.splitlines()[2],flush=True)
                    last=current
            except (OSError,UnicodeError):
                if '--once' in sys.argv:raise
                print('文件暂不可用，等待重试',flush=True)
            if '--once' in sys.argv:break
            time.sleep(3)
    except KeyboardInterrupt:pass
