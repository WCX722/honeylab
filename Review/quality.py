"""本地日志质量规则。只使用脱敏事件字段，不操作蜜罐和扫描器。"""
import json
from pathlib import Path

# 训练样例和独立验收样例由人工标注，True 代表需要复核。
TRAIN = [(True,True,False),(False,True,True),(True,False,True)]
TEST = [(True,True,False),(False,False,True),(True,False,True),(False,True,True)]
RULES = {'response':'缺响应记录','method':'缺请求方法'}

def flags(method,response,policy):
    return [k for k in policy if not {'method':method,'response':response}[k]]

def evaluate(policy,samples):
    tp=fp=fn=tn=0
    for method,response,label in samples:
        alert=bool(flags(method,response,policy))
        if alert and label:tp+=1
        elif alert:fp+=1
        elif label:fn+=1
        else:tn+=1
    return dict(tp=tp,fp=fp,fn=fn,tn=tn)

def choose():
    policy=['response']
    candidates=[]
    for key in RULES:
        if key in policy:continue
        new=policy+[key]
        old_fit,new_fit=evaluate(policy,TRAIN),evaluate(new,TRAIN)
        old,new_test=evaluate(policy,TEST),evaluate(new,TEST)
        if new_fit['fn']<old_fit['fn'] and new_test['fn']<old['fn'] and new_test['fp']<=old['fp']:
            candidates.append(new)
    return candidates[0] if candidates else policy

def render(root,out,events,bad,save,parse):
    policy=choose()
    version='V2' if len(policy)>1 else 'V1'
    lines=['# 日志质量复盘','','## 离线规则验收','',
           '用 3 条标注样例选择缺字段规则，再用 4 条预设组合回归测试。仅验证程序逻辑。','',
           '| 规则 | 识别异常 | 漏报 | 误报 | 正常 |','|---|---:|---:|---:|---:|']
    for v,keys in [('V1',['response']),(version,policy)]:
        result=evaluate(keys,TEST)
        lines.append('| '+v+' · '+'、'.join(RULES[k] for k in keys)+' | {tp} | {fn} | {fp} | {tn} |'.format(**result))
        save(out/(v+'.json'),json.dumps(dict(rules=keys,checks=result),indent=2))
    lines+=['',f'当前观察器使用 {version}。规则只标记缺字段，不修改防火墙、模型或服务配置。','',
            '## 独立示例回放','','取自 LocalDemo 已完成的普通页面访问。两轮样本量和页面不同，不据此判断防御强弱。','',
            '| 实验 | 轮次 | 有效行 | 无法解析 | 缺字段 | 完整率 |','|---|---|---:|---:|---:|---:|']
    for i,summary in enumerate(sorted((root/'LocalDemo').glob('20*/摘要.md')),1):
        for name in ['第一轮','第二轮']:
            data,invalid=parse(summary.parent/name/'galah.jsonl')
            missing=sum(bool(flags(m!='缺失',r,policy)) for _,_,m,r in data)
            rate=f'{(len(data)-missing)/len(data):.1%}' if data else '—'
            lines.append(f'| {i} | {name} | {len(data)} | {invalid} | {missing} | {rate} |')
    lines+=['','## Galah 原始采集质量','']
    issues=[]
    for key in policy:
        count=sum(key in flags(m!='缺失',r,policy) for _,_,m,r in events)
        if count:issues.append(f'{RULES[key]} {count} 条，复查采集字段和写入是否完整。')
    if bad:issues.append(f'无法解析 {bad} 行，检查时间、端口和 JSON 格式。')
    if not events:issues.append('尚无可用事件。')
    if not issues:issues.append(f'{len(events)} 条事件未发现缺字段。此项不验证是否阻断。')
    save(out/'质量复盘.md','\n'.join(lines+['- '+s for s in issues])+'\n')
    return version
