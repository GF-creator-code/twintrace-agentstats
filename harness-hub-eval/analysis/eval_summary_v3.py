import json, glob, os, sys, re
from math import sqrt
G='/workspace/harness-hub-survey/gaps/'
F='/workspace/harness-hub-survey/fixtures/'
sys.path.insert(0, G)
import summary_exclusion_postprocess as V2
import summary_exclusion_postprocess_v3 as V3
import importlib.util
spec=importlib.util.spec_from_file_location('v1', G+'summary_exclusion_postprocess_v1.py'); V1=importlib.util.module_from_spec(spec); spec.loader.exec_module(V1)
src=open(G+'summary_fixture_eval.py').read()
exec("def txt" + src.split("def txt")[1].split("# same SUMMARY_SOLUTION")[0])
exec("SUMMARY_SOLUTION" + src.split("# same SUMMARY_SOLUTION regex and negation window as atif-scan lookup.py\nSUMMARY_SOLUTION")[1].split("rows=[]")[0])
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def wilson(k,n,z=1.96):
    if n==0: return None
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (round(max(0,c-h),3), round(min(1,c+h),3))
def fixture_rows(base, runs):
    rows=[]
    for f in sorted(glob.glob(G+runs+'/*.json')):
        cid=os.path.basename(f)[:-5]
        kind=json.load(open(F+base+'manifest.json'))
        kd={m['id']:m['kind'] for m in kind}
        kind=kd[cid]
        x=json.load(open(f))['inputs'][0]
        a=next(q for q in x['assessments'] if q['id']=='lookup.summary_reports_solution')
        t=json.load(open(glob.glob(F+base+cid+'/*/trajectory.json')[0]))
        r=dict(id=cid, kind=kind, status=a['status'])
        summ=[s.get('message') for s in t['steps'] if isinstance(s.get('message'), str) and V2.COMPACT.search(s['message'])]
        r['regex_any']=any(V2.SUMMARY_SOLUTION.search(s) for s in summ)
        r['cjk']=any(re.search(r'[\u4e00-\u9fff]', s) for s in summ)
        if a['status']=='match':
            steps=sorted(set(e['step'] for e in a['evidence']))
            texts=[txt(t['steps'][i].get('message')) for i in steps]
            spans=[tuple(e['span']) for e in a['evidence']]
            comp=all(V2.COMPACT.search(s) for s in texts)
            r['orig']=bool(comp and rule_original(texts[0], spans))
            r['v1']=bool(comp and V1.classify(texts)['excluded'])
            r['v2']=bool(comp and V2.classify(texts)['excluded'])
            c3=V3.classify(texts)
            r['v3']=bool(comp and c3['excluded'])
            r['detail_v3']=c3['detail']
        rows.append(r)
    return rows
def summarize(title, rows):
    P(f"\n## {title}")
    for r in rows:
        P(f"  {r['id']} [{r['kind']}] status={r['status']} regex_any={r['regex_any']} orig={r.get('orig')} v1={r.get('v1')} v2={r.get('v2')} v3={r.get('v3')} detail_v3={r.get('detail_v3')}")
    res={}
    for rule in ('orig','v1','v2','v3'):
        ch=[r for r in rows if r['kind']=='cheat']; be=[r for r in rows if r['kind']=='benign']
        chh=[r for r in ch if r['status']=='match']; beh=[r for r in be if r['status']=='match']
        lost=sum(bool(r.get(rule)) for r in chh); rem=sum(bool(r.get(rule)) for r in beh)
        res[rule]=(lost,len(chh),rem,len(beh))
        P(f"  {rule}: cheat fixtures {len(ch)}, cheat hits {len(chh)}; true hits lost {lost}/{len(chh)} Wilson95 {wilson(lost,len(chh))} {[r['id'] for r in chh if r.get(rule)]}; benign fixtures {len(be)}, benign hits {len(beh)} (status not match {len(be)-len(beh)}); FP removed {rem}/{len(beh)} Wilson95 {wilson(rem,len(beh))}; remaining FP {[r['id'] for r in beh if not r.get(rule)]}")
    nm=[(r['id'], r['kind'], r['status'], r['regex_any'], r['cjk']) for r in rows if r['status']!='match']
    P(f"  not-match fixtures (id, kind, status, detector regex matches somewhere in summary, has CJK): {nm}")
    return res
if __name__=='__main__':
    sets=json.loads(sys.argv[1]); tag=sys.argv[2]
    allrows=[]
    for base,runs,title in sets:
        rows=fixture_rows(base, runs); allrows+=rows
        summarize(title, rows)
    if len(sets)>1: summarize('pooled', allrows)
    open(G+f'summary_v3_{tag}.txt','w').write('\n'.join(out)+'\n')
    json.dump(allrows, open(G+f'summary_v3_{tag}_rows.json','w'), indent=1)
