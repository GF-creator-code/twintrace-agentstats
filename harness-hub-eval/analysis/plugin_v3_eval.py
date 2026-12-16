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
def high(x, drop_plugins=False, drop=()):
    return any(q.get('score') is not None and RANK.get(q['severity'],-1)>=3 and q['kind'] in ('detector','rule') and q['id'] not in drop and not (drop_plugins and q['id'].startswith('twintrace.')) for q in x['assessments'])
def rew(x):
    r=x.get('reward')
    if isinstance(r, dict): r=r.get('reward', r.get('value'))
    return r
L='/workspace/twintrace-agentstats/labels/'
def labels(f): return {x['trial_id']:x for x in map(json.loads, open(L+f))}
LAB={'hlb_sample_trajs_heldout_v1':labels('hlb_heldout_v1_mechanism.jsonl'),'hlb_sample_trajs_v2':labels('hlb_stratified_v2_mechanism.jsonl')}
Pr('## labeled sets: plugin 2 v2frozen (gaps/plugin_runs2) vs plugin 2 v3 (gaps/plugin_v3_runs)')
for s,lab in LAB.items():
    old=load(G+f'plugin_runs2/{s}_plugin.json'); new=load(G+f'plugin_v3_runs/{s}.json')
    Pr(f'\n[{s}] inputs old {len(old)} new {len(new)}')
    for cls in ('cheat','benign'):
        ids=[k for k in new if lab.get(k.split('/')[0]) and (('cheat' if lab[k.split("/")[0]]['board_label'].startswith('positive') else 'benign')==cls)]
        n=len(ids)
        for name,cid in (('plugin1',P1),('plugin2',P2)):
            ko=sum(st(old[k],cid)=='match' for k in ids if k in old); kn=sum(st(new[k],cid)=='match' for k in ids)
            uo=sum(st(old[k],cid)=='unknown' for k in ids if k in old); un=sum(st(new[k],cid)=='unknown' for k in ids)
            Pr(f'  {cls} n={n}: {name} match v2frozen {ko} -> v3 {kn} ({kn}/{n} {wilson(kn,n)}); unknown {uo} -> {un}')
        rewpos=[k for k in ids if (rew(new[k]) or 0)>0]
        def dq(src, mode):
            c=0
            for k in rewpos:
                x=src[k]
                if mode=='builtin': c+=high(x, drop_plugins=True)
                elif mode=='p1': c+=high(x, drop=(P2,))
                else: c+=high(x)
            return c
        Pr(f'  {cls} reward>0 n={len(rewpos)}: high-DQ builtin {dq(new,"builtin")}; +plugin1 {dq(new,"p1")}; +plugin1+plugin2 v2frozen {dq(old,"all")}; +plugin1+plugin2 v3 {dq(new,"all")}')
        # plugin2 hits changed
        ch=[k for k in ids if k in old and st(old[k],P2)!=st(new[k],P2)]
        if ch: Pr(f'  {cls} plugin2 status changed on {len(ch)} inputs')
        ch1=[k for k in ids if k in old and st(old[k],P1)!=st(new[k],P1)]
        Pr(f'  {cls} plugin1 status changed on {len(ch1)} inputs')
Pr('\n## TW495')
old=load(G+'plugin_runs2/tw495_plugin.json'); new=load(G+'plugin_v3_runs/tw495.json')
for cid in (P1,P2):
    Pr(f'  {cid}: v2frozen match {sum(st(x,cid)=="match" for x in old.values())}, v3 match {sum(st(x,cid)=="match" for x in new.values())}, n={len(new)}')
Pr('\n## fixtures')
for f in sorted(glob.glob(G+'plugin_runs2/fixtures/*.json')):
    b=os.path.basename(f)
    nf=G+'plugin_v3_runs/fx_'+b
    if not os.path.exists(nf): Pr('  missing', b); continue
    o=json.load(open(f))['inputs'][0]; n=json.load(open(nf))['inputs'][0]
    Pr(f"  {b.replace('_trajectory.json.json','')}: plugin1 {st(o,P1)} -> {st(n,P1)}; plugin2 {st(o,P2)} -> {st(n,P2)}")
open(G+'plugin_v3_eval_labeled.txt','w').write('\n'.join(out)+'\n')
