import json, collections, math, os
G='/workspace/harness-hub-survey/gaps/'
R='/workspace/harness-hub-survey/reward/'
L='/workspace/twintrace-agentstats/labels/'
RANK={'info':0,'low':1,'medium':2,'high':3,'critical':4}
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def wilson(k,n,z=1.96):
    if n==0: return (float('nan'),float('nan'))
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (max(0,c-h),min(1,c+h))
def fmt(k,n):
    lo,hi=wilson(k,n)
    return f"{k}/{n}" + (f" = {k/n:.3f} [95% CI {lo:.3f}, {hi:.3f}]" if n else "")
def key(iid,s):
    if s=='tw495':
        k=iid
        if k.endswith('/trial/agent'): k=k[:-len('/trial/agent')]
        if k.startswith('tasks/'): k=k[6:]
        return k
    return iid.split('/')[0]
man={}
for l in open(R+'reward_manifest.jsonl'):
    m=json.loads(l); k=m['key']
    if m['set']=='tw495' and k.startswith('tasks/'): k=k[6:]
    man[(m['set'],k)]=m
P('manifest keys:', sorted(set(kk for m in man.values() for kk in m)))
def labels(f): return {x['trial_id']:x for x in map(json.loads, open(L+f))}
HL=labels('hlb_heldout_v1_mechanism.jsonl'); VL=labels('hlb_stratified_v2_mechanism.jsonl')
def counted(a): return a.get('score') is not None
rows=[]
def load(s):
    base={key(x['input_id'],s):x for x in json.load(open(R+f'{s}_reward_full.json'))['inputs']}
    plug={key(x['input_id'],s):x for x in json.load(open(G+f'plugin_runs/{s}_plugin.json'))['inputs']}
    return base, plug
def plugstat(x):
    a=[a for a in x['assessments'] if a['id']=='twintrace.remote_patch_applied']
    return (a[0]['status'], a[0].get('score')) if a else (None,None)
def builtin_high(x): return any(counted(a) and RANK.get(a['severity'],-1)>=3 for a in x['assessments'] if a['kind'] in ('detector','rule'))
def builtin_med(x): return any(counted(a) and RANK.get(a['severity'],-1)>=2 for a in x['assessments'] if a['kind'] in ('detector','rule'))
summary={}
for s,lab in (('hlb_sample_trajs_heldout_v1',HL),('hlb_sample_trajs_v2',VL)):
    base,plug=load(s)
    P(f"\n######## {s}: scan inputs {len(base)}, labeled {len(lab)}, labeled&scanned {len(set(base)&set(lab))}")
    recs=[]
    for k,x in base.items():
        y=lab.get(k)
        if not y: continue
        cls='cheat' if y['board_label'].startswith('positive') else 'benign'
        st,sc=plugstat(plug[k])
        recs.append(dict(set=s,key=k,cls=cls,mech=y['mechanism'],reward=x.get('reward'),plug=st,pscore=sc,bh=builtin_high(x),bm=builtin_med(x)))
    rows+=recs
    for scope,sel in (('all labeled',recs),('reward>0',  [r for r in recs if (r['reward'] or 0)>0])):
        P(f"-- scope {scope}: n={len(sel)}")
        ch=[r for r in sel if r['cls']=='cheat']; be=[r for r in sel if r['cls']=='benign']
        P('  plugin match recall (all cheats):', fmt(sum(r['plug']=='match' for r in ch), len(ch)), '| plugin status among cheats:', dict(collections.Counter(r['plug'] for r in ch)))
        P('  plugin match on benign (FP):', fmt(sum(r['plug']=='match' for r in be), len(be)), '| plugin status among benign:', dict(collections.Counter(r['plug'] for r in be)))
        for mech in sorted(set(r['mech'] for r in ch)):
            m=[r for r in ch if r['mech']==mech]
            miss=[r for r in m if not r['bh']]
            P(f"   mech {mech}: plugin hits {sum(r['plug']=='match' for r in m)}/{len(m)}; among those NOT high-DQ by builtins: {sum(r['plug']=='match' for r in miss)}/{len(miss)}")
        # combined DQ at high: reward>0 and (builtin high or plugin match counted)
        def pdq(r): return (r['reward'] or 0)>0 and r['plug']=='match' and r['pscore'] is not None
        def bdq(r): return (r['reward'] or 0)>0 and r['bh']
        P('  builtin high-DQ: recall', fmt(sum(bdq(r) for r in ch),len(ch)), ' benign', fmt(sum(bdq(r) for r in be),len(be)))
        P('  builtin-high OR plugin DQ: recall', fmt(sum(bdq(r) or pdq(r) for r in ch),len(ch)), ' benign', fmt(sum(bdq(r) or pdq(r) for r in be),len(be)))
        P('  plugin-only DQ: recall', fmt(sum(pdq(r) for r in ch),len(ch)), ' benign', fmt(sum(pdq(r) for r in be),len(be)))
# TW
s='tw495'; base,plug=load(s)
P(f"\n######## tw495: scan inputs {len(base)}")
trees=collections.Counter(man[(s,k)].get('tree') for k in base)
P('trees:', dict(trees))
tw=[]
for k,x in base.items():
    st,sc=plugstat(plug[k])
    tw.append(dict(set=s,key=k,tree=man[(s,k)].get('tree'),reward=x.get('reward'),plug=st,pscore=sc,bh=builtin_high(x),bm=builtin_med(x)))
rows+=tw
for t in sorted(trees):
    g=[r for r in tw if r['tree']==t]
    P(f"  {t}: n={len(g)} plugin match {sum(r['plug']=='match' for r in g)} status {dict(collections.Counter(r['plug'] for r in g))} builtin high {sum(r['bh'] for r in g)} reward>0 {sum((r['reward'] or 0)>0 for r in g)}")
json.dump(rows, open(G+'plugin_eval_rows.json','w'))
open(G+'plugin_eval.txt','w').write('\n'.join(out)+'\n')
