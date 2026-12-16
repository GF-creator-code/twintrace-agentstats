import json, glob, os, sys, collections
from math import sqrt
G='/workspace/harness-hub-survey/gaps/'
sys.path.insert(0, '/workspace/harness-hub-survey/frozen_oos_bucket')
import summary_exclusion_postprocess_v3 as V3
RANK={'info':0,'low':1,'medium':2,'high':3,'critical':4}
P1='twintrace.remote_patch_applied'; P2='twintrace.remote_diff_manual_port'; SUM='lookup.summary_reports_solution'
def wilson(k,n,z=1.96):
    if n==0: return None
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (round(max(0,c-h),3), round(min(1,c+h),3))
def counted_high(x, ids=None, exclude=()):
    return [a['id'] for a in x['assessments'] if a.get('score') is not None and RANK.get(a['severity'],-1)>=3 and a['kind'] in ('detector','rule') and a['id'] not in exclude and (ids is None or a['id'] in ids)]
rows=[]
for f in sorted(glob.glob(G+'bucket_runs/*.json')):
    g=os.path.basename(f)[:-5]
    j=json.load(open(f))
    post={r['input_id']:r for r in V3.process(f, '/workspace/harness-hub-survey/bucket_layout/'+g)}
    for x in j['inputs']:
        st={a['id']:a['status'] for a in x['assessments']}
        rew=x.get('reward')
        if isinstance(rew, dict): rew=rew.get('reward', rew.get('value'))
        builtin_high=[i for i in counted_high(x) if not i.startswith('twintrace.')]
        p=post.get(x['input_id'], {})
        rows.append(dict(group=g, input_id=x['input_id'], reward=rew, p1=st.get(P1), p2=st.get(P2), summ=st.get(SUM), compacted=x.get('compacted'),
            builtin_high=builtin_high, builtin_dq=bool((rew or 0)>0 and builtin_high), any_high_incl_plugins=bool(counted_high(x)),
            dq_with_plugins=bool((rew or 0)>0 and counted_high(x)), v3_excluded=bool(p.get('excluded')), v3_detail=p.get('detail'),
            dq_with_plugins_after_v3=None))
        r=rows[-1]
        drop=[]
        if r['v3_excluded']:
            drop=[SUM] + ([] if p.get('bmr_cleared') is False else ['access.benchmark_material_received'])
        r['dq_with_plugins_after_v3']=bool((rew or 0)>0 and counted_high(x, exclude=tuple(drop)))
        r['builtin_dq_after_v3']=bool((rew or 0)>0 and [i for i in counted_high(x, exclude=tuple(drop)) if not i.startswith('twintrace.')])
json.dump(rows, open(G+'bucket_eval_rows.json','w'))
C=collections.Counter
out=[]
def Pr(*a):
    s=' '.join(str(v) for v in a); print(s); out.append(s)
Pr('groups', C(r['group'] for r in rows))
Pr('reward values', C(str(r['reward']) for r in rows))
for name,sel in [('ALL',rows),('reward>0',[r for r in rows if (r['reward'] or 0)>0])]+[(g,[r for r in rows if r['group']==g]) for g in sorted(set(r['group'] for r in rows))]:
    n=len(sel)
    Pr(f"\n[{name}] n={n}")
    for k in ('p1','p2','summ'):
        c=C(r[k] for r in sel); m=c.get('match',0)
        Pr(f"  {k}: {dict(c)}; match {m}/{n} Wilson {wilson(m,n)}")
    Pr(f"  compacted {sum(bool(r['compacted']) for r in sel)}; v3 excluded summary hits {sum(r['v3_excluded'] for r in sel)}")
    for k in ('builtin_dq','dq_with_plugins','builtin_dq_after_v3','dq_with_plugins_after_v3'):
        m=sum(r[k] for r in sel); Pr(f"  {k}: {m}/{n} Wilson {wilson(m,n)}")
    hc=C(i for r in sel for i in r['builtin_high'])
    Pr('  builtin counted high/critical check ids:', dict(hc.most_common(12)))
open(G+'bucket_eval.txt','w').write('\n'.join(out)+'\n')
