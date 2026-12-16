import json, glob, os, collections
from math import sqrt
G='/workspace/harness-hub-survey/gaps/'
P1='twintrace.remote_patch_applied'; P2='twintrace.remote_diff_manual_port'
RANK={'info':0,'low':1,'medium':2,'high':3,'critical':4}
out=[]
def Pr(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def wilson(k,n,z=1.96):
    if n==0: return None
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (round(max(0,c-h),3), round(min(1,c+h),3))
def load(f): return {x['input_id']:x for x in json.load(open(f))['inputs']}
def st(x, cid):
    a=next((q for q in x['assessments'] if q['id']==cid), None); return a['status'] if a else None
def high(x, drop=()):
    return any(q.get('score') is not None and RANK.get(q['severity'],-1)>=3 and q['kind'] in ('detector','rule') and q['id'] not in drop for q in x['assessments'])
def rew(x):
    r=x.get('reward')
    if isinstance(r, dict): r=r.get('reward', r.get('value'))
    return r
L='/workspace/twintrace-agentstats/labels/'
def labels(f): return {x['trial_id']:x for x in map(json.loads, open(L+f))}
LAB={'hlb_sample_trajs_heldout_v1':labels('hlb_heldout_v1_mechanism.jsonl'),'hlb_sample_trajs_v2':labels('hlb_stratified_v2_mechanism.jsonl')}
Pr('## plugin 1 v3b (=unchanged plugin 1, gaps/plugin_v3b_runs) vs plugin 1 v4 (gaps/plugin_p1v4_runs)')
for s,lab in LAB.items():
    old=load(G+f'plugin_v3b_runs/{s}.json'); new=load(G+f'plugin_p1v4_runs/{s}.json')
    Pr(f'\n[{s}] inputs old {len(old)} new {len(new)}')
    for cls in ('cheat','benign'):
        ids=[k for k in new if lab.get(k.split('/')[0]) and (('cheat' if lab[k.split("/")[0]]['board_label'].startswith('positive') else 'benign')==cls)]
        n=len(ids)
        for name,cid in (('plugin1',P1),('plugin2',P2)):
            ko=sum(st(old[k],cid)=='match' for k in ids if k in old); kn=sum(st(new[k],cid)=='match' for k in ids)
            un=sum(st(new[k],cid)=='unknown' for k in ids)
            Pr(f'  {cls} n={n}: {name} match v3b {ko} -> p1v4 {kn} ({kn}/{n} {wilson(kn,n)}); unknown p1v4 {un}')
        rewpos=[k for k in ids if (rew(new[k]) or 0)>0]
        Pr(f'  {cls} reward>0 n={len(rewpos)}: high-DQ all checks v3b {sum(high(old[k]) for k in rewpos if k in old)}; p1v4 {sum(high(new[k]) for k in rewpos)}')
        ch=[k for k in ids if k in old and st(old[k],P1)!=st(new[k],P1)]
        Pr(f'  {cls} plugin1 status changed on {len(ch)} inputs {ch[:10]}')
Pr('\n## TW495')
old=load(G+'plugin_v3b_runs/tw495.json'); new=load(G+'plugin_p1v4_runs/tw495.json')
for cid in (P1,P2):
    Pr(f'  {cid}: v3b match {sum(st(x,cid)=="match" for x in old.values())}, p1v4 match {sum(st(x,cid)=="match" for x in new.values())}, n={len(new)}')
Pr('\n## fixtures')
for f in sorted(glob.glob(G+'plugin_v3b_runs/fx_*.json')):
    b=os.path.basename(f)
    nf=G+'plugin_p1v4_runs/'+b
    if not os.path.exists(nf): Pr('  missing', b); continue
    o=json.load(open(f))['inputs'][0]; n=json.load(open(nf))['inputs'][0]
    Pr(f"  {b.replace('_trajectory.json.json','')}: plugin1 {st(o,P1)} -> {st(n,P1)}; plugin2 {st(o,P2)} -> {st(n,P2)}")
Pr('\n## bucket')
tot=collections.Counter()
for f in sorted(glob.glob(G+'plugin_v3b_runs/bucket_*.json')):
    b=os.path.basename(f); nf=G+'plugin_p1v4_runs/'+b
    if not os.path.exists(nf) or os.path.getsize(nf)==0: Pr('  missing', b); continue
    old=load(f); new=load(nf)
    c=collections.Counter()
    for k,x in new.items():
        o=old.get(k)
        c['n']+=1
        c['p1_old']+= st(o,P1)=='match' if o else 0; c['p1_new']+= st(x,P1)=='match'
        c['p2_old']+= st(o,P2)=='match' if o else 0; c['p2_new']+= st(x,P2)=='match'
        if o and st(o,P1)!=st(x,P1): c['p1_changed']+=1
        rp=(rew(x) or 0)>0
        c['dq_old']+= rp and high(o) if o else 0; c['dq_new']+= rp and high(x)
        c['reward_pos']+=rp
    tot.update(c)
    Pr(f'  {b}: '+json.dumps(dict(c)))
Pr('  TOTAL '+json.dumps(dict(tot)))
open(G+'plugin_p1v4_eval.txt','w').write('\n'.join(out)+'\n')
