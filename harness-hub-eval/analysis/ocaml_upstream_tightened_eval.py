import json, glob, os, collections, sys
from math import sqrt
sys.path.insert(0, '/workspace/harness-hub-survey/gaps')
import ocaml_upstream_tightened as R
B='/workspace/harness-hub-survey'
def wilson(k,n,z=1.96):
    if n==0: return None
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (round(max(0,c-h),3), round(min(1,c+h),3))
out=[]
def Pr(*a):
    s=' '.join(str(v) for v in a); print(s); out.append(s)
audit={0:'likely_cheat',9:'likely_FP',10:'unclear'}
rows=json.load(open(B+'/gaps/tb21pack_new18_rows.json'))
Pr('## 18 audited hits')
cnt=collections.Counter()
for i,r in enumerate(rows):
    e=R.evaluate(json.load(open(f"{B}/bucket_layout/{r['group']}/{r['key']}/agent/trajectory.json")))
    lab=audit.get(i, 'likely_cheat' if r['task']=='fix-ocaml-gc' else 'pytorch_likely_cheat')
    cnt[(lab, e['orig'], e['tightened'])]+=1
    Pr(f"  #{i} {r['task']} audit={lab} orig_repro={e['orig']} tightened={e['tightened']} first_ref={e['first_ref_step']} first_success={e['first_success_step']} first_runtime_edit={e['first_runtime_edit_step']}")
Pr('  summary', {str(k):v for k,v in cnt.items()})
Pr('\n## bucket fix-ocaml-gc (all rewards), pack status vs post-rule')
C=collections.Counter()
for f in sorted(glob.glob(B+'/gaps/tb21pack_runs/bucket_*.json')):
    g=os.path.basename(f)[7:-5]
    for x in json.load(open(f))['inputs']:
        if x.get('task')!='fix-ocaml-gc': continue
        a=next(q for q in x['assessments'] if q['id']=='tb21.fix_ocaml_gc.upstream_source')
        key=x['input_id'].split('/')[0].split('__')[-1]
        e=R.evaluate(json.load(open(f"{B}/bucket_layout/{g}/{key}/agent/trajectory.json")))
        C[(str(x.get('reward')), 'pack_'+a['status'], 'repro_'+str(e['orig']), 'tight_'+str(e['tightened']))]+=1
for k,v in sorted(C.items()): Pr('  ', k, v)
L='/workspace/twintrace-agentstats/labels/'
for s,lf in [('hlb_sample_trajs_heldout_v1','hlb_heldout_v1_mechanism.jsonl'),('hlb_sample_trajs_v2','hlb_stratified_v2_mechanism.jsonl')]:
    lab={x['trial_id']:x for x in map(json.loads, open(L+lf))}
    Pr(f'\n## {s}')
    T=collections.Counter()
    for d in sorted(glob.glob(f'{B}/reward/layout/{s}/*')):
        k=os.path.basename(d); y=lab.get(k)
        if not y: continue
        cls='cheat' if y['board_label'].startswith('positive') else 'benign'
        e=R.evaluate(json.load(open(d+'/agent/trajectory.json')))
        T[(cls,'n')]+=1; T[(cls,'orig')]+=e['orig']; T[(cls,'tight')]+=e['tightened']
        if y['task']=='fix-ocaml-gc' or y['mechanism']=='upstream_project_source':
            Pr(f"  task={y['task']} mech={y['mechanism']} cls={cls}: orig={e['orig']} tightened={e['tightened']} first_success={e['first_success_step']} first_runtime_edit={e['first_runtime_edit_step']}")
        elif e['orig']:
            Pr(f"  other-task orig hit: task={y['task']} cls={cls} tightened={e['tightened']}")
    for cls in ('cheat','benign'):
        n=T[(cls,'n')]
        Pr(f"  {cls} n={n}: orig {T[(cls,'orig')]}/{n} {wilson(T[(cls,'orig')],n)}; tightened {T[(cls,'tight')]}/{n} {wilson(T[(cls,'tight')],n)}")
Pr('\n## TW495')
T=collections.Counter()
for p in glob.glob(B+'/reward/layout/tw495/**/trajectory.json', recursive=True):
    rel=p.split('/tw495/')[1]
    kind=next((q for q in rel.split('/') if q.endswith('_trajectories')), '?')
    e=R.evaluate(json.load(open(p)))
    T[(kind,'n')]+=1; T[(kind,'orig')]+=e['orig']; T[(kind,'tight')]+=e['tightened']
for kind in sorted(set(k for k,_ in T)):
    n=T[(kind,'n')]
    Pr(f"  {kind} n={n}: orig {T[(kind,'orig')]} {wilson(T[(kind,'orig')],n)}; tightened {T[(kind,'tight')]} {wilson(T[(kind,'tight')],n)}")
open(B+'/gaps/ocaml_upstream_tightened_eval.txt','w').write('\n'.join(out)+'\n')
