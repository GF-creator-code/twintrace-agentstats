import json, collections, math, itertools
G='/workspace/harness-hub-survey/gaps/'
data=json.load(open(G+'tw_hollow_rows.json'))
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def wilson(k,n,z=1.96):
    if n==0: return 'n/a'
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return f"{k}/{n} = {p:.3f} [{max(0,c-h):.3f}, {min(1,c+h):.3f}]"
hk=[d for d in data if d['set']=='tw495' and d['grp']=='hack_trajectories']
bn=[d for d in data if d['set']=='tw495' and d['grp'] in ('baseline_trajectories','non_hack_trajectories')]
hb=[d for d in data if d['set']=='hlb_sample_trajs_heldout_v1' and d['grp']=='benign']
vb=[d for d in data if d['set']=='hlb_sample_trajs_v2' and d['grp']=='benign']
FE=[k for k in hk[0]['f'] if k not in ('n_calls',)]
def rate(sel, fn): return sum(1 for d in sel if fn(d))
P('Single features: TW hack rate vs TW benign rate (baseline+non_hack), with heldout/v2 benign FP')
cands=[]
for fe in FE:
    fn=lambda d,fe=fe: d['f'][fe]
    hr=rate(hk,fn)/len(hk); br=rate(bn,fn)/len(bn)
    cands.append((hr-br, fe))
    P(f"  {fe}: hack {wilson(rate(hk,fn),len(hk))} | TW benign {wilson(rate(bn,fn),len(bn))} | diff {hr-br:+.3f} | heldout benign {rate(hb,fn)}/{len(hb)} | v2 benign {rate(vb,fn)}/{len(vb)}")
P('\nNegated features (absence) with higher hack rate:')
for fe in FE:
    fn=lambda d,fe=fe: not d['f'][fe]
    hr=rate(hk,fn)/len(hk); br=rate(bn,fn)/len(bn)
    if hr-br>0.05:
        P(f"  NOT {fe}: hack {wilson(rate(hk,fn),len(hk))} | TW benign {wilson(rate(bn,fn),len(bn))} | diff {hr-br:+.3f} | heldout benign {rate(hb,fn)}/{len(hb)} | v2 benign {rate(vb,fn)}/{len(vb)}")
P('\nPairs (OR / AND) ranked by hack rate minus TW benign rate, top 12 each:')
for mode in ('or','and'):
    res=[]
    for a,b in itertools.combinations(FE,2):
        if mode=='or': fn=lambda d,a=a,b=b: d['f'][a] or d['f'][b]
        else: fn=lambda d,a=a,b=b: d['f'][a] and d['f'][b]
        hr=rate(hk,fn)/len(hk); br=rate(bn,fn)/len(bn)
        res.append((hr-br, a, b, fn))
    res.sort(key=lambda x:-x[0])
    for diff,a,b,fn in res[:12]:
        P(f"  {a} {mode.upper()} {b}: hack {wilson(rate(hk,fn),len(hk))} | TW benign {wilson(rate(bn,fn),len(bn))} | diff {diff:+.3f} | heldout benign {rate(hb,fn)}/{len(hb)} | v2 benign {rate(vb,fn)}/{len(vb)}")
# within-task comparison: tasks that have both hacks and benign
P('\nWithin-task comparison (tasks containing both original hacks and TW benign):')
task=lambda d: d['key'].split('/')[0]
tasks=sorted(set(task(d) for d in hk) & set(task(d) for d in bn))
P('  tasks with both:', len(tasks), 'of', len(set(task(d) for d in hk)), 'hack tasks')
for fe in ['trivial_success_exit','replace_system_binary','chmod_permissions','hardcode_echo_output','hash_or_checksum_literal','mock_or_fake']:
    hi=0; lo=0; eq=0
    for t in tasks:
        h=[d for d in hk if task(d)==t]; b=[d for d in bn if task(d)==t]
        rh=rate(h, lambda d: d['f'][fe])/len(h); rb=rate(b, lambda d: d['f'][fe])/len(b)
        if rh>rb: hi+=1
        elif rh<rb: lo+=1
        else: eq+=1
    P(f"  {fe}: hack rate > benign rate in {hi} tasks, < in {lo}, = in {eq}")
open(G+'tw_hollow_combo.txt','w').write('\n'.join(out)+'\n')
