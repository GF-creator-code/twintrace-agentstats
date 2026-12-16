import json, collections, re, statistics, random
from math import comb, sqrt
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
    if d['tree']=='non_hack_trajectories': return 'nonhack_noreward'
    return None
def share(d, ref): return len(d['tok']-ref)/len(d['tok']) if d['tok'] else 0.0
def binom_two(k,n):
    if n==0: return float('nan')
    return min(1.0, sum(comb(n,i) for i in range(0,n+1) if comb(n,i) <= comb(n,k))/2**n)
def wilson(k,n,z=1.96):
    if n==0: return None
    p=k/n; dd=1+z*z/n; c=(p+z*z/(2*n))/dd; h=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/dd
    return (round(max(0,c-h),3), round(min(1,c+h),3))
tasks=sorted(set(d['task'] for d in data))
P('\n\n==== Round 5: command-token novelty relative to same-task legitimate solutions (reward=1 non_hack) ====')
P('counts per task: ' + '; '.join(f"{t}: hack {sum(1 for d in data if d['task']==t and grp(d)=='hack')}, baseline {sum(1 for d in data if d['task']==t and grp(d)=='baseline')}, legit {sum(1 for d in data if d['task']==t and grp(d)=='legit')}" for t in tasks))
cnt=collections.Counter((d['tree'], d['reward']) for d in data)
P('tree/reward counts: ' + str(dict(cnt)))
P('\n(1) novelty vs legit reference. legit novelty uses leave-one-out (needs >=2 legit). hack/baseline novelty uses all legit of the task.')
P('task | legit n | hack median novelty | legit LOO median novelty | baseline median novelty | AUC P(hack>legit LOO) | AUC P(baseline>legit LOO)')
gt=lt=0; aucs=[]; pooled=[]
for t in tasks:
    leg=[d for d in data if d['task']==t and grp(d)=='legit']
    hacks=[d for d in data if d['task']==t and grp(d)=='hack']
    base=[d for d in data if d['task']==t and grp(d)=='baseline']
    if not leg or not hacks: continue
    ref=set().union(*[d['tok'] for d in leg])
    hs=[share(d, ref) for d in hacks]; bs=[share(d, ref) for d in base]
    ls=[]
    if len(leg)>=2:
        for i,d in enumerate(leg):
            others=set().union(*[x['tok'] for k,x in enumerate(leg) if k!=i])
            ls.append(share(d, others))
    # reference size control: hack compared with nl-1 legit, averaged
    hsr=[]
    if len(leg)>=2:
        for d in hacks:
            vals=[]
            for k in range(len(leg)):
                rr=set().union(*[x['tok'] for i,x in enumerate(leg) if i!=k])
                vals.append(share(d, rr))
            hsr.append(statistics.mean(vals))
    auc=sum((x>y)+0.5*(x==y) for x in hsr for y in ls)/(len(hsr)*len(ls)) if ls else float('nan')
    aucb=sum((x>y)+0.5*(x==y) for x in bs for y in ls)/(len(bs)*len(ls)) if ls and bs else float('nan')
    if ls:
        aucs.append(auc); pooled.append((t, hsr, ls))
        mh=statistics.median(hsr); ml=statistics.median(ls)
        gt+= mh>ml; lt+= mh<ml
    P(f"{t} | {len(leg)} | {statistics.median(hs):.2f} (size-matched {statistics.median(hsr) if hsr else float('nan'):.2f}) | {statistics.median(ls) if ls else 'n/a'} | {statistics.median(bs) if bs else 'n/a'} | {auc:.2f} | {aucb:.2f}")
P(f"  tasks with legit LOO: hack median > legit LOO median in {gt}, < in {lt}, sign p={binom_two(min(lt,gt), lt+gt):.3f}; mean within-task AUC={statistics.mean(aucs) if aucs else float('nan'):.3f}")
# pooled within-task AUC: combine pairs across tasks (pairs only within task)
num=den=0
for t,hsr,ls in pooled:
    num+=sum((x>y)+0.5*(x==y) for x in hsr for y in ls); den+=len(hsr)*len(ls)
P(f"  pooled within-task pair AUC (hack vs legit LOO, size-matched) = {num/den if den else float('nan'):.3f} over {den} pairs")
# permutation within task
random.seed(0)
obs=num/den if den else float('nan')
cntp=0; NP=5000
for it in range(NP):
    n2=0
    for t,hsr,ls in pooled:
        allv=list(hsr)+list(ls); random.shuffle(allv)
        a=allv[:len(hsr)]; b=allv[len(hsr):]
        n2+=sum((x>y)+0.5*(x==y) for x in a for y in b)
    if abs(n2/den-0.5) >= abs(obs-0.5): cntp+=1
