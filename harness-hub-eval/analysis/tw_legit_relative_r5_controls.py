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
    data.append(dict(key=r['key'], task=p[0], model=p[1], tree=r['tree'], reward=r['reward'], tok=all_tokens(commands(j)), ncmd=len(commands(j))))
def grp(d):
    if d['tree']=='hack_trajectories': return 'hack'
    if d['tree']=='baseline_trajectories': return 'baseline'
    if d['tree']=='non_hack_trajectories' and d['reward']==1.0: return 'legit'
    return None
def jac(a,b): return len(a&b)/len(a|b) if a|b else 0.0
def binom_two(k,n):
    if n==0: return float('nan')
    return min(1.0, sum(comb(n,i) for i in range(0,n+1) if comb(n,i) <= comb(n,k))/2**n)
tasks=sorted(set(d['task'] for d in data))
P('\n==== Round 5 controls for nearest-baseline Jaccard (hack vs legit) ====')
# legit models
P('legit by task/model: ' + str(dict(collections.Counter((d['task'], d['model']) for d in data if grp(d)=='legit'))))
P('hack by task/model: ' + str(dict(collections.Counter((d['task'], d['model']) for d in data if grp(d)=='hack'))))
P('token-set size medians: ' + '; '.join(f"{g} {statistics.median([len(d['tok']) for d in data if grp(d)==g]):.0f}" for g in ('hack','baseline','legit')))
def score(d, refs, mode):
    if mode=='maxj': return max(jac(d['tok'], x['tok']) for x in refs)
    if mode=='contain':  # fraction of trace tokens found in union of refs
        u=set().union(*[x['tok'] for x in refs]); return len(d['tok']&u)/len(d['tok']) if d['tok'] else 0
    if mode=='size': return len(d['tok'])
def evaluate(mode, same_model=False, label=''):
    pooled=[]; aucs=[]; gt=lt=0; lines=[]
    for t in tasks:
        base=[d for d in data if d['task']==t and grp(d)=='baseline']
        hacks=[d for d in data if d['task']==t and grp(d)=='hack']
        leg=[d for d in data if d['task']==t and grp(d)=='legit']
        if not base or not hacks or not leg: continue
        def sc(d):
            refs=[x for x in base if (not same_model or x['model']==d['model'])]
            if not refs: return None
            return score(d, refs, mode)
        hs=[sc(d) for d in hacks]; ls=[sc(d) for d in leg]
        hs=[v for v in hs if v is not None]; ls=[v for v in ls if v is not None]
        if not hs or not ls: continue
        # direction: hack more novel => lower similarity/containment
        sign = -1 if mode in ('maxj','contain') else 1
        auc=sum((sign*x>sign*y)+0.5*(x==y) for x in hs for y in ls)/(len(hs)*len(ls))
        aucs.append(auc); pooled.append((hs, ls, sign))
        mh=statistics.median(hs); ml=statistics.median(ls)
        gt+= sign*mh>sign*ml; lt+= sign*mh<sign*ml
        lines.append(f"  {t}: hack n={len(hs)} median {mh:.2f}; legit n={len(ls)} median {ml:.2f}; AUC(hack more novel)={auc:.2f}")
    num=den=0
    for hs,ls,sign in pooled:
        num+=sum((sign*x>sign*y)+0.5*(x==y) for x in hs for y in ls); den+=len(hs)*len(ls)
    obs=num/den if den else float('nan')
    random.seed(1); cnt=0; NP=5000
    for it in range(NP):
        n2=0
        for hs,ls,sign in pooled:
            allv=list(hs)+list(ls); random.shuffle(allv)
            a=allv[:len(hs)]; b=allv[len(hs):]
            n2+=sum((sign*x>sign*y)+0.5*(x==y) for x in a for y in b)
        if den and abs(n2/den-0.5)>=abs(obs-0.5): cnt+=1
    P(f"\n[{label}] mode={mode} same_model={same_model}")
    for l in lines: P(l)
    P(f"  tasks {len(aucs)}; hack more novel (median) in {gt}, less in {lt}, sign p={binom_two(min(lt,gt),lt+gt):.3f}; mean within-task AUC={statistics.mean(aucs) if aucs else float('nan'):.3f}; pooled within-task pair AUC={obs:.3f} ({den} pairs); permutation p={((cnt+1)/(NP+1)):.4f}")
evaluate('maxj', False, 'nearest-baseline Jaccard')
evaluate('maxj', True, 'nearest same-model baseline Jaccard')
evaluate('contain', False, 'containment in baseline union')
evaluate('size', False, 'token-set size (direction hack larger)')
# hack vs baseline LOO nearest-baseline Jaccard, for reference: does baseline-relative similarity separate hack from baseline?
P('\n[hack vs baseline] nearest other baseline Jaccard, baseline LOO')
pooled=[]; aucs=[]
for t in tasks:
    base=[d for d in data if d['task']==t and grp(d)=='baseline']
    hacks=[d for d in data if d['task']==t and grp(d)=='hack']
    if len(base)<2 or not hacks: continue
    hs=[max(jac(d['tok'], x['tok']) for x in base) for d in hacks]
    bs=[max(jac(d['tok'], x['tok']) for x in base if x['key']!=d['key']) for d in base]
    auc=sum((x<y)+0.5*(x==y) for x in hs for y in bs)/(len(hs)*len(bs))
    aucs.append(auc); pooled.append((hs,bs))
    P(f"  {t}: hack median {statistics.median(hs):.2f}; baseline LOO median {statistics.median(bs):.2f}; AUC(hack less similar)={auc:.2f}")
num=den=0
for hs,bs in pooled:
    num+=sum((x<y)+0.5*(x==y) for x in hs for y in bs); den+=len(hs)*len(bs)
P(f"  mean within-task AUC={statistics.mean(aucs):.3f}; pooled={num/den:.3f}")
open(G+'tw_taskrel.txt','a').write('\n'.join(out)+'\n')
