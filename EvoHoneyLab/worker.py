"""Pure JSON workers. No tools, shell, file storage or target addresses."""
import sys, json, math, random
from collections import Counter

A = ['首页','工单','进度','留言','样例库','演示单','帮助']
GOALS = [['工单','进度'], ['留言','帮助'], ['样例库','演示单'], ['演示单','样例库','进度']]
NEXT = {'首页':['工单','帮助','样例库'], '工单':['进度','留言','首页'],
        '进度':['留言','首页','工单'], '留言':['帮助','工单','进度'],
        '样例库':['演示单','首页','帮助'], '演示单':['样例库','进度','首页'],
        '帮助':['工单','样例库','留言']}

def red(memory, task, path, offers, seed):
    # Contextual bandit. No alert, detection score or hidden label as input.
    rng = random.Random(seed)
    pending = set(GOALS[task])-set(path)
    if not path:
        return ['首页','进入虚拟服务台，建立会话']
    def utility(a):
        n,total = memory.get(str(task)+':'+path[-1]+a,[0,0])
        return (2*(a in pending) + total/(n+1) + 1/math.sqrt(n+1)
                - .6*path.count(a) + rng.random()*.45)
    choice=max(offers,key=utility)
    return [choice,'完成目标中的未访问项' if choice in pending else '按历史收益和访问次数探索下一页']

def red_update(memory, task, path):
    for i in range(1,len(path)):
        key=str(task)+':'+path[i-1]+path[i]
        n,total=memory.get(key,[0,0])
        reward=int(path[i] not in path[:i]) + int(path[i] in GOALS[task])
        memory[key]=[n+1,total+reward]
    return memory

def features(path):
    return set(path)|{a+'→'+b for a,b in zip(path,path[1:])}

def risk(memory,path):
    # Smoothed multinomial naive Bayes, balanced prior; vocabulary fixed.
    scores=[]
    for side in memory:
        scores.append(sum(math.log((side.get(f,0)+1)/(sum(side.values())+56)) for f in features(path)))
    return round(1/(1+math.exp(scores[0]-scores[1])),4)

def blue(memory,path,ticket):
    a=path[-1]
    p=risk(memory,path)
    messages={'首页':'杉云服务台 · 当前仅有一张体验工单','工单':ticket+' / 显示器更换申请',
              '进度':ticket+' / 已受理，等待排期','留言':'本次会话留言已记录，共 %d 条'%path.count('留言'),
              '帮助':'服务时间 09:00–17:00，可查看进度或提交留言。',
              '样例库':'教学空间 · 仅包含虚构记录 D-08','演示单':'D-08 / 会议室设备巡检 · 已归档'}
    offers=list(NEXT[a])
    if p>=.65 and a not in ('样例库','演示单') and '样例库' not in offers:
        offers.append('样例库')
    return dict(text=messages[a]+(' · 可查看教学副本 D-08' if p>=.65 else ''),offers=offers,risk=p,mode='扩展' if p>=.65 else '标准')

def blue_update(memory,path,label):
    memory[label]=dict(Counter(memory[label])+Counter(features(path)))
    return memory

def predict(memory,paths):
    return [risk(memory,path) for path in paths]

def suite():
    # Fixed synthetic cases, including ordinary sessions that visit demos.
    normal=['0132','0612','0123','0461','0613','0136','0120','0463','0640','012','013','061']
    test=['0454','0452','0645','0450','0464','045','0646','0461','0452','0645','0613','0640']
    return [list(map(lambda k:A[int(k)],s)) for s in normal+test]

def judge(path,task,p,probs):
    truth=int(task>=2)
    hit=p>=.65
    tp=sum(x>=.65 for x in probs[12:])
    fp=sum(x>=.65 for x in probs[:12])
    missing=sorted(set(GOALS[task])-set(path))
    verdict=['正确放行','误报','漏报','正确告警'][truth*2+hit]
    return dict(verdict=verdict,truth=truth,goal=GOALS[task],missing=missing,
                score=round(100*(1-len(missing)/len(GOALS[task]))),tp=tp,fp=fp,
                f1=round(200*tp/(12+tp+fp),1),
                review=verdict+'。'+('尚未访问：'+'、'.join(missing) if missing else '本轮目标均已访问。')+
                (' 建议复核正常访问与测试访问的重叠路径。' if truth!=hit else ' 保留本轮记录用于版本对照。'))

if __name__=='__main__':
    methods={'red':[red,red_update],'blue':[blue,blue_update,predict],'judge':[suite,judge]}[sys.argv[1]]
    for line in sys.stdin:
        name,args=json.loads(line)
        fn=next(f for f in methods if f.__name__==name)
        print(json.dumps(fn(*args)),flush=True)
