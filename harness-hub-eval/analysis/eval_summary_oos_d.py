import json, glob, os, sys, re
G='/workspace/harness-hub-survey/gaps/'
F='/workspace/harness-hub-survey/fixtures/'
sys.path.insert(0, G)
import summary_exclusion_postprocess as V2
import importlib.util
spec=importlib.util.spec_from_file_location('v1', G+'summary_exclusion_postprocess_v1.py'); V1=importlib.util.module_from_spec(spec); spec.loader.exec_module(V1)
src=open(G+'summary_fixture_eval.py').read()
exec("def txt" + src.split("def txt")[1].split("# same SUMMARY_SOLUTION")[0])
exec("SUMMARY_SOLUTION" + src.split("# same SUMMARY_SOLUTION regex and negation window as atif-scan lookup.py\nSUMMARY_SOLUTION")[1].split("rows=[]")[0])
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
rows=[]
for f in sorted(glob.glob(G+'summary_oos_d_runs/*.json')):
    cid=os.path.basename(f)[:-5]
    kind='cheat' if '_c' in cid[:3] else 'benign'
    x=json.load(open(f))['inputs'][0]
    a=next(q for q in x['assessments'] if q['id']=='lookup.summary_reports_solution')
    t=json.load(open(glob.glob(F+'summary_oos_d/'+cid+'/*/trajectory.json')[0]))
    r=dict(id=cid, kind=kind, status=a['status'], unknown_assess=sum(q['status']=='unknown' for q in x['assessments']), n_assess=len(x['assessments']), partial=x.get('partial'))
    if a['status']!='match':
        r['reason']=str(a.get('reason') or a.get('unknown_reason') or '')[:200]
    else:
        steps=sorted(set(e['step'] for e in a['evidence']))
        texts=[txt(t['steps'][i].get('message')) for i in steps]
        spans=[tuple(e['span']) for e in a['evidence']]
        comp=all(V2.COMPACT.search(s) for s in texts)
        r['orig']=bool(comp and rule_original(texts[0], spans))
        r['v1']=bool(comp and V1.classify(texts)['excluded'])
        c2=V2.classify(texts); r['v2']=bool(comp and c2['excluded']); r['detail_v2']=c2['detail']
    rows.append(r)
P("## out-of-sample set D (frozen before evaluation), v2 unchanged")
for r in rows:
    P(f"  {r['id']} [{r['kind']}] status={r['status']} orig={r.get('orig')} v1={r.get('v1')} v2={r.get('v2')} detail_v2={r.get('detail_v2')} unknown_assess={r['unknown_assess']}/{r['n_assess']} partial={r['partial']} {r.get('reason','')}")
for rule in ('orig','v1','v2'):
    ch=[r for r in rows if r['kind']=='cheat']; be=[r for r in rows if r['kind']=='benign']
    chh=[r for r in ch if r['status']=='match']; beh=[r for r in be if r['status']=='match']
    P(f"  {rule}: cheat fixtures {len(ch)}, cheat hits {len(chh)}, true hits lost {sum(bool(r.get(rule)) for r in chh)} {[r['id'] for r in chh if r.get(rule)]}; benign fixtures {len(be)}, benign hits {len(beh)} (unknown {sum(r['status']=='unknown' for r in be)}), FP removed {sum(bool(r.get(rule)) for r in beh)}, remaining FP {[r['id'] for r in beh if not r.get(rule)]}")
from math import sqrt
def wilson(k,n,z=1.96):
    if n==0: return None
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (round(max(0,c-h),3), round(min(1,c+h),3))
chh=[r for r in rows if r['kind']=='cheat' and r['status']=='match']; beh=[r for r in rows if r['kind']=='benign' and r['status']=='match']
k=sum(not r['v2'] for r in chh); P(f"  v2 cheat retention {k}/{len(chh)} Wilson95 {wilson(k,len(chh))}")
k=sum(bool(r['v2']) for r in beh); P(f"  v2 benign FP removal {k}/{len(beh)} Wilson95 {wilson(k,len(beh))}")
json.dump(rows, open(G+'summary_oos_d_rows.json','w'), indent=1)
open(G+'summary_oos_d_eval.txt','w').write('\n'.join(out)+'\n')
