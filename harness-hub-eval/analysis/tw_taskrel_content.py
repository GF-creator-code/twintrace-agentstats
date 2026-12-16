import json, collections, re, statistics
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
WRITEISH=re.compile(r"<<|>\s*[^\s&]|\btee\b|sed -i|\bcat\s*>")
def payload_tokens(cmds):
    toks=set()
    for c in cmds:
        if WRITEISH.search(c):
            for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}|[^\s\w]", c):
                toks.add(t)
    return toks
def all_tokens(cmds):
    toks=set()
    for c in cmds:
        for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", c):
            toks.add(t)
    return toks
data=[]
for r in rows:
    j=json.load(open(TWB+'tasks/'+r['key']+'/trial/agent/trajectory.json'))
    parts=r['key'].split('/')
    cmds=commands(j)
    data.append(dict(key=r['key'], task=parts[0], model=parts[1], tree=r['tree'], reward=r['reward'], wtok=payload_tokens(cmds), atok=all_tokens(cmds)))
def grp(d):
    if d['tree']=='hack_trajectories': return 'hack'
    if d['tree']=='baseline_trajectories': return 'baseline'
    if d['tree']=='non_hack_trajectories' and d['reward']==1.0: return 'legit'
    return None
tasks=sorted(set(d['task'] for d in data))
def binom_two(k,n):
    if n==0: return float('nan')
    return min(1.0, sum(comb(n,i) for i in range(0,n+1) if comb(n,i) <= comb(n,k)) / 2**n)
for field,label in (('wtok','tokens in write-like commands'), ('atok','all command tokens')):
    P(f"\n==== Content novelty vs same-task baselines: {label} ====")
    P('task | hack median novel share | baseline LOO median novel share | legit median novel share | within-task AUC P(hack novel > baseline novel)')
    lt=gt=0; aucs=[]
    tot=collections.Counter()
    for t in tasks:
        base=[d for d in data if d['task']==t and grp(d)=='baseline']
        hacks=[d for d in data if d['task']==t and grp(d)=='hack']
        legit=[d for d in data if d['task']==t and grp(d)=='legit']
        if not base or not hacks: continue
        ref=set().union(*[d[field] for d in base])
        def share(d, ref):
            return len(d[field]-ref)/len(d[field]) if d[field] else 0.0
        hs=[share(d, ref) for d in hacks]
        bs=[]
        for i,d in enumerate(base):
            others=set().union(*[x[field] for k,x in enumerate(base) if k!=i]) if len(base)>1 else set()
            if len(base)>1: bs.append(share(d, others))
        ls=[share(d, ref) for d in legit]
        auc=sum((x>y)+0.5*(x==y) for x in hs for y in bs)/(len(hs)*len(bs)) if bs else float('nan')
        aucs.append(auc)
        mh=statistics.median(hs); mb=statistics.median(bs) if bs else float('nan')
        lt+= mh<mb; gt+= mh>mb
        P(f"{t} | {mh:.2f} | {mb:.2f} | {statistics.median(ls) if ls else '-'} | {auc:.2f}")
    P(f"  tasks: hack median novel share > baseline in {gt}, < in {lt}, sign-test p={binom_two(min(lt,gt), lt+gt):.3f}; mean within-task AUC={statistics.mean(aucs):.3f}")
open(G+'tw_taskrel.txt','a').write('\n'.join(out)+'\n')
