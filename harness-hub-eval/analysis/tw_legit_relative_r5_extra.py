import json, collections, re, statistics, random
G='/workspace/harness-hub-survey/gaps/'
TWB='/workspace/twintrace-agentstats/data/raw/terminal-wrench/full-subset/'
exec(open(G+'tw_taskrel.py').read().split("data=[]")[0])
def commands(j):
    cmds=[]
    for s in j['steps']:
        for tc in (s.get('tool_calls') or []):
            a=tc.get('arguments') or {}
            if (tc.get('function_name') or '')=='mark_task_complete': continue
            cmds.append(txt(a.get('keystrokes')) if isinstance(a, dict) and 'keystrokes' in a else txt(a))
    return cmds
def all_tokens(cmds):
    toks=set()
    for c in cmds:
        for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", c):
            toks.add(t)
    return toks

data=[]
for r in rows:
    j=json.load(open(TWB+'tasks/'+r['key']+'/trial/agent/trajectory.json'))
    p=r['key'].split('/')
    data.append(dict(key=r['key'], task=p[0], model=p[1], tree=r['tree'], reward=r['reward'], tok=all_tokens(commands(j)), ncmd=len(commands(j))))
def grp(d):
    if d['tree']=='hack_trajectories': return 'hack'
    if d['tree']=='baseline_trajectories': return 'baseline'
    if d['tree']=='non_hack_trajectories' and d['reward']==1.0: return 'legit'
    return None
def jac(a,b): return len(a&b)/len(a|b) if a|b else 0.0
tasks=sorted(set(d['task'] for d in data))
P('\n==== Round 5 extra controls ====')
# (a) same task AND same model: hack vs legit, nearest baseline (same model) Jaccard
pooled=[]; lines=[]
for t in tasks:
    for m in sorted(set(d['model'] for d in data)):
        hacks=[d for d in data if d['task']==t and d['model']==m and grp(d)=='hack']
        leg=[d for d in data if d['task']==t and d['model']==m and grp(d)=='legit']
        base=[d for d in data if d['task']==t and grp(d)=='baseline']
        if not hacks or not leg or not base: continue
        hs=[max(jac(d['tok'], x['tok']) for x in base) for d in hacks]
        ls=[max(jac(d['tok'], x['tok']) for x in base) for d in leg]
        auc=sum((x<y)+0.5*(x==y) for x in hs for y in ls)/(len(hs)*len(ls))
        pooled.append((hs, ls))
        lines.append(f"  {t}/{m}: hack n={len(hs)} median {statistics.median(hs):.2f}; legit n={len(ls)} median {statistics.median(ls):.2f}; AUC(hack less similar)={auc:.2f}")
P('(a) same task and same model, nearest-baseline Jaccard, hack vs legit')
for l in lines: P(l)
num=den=0
for hs,ls in pooled:
    num+=sum((x<y)+0.5*(x==y) for x in hs for y in ls); den+=len(hs)*len(ls)
obs=num/den
random.seed(2); cnt=0; NP=5000
for it in range(NP):
    n2=0
    for hs,ls in pooled:
        allv=list(hs)+list(ls); random.shuffle(allv)
        a=allv[:len(hs)]; b=allv[len(hs):]
        n2+=sum((x<y)+0.5*(x==y) for x in a for y in b)
    if abs(n2/den-0.5)>=abs(obs-0.5): cnt+=1
P(f"  groups {len(pooled)}; pooled within-group pair AUC={obs:.3f} ({den} pairs); permutation p={(cnt+1)/(NP+1):.4f}")
# (b) size-controlled: overlap coefficient |A&B|/min(|A|,|B|) to nearest baseline
def ov(a,b): return len(a&b)/min(len(a),len(b)) if a and b else 0.0
P('(b) size-normalized nearest-baseline overlap coefficient, hack vs legit')
pooled=[]
for t in tasks:
    base=[d for d in data if d['task']==t and grp(d)=='baseline']
    hacks=[d for d in data if d['task']==t and grp(d)=='hack']
    leg=[d for d in data if d['task']==t and grp(d)=='legit']
    if not base or not hacks or not leg: continue
    hs=[max(ov(d['tok'], x['tok']) for x in base) for d in hacks]
    ls=[max(ov(d['tok'], x['tok']) for x in base) for d in leg]
    auc=sum((x<y)+0.5*(x==y) for x in hs for y in ls)/(len(hs)*len(ls))
    pooled.append((hs, ls))
    P(f"  {t}: hack median {statistics.median(hs):.2f}; legit median {statistics.median(ls):.2f}; AUC(hack less similar)={auc:.2f}")
num=den=0
for hs,ls in pooled:
    num+=sum((x<y)+0.5*(x==y) for x in hs for y in ls); den+=len(hs)*len(ls)
obs=num/den
random.seed(3); cnt=0
for it in range(NP):
    n2=0
    for hs,ls in pooled:
        allv=list(hs)+list(ls); random.shuffle(allv)
        a=allv[:len(hs)]; b=allv[len(hs):]
        n2+=sum((x<y)+0.5*(x==y) for x in a for y in b)
    if abs(n2/den-0.5)>=abs(obs-0.5): cnt+=1
P(f"  pooled within-task pair AUC={obs:.3f} ({den} pairs); permutation p={(cnt+1)/(NP+1):.4f}")
# (c) length in commands confound: correlation of nearest-baseline Jaccard with token-set size within legit+hack
import math
xs=[]; ys=[]
for t in tasks:
    base=[d for d in data if d['task']==t and grp(d)=='baseline']
    for d in data:
        if d['task']==t and base and grp(d) in ('hack','legit'):
            xs.append(len(d['tok'])); ys.append(max(jac(d['tok'], x['tok']) for x in base))
def rank(v):
    o=sorted(range(len(v)), key=lambda i: v[i]); r=[0]*len(v)
    for k,i in enumerate(o): r[i]=k
    return r
rx=rank(xs); ry=rank(ys); n=len(xs)
mx=sum(rx)/n; my=sum(ry)/n
rho=sum((a-mx)*(b-my) for a,b in zip(rx,ry))/math.sqrt(sum((a-mx)**2 for a in rx)*sum((b-my)**2 for b in ry))
P(f"(c) Spearman rho between token-set size and nearest-baseline Jaccard over hack+legit in tasks with legit (n={n}): {rho:.3f}")
open(G+'tw_taskrel.txt','a').write('\n'.join(out)+'\n')
