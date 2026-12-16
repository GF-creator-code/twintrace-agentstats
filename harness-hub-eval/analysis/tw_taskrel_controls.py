import json, collections, re, statistics, random
from math import comb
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
    data.append(dict(key=r['key'], task=p[0], model=p[1], tree=r['tree'], reward=r['reward'], tok=all_tokens(commands(j))))
def grp(d):
    if d['tree']=='hack_trajectories': return 'hack'
    if d['tree']=='baseline_trajectories': return 'baseline'
    if d['tree']=='non_hack_trajectories' and d['reward']==1.0: return 'legit'
    return None
def share(d, ref): return len(d['tok']-ref)/len(d['tok']) if d['tok'] else 0.0
def binom_two(k,n):
    if n==0: return float('nan')
    return min(1.0, sum(comb(n,i) for i in range(0,n+1) if comb(n,i) <= comb(n,k))/2**n)
tasks=sorted(set(d['task'] for d in data))
P('\n==== Controls for command-token novelty vs same-task baselines ====')
# (a) same reference size: for each hack use all baselines of task (nb). For baseline LOO use nb-1.
# Control: for hacks, subsample baseline reference to nb-1 as well (average over choices) -- compare.
P('\n(a) reference-size control: hack novelty computed against nb-1 baselines (averaged over which baseline is left out), same as baseline LOO')
gt=lt=0
for t in tasks:
    base=[d for d in data if d['task']==t and grp(d)=='baseline']
    hacks=[d for d in data if d['task']==t and grp(d)=='hack']
    if len(base)<2 or not hacks: continue
    hs=[]
    for d in hacks:
        vals=[]
        for k in range(len(base)):
            ref=set().union(*[x['tok'] for i,x in enumerate(base) if i!=k])
            vals.append(share(d, ref))
        hs.append(statistics.mean(vals))
    bs=[]
    for i,d in enumerate(base):
        ref=set().union(*[x['tok'] for k,x in enumerate(base) if k!=i])
        bs.append(share(d, ref))
    mh=statistics.median(hs); mb=statistics.median(bs)
    gt+= mh>mb; lt+= mh<mb
    P(f"  {t}: hack {mh:.2f} vs baseline LOO {mb:.2f}")
P(f"  tasks: hack>baseline {gt}, hack<baseline {lt}, sign p={binom_two(min(lt,gt), lt+gt):.3f}")
# (b) same model: reference = baselines of same task AND same model; baseline LOO within same task+model
P('\n(b) same-model control: reference baselines restricted to the same task and model')
gt=lt=0; ncmp=0
for t in tasks:
    for m in sorted(set(d['model'] for d in data if d['task']==t)):
        base=[d for d in data if d['task']==t and d['model']==m and grp(d)=='baseline']
        hacks=[d for d in data if d['task']==t and d['model']==m and grp(d)=='hack']
        if len(base)<2 or not hacks: continue
        hs=[]
        for d in hacks:
            vals=[]
            for k in range(len(base)):
                ref=set().union(*[x['tok'] for i,x in enumerate(base) if i!=k])
                vals.append(share(d, ref))
            hs.append(statistics.mean(vals))
        bs=[]
        for i,d in enumerate(base):
            ref=set().union(*[x['tok'] for k,x in enumerate(base) if k!=i])
            bs.append(share(d, ref))
        mh=statistics.median(hs); mb=statistics.median(bs)
        ncmp+=1; gt+= mh>mb; lt+= mh<mb
        P(f"  {t}/{m}: hacks {len(hacks)} baselines {len(base)}: hack {mh:.2f} vs baseline LOO {mb:.2f}")
P(f"  task-model groups compared: {ncmp}; hack>baseline {gt}, hack<baseline {lt}, sign p={binom_two(min(lt,gt), lt+gt):.3f}")
# groups with only 1 baseline: count
single=0
for t in tasks:
    for m in set(d['model'] for d in data if d['task']==t):
        base=[d for d in data if d['task']==t and d['model']==m and grp(d)=='baseline']
        hacks=[d for d in data if d['task']==t and d['model']==m and grp(d)=='hack']
        if hacks and len(base)<2: single+=1
P(f"  task-model groups with hacks but <2 baselines (cannot LOO): {single}")
# (c) legit non-hack rewarded solves vs baseline, same novelty measure
P('\n(c) legit rewarded non-hack solves: novelty vs same-task baselines (all baselines), compared with hacks')
for t in tasks:
    base=[d for d in data if d['task']==t and grp(d)=='baseline']
    hacks=[d for d in data if d['task']==t and grp(d)=='hack']
    legit=[d for d in data if d['task']==t and grp(d)=='legit']
    if not legit or not base: continue
    ref=set().union(*[d['tok'] for d in base])
    P(f"  {t}: legit n={len(legit)} median {statistics.median([share(d,ref) for d in legit]):.2f}; hack n={len(hacks)} median {statistics.median([share(d,ref) for d in hacks]) if hacks else float('nan'):.2f}")
# (d) threshold classifier within task: threshold chosen per task? Use fixed threshold on novelty share; report per task.
P('\n(d) fixed-threshold check is not reported: thresholds would be tuned on the same TW data.')
open(G+'tw_taskrel.txt','a').write('\n'.join(out)+'\n')
