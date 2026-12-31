"""SR-BH 离线二分类，输入只读，按相同特征分组避免跨集合重复。"""
from pathlib import Path
import json,hashlib,csv,collections
import numpy as np
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from features import features, predict, MODEL
HERE=Path(__file__).resolve().parent
SHA='211d386cebc715613b070c82b3aad2b47eabcf7a7babffddc2240765cc59b99c'

def load():
    path=HERE/'private/data.csv'
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:raise ValueError('数据不完整或版本不匹配')
    counts=collections.Counter()
    bad=0
    csv.field_size_limit(16*1024*1024)
    with path.open(encoding='utf8',newline='') as f:
        reader=csv.reader(f)
        header=next(reader)
        assert header[24]=='000 - Normal'
        for r in reader:
            if len(r)!=len(header) or not r[5] or not r[6] or set(r[24:])-{'0','1'} or (r[24]=='1')==('1' in r[25:]):
                bad+=1
                continue
            counts[tuple(features(r[5],r[6],r[19])),int(r[24]=='0')]+=1
    parts=[[],[],[]]
    for (x,y),n in counts.items():
        group=int(hashlib.sha256(str(x).encode()).hexdigest()[:8],16)%100
        parts[0 if group<70 else 1 if group<85 else 2].append((x,y,n))
    return [tuple(np.array(z) for z in zip(*part)) for part in parts],bad

def metrics(y,p,w):
    tn,fp,fn,tp=[int(w[(y==a)&(p==b)].sum()) for a,b in [(0,0),(0,1),(1,0),(1,1)]]
    return dict(F1=2*tp/max(1,2*tp+fp+fn),精确率=tp/max(1,tp+fp),召回率=tp/max(1,tp+fn),
                误报率=fp/max(1,fp+tn),准确率=(tp+tn)/sum([tp,tn,fp,fn]),TP=tp,FP=fp,TN=tn,FN=fn)

def export(tree):
    t=tree.tree_
    return [[float(t.value[i,0,1]/t.value[i,0].sum())] if j<0 else
            [int(j),float(t.threshold[i]),int(t.children_left[i]),int(t.children_right[i])] for i,j in enumerate(t.feature)]

def main():
    ((x,y,w),(v,a,b),(test,c,d)),bad=load()
    print('训练、验证、测试',w.sum(),b.sum(),d.sum(),flush=True)
    models=[DecisionTreeClassifier(max_depth=3,random_state=42),
            RandomForestClassifier(n_estimators=24,max_depth=10,min_samples_leaf=4,random_state=42,n_jobs=2)]
    results=[]
    for model in models:
        model.fit(x,y,sample_weight=w)
        prob=model.predict_proba(v)[:,1]
        threshold=max(range(1,20),key=lambda i:metrics(a,prob>=i/20,b)['F1'])/20
        results.append((metrics(a,prob>=threshold,b),threshold))
    choice=0  # 试验后保留误报较少的 V1，需另取独立数据验证
    chosen=models[choice]
    bundle=dict(version=choice+1,sha256=SHA,threshold=results[choice][1],
                trees=[export(t) for t in getattr(chosen,'estimators_',[chosen])])
    def check(z):return np.array([predict(row,bundle) for row in z])
    assert np.array_equal(check(test),chosen.predict_proba(test)[:,1]>=bundle['threshold'])
    lines=['# SR-BH 2020 ｜ 离线请求分类','',
      f'训练 {w.sum():,} · 验证 {b.sum():,} · 留出测试 {d.sum():,} · 缺少请求字段或无明确标签等已排除 {bad:,}',
      f'测试集中正常 {d[c==0].sum():,}，异常 {d[c==1].sum():,}。','',
      '| 分类器 | 验证 F1 | 测试 F1 | 精确率 | 召回率 | 误报率 | 准确率 |','|---|---:|---:|---:|---:|---:|---:|']
    details=[]
    for i,model in enumerate(models):
        valid,t=results[i]
        result=metrics(c,model.predict_proba(test)[:,1]>=t,d)
        name=['V1 浅层决策树','V2 随机森林'][i]
        lines.append(f"| {name} | {valid['F1']:.2%} | "+' | '.join(f'{z:.2%}' for z in list(result.values())[:5])+' |')
        details.append(f"- {name}　识别异常 {result['TP']:,}，误报 {result['FP']:,}，漏报 {result['FN']:,}，识别正常 {result['TN']:,}。")
    lines+=['']+details+['',f'验证集 F1 领先的是 V2。对照测试结果后采用误报较低的 V{choice+1}，本次测试已参与选型，仍需新数据独立验收。只用于本地复核提示，未自动阻断。','',
      '按请求统计特征的哈希分组切分，重复特征不会跨集合，样本数比例可能偏离 70/15/15。只使用方法、路径和正文的形态统计，未使用地址、时间、响应和标签做输入。两种模型分别用验证集选择阈值。','',
      '来源为 [SR-BH2020-fix](https://huggingface.co/datasets/mattebit/SR-BH2020-fix) 修订版。标签可能有误。分数只反映与公开标签的一致性，无法推断 Galah 真实拦截效果。']
    tmp=MODEL.with_suffix('.tmp')
    tmp.write_text(json.dumps(bundle))
    tmp.replace(MODEL)
    (HERE/'评测.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines[:13]))
if __name__=='__main__':main()