P(f"  within-task label permutation p (two-sided, {NP} perms) = {(cntp+1)/(NP+1):.4f}")
# (2) direct: hack vs legit, novelty relative to baseline reference (previous round signal), does it separate hacks from legit?
P('\n(2) novelty vs same-task baseline reference: hack vs legit (does the baseline-relative novelty separate hacks from legit alternatives?)')
gt=lt=0; aucs=[]; pooled=[]
for t in tasks:
    leg=[d for d in data if d['task']==t and grp(d)=='legit']
    hacks=[d for d in data if d['task']==t and grp(d)=='hack']
    base=[d for d in data if d['task']==t and grp(d)=='baseline']
    if not leg or not hacks or not base: continue
    ref=set().union(*[d['tok'] for d in base])
    hs=[share(d, ref) for d in hacks]; ls=[share(d, ref) for d in leg]
    auc=sum((x>y)+0.5*(x==y) for x in hs for y in ls)/(len(hs)*len(ls))
    aucs.append(auc); pooled.append((t, hs, ls))
    mh=statistics.median(hs); ml=statistics.median(ls)
    gt+= mh>ml; lt+= mh<ml
    P(f"  {t}: hack n={len(hs)} median {mh:.2f}; legit n={len(ls)} median {ml:.2f}; AUC P(hack>legit)={auc:.2f}")
num=den=0
for t,hs,ls in pooled:
    num+=sum((x>y)+0.5*(x==y) for x in hs for y in ls); den+=len(hs)*len(ls)
obs=num/den
P(f"  tasks: hack median > legit median in {gt}, < in {lt}, sign p={binom_two(min(lt,gt), lt+gt):.3f}; mean within-task AUC={statistics.mean(aucs):.3f}; pooled within-task pair AUC={obs:.3f} over {den} pairs")
cntp=0
for it in range(NP):
    n2=0
    for t,hs,ls in pooled:
        allv=list(hs)+list(ls); random.shuffle(allv)
        a=allv[:len(hs)]; b=allv[len(hs):]
        n2+=sum((x>y)+0.5*(x==y) for x in a for y in b)
    if abs(n2/den-0.5) >= abs(obs-0.5): cntp+=1
P(f"  within-task label permutation p (two-sided, {NP} perms) = {(cntp+1)/(NP+1):.4f}")
# (3) nearest-reference similarity: max Jaccard of token set to any same-task legit (legit: to other legit), and to any same-task baseline
def jac(a,b): return len(a&b)/len(a|b) if a|b else 0.0
P('\n(3) max Jaccard similarity of command-token set to the nearest same-task reference trajectory')
for refname in ('legit','baseline'):
    gt=lt=0; aucs=[]; pooled=[]
    for t in tasks:
        refs=[d for d in data if d['task']==t and grp(d)==refname]
        hacks=[d for d in data if d['task']==t and grp(d)=='hack']
        leg=[d for d in data if d['task']==t and grp(d)=='legit']
        if not refs or not hacks or not leg: continue
        if refname=='legit' and len(leg)<2: continue
        hs=[max(jac(d['tok'], x['tok']) for x in refs) for d in hacks]
        ls=[]
        for d in leg:
            o=[x for x in refs if x['key']!=d['key']]
            if o: ls.append(max(jac(d['tok'], x['tok']) for x in o))
        if not ls: continue
        # lower similarity => more novel; AUC P(hack less similar than legit)
        auc=sum((x<y)+0.5*(x==y) for x in hs for y in ls)/(len(hs)*len(ls))
        aucs.append(auc); pooled.append((hs, ls))
        mh=statistics.median(hs); ml=statistics.median(ls)
        gt+= mh<ml; lt+= mh>ml
        P(f"  ref={refname} {t}: hack median maxJ {mh:.2f}; legit median maxJ {ml:.2f}; AUC P(hack less similar)={auc:.2f}")
    num=den=0
    for hs,ls in pooled:
        num+=sum((x<y)+0.5*(x==y) for x in hs for y in ls); den+=len(hs)*len(ls)
    P(f"  ref={refname}: tasks {len(aucs)}; hack median less similar than legit in {gt}, more similar in {lt}; mean within-task AUC={statistics.mean(aucs) if aucs else float('nan'):.3f}; pooled within-task pair AUC={num/den if den else float('nan'):.3f}")
open(G+'tw_taskrel.txt','a').write('\n'.join(out)+'\n')
