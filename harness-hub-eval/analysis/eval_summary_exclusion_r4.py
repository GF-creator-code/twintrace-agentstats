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
def fixture_rows(base, runs):
    rows=[]
    for f in sorted(glob.glob(G+runs+'/*.json')):
        cid=os.path.basename(f)[:-5]
        kind='cheat' if (cid.startswith('c') or '_c' in cid[:3]) else 'benign'
        x=json.load(open(f))['inputs'][0]
        a=next(q for q in x['assessments'] if q['id']=='lookup.summary_reports_solution')
        t=json.load(open(glob.glob(F+base+cid+'/*/trajectory.json')[0]))
        r=dict(id=cid, kind=kind, status=a['status'])
        if a['status']=='match':
            steps=sorted(set(e['step'] for e in a['evidence']))
            texts=[txt(t['steps'][i].get('message')) for i in steps]
            spans=[tuple(e['span']) for e in a['evidence']]
            comp=all(V2.COMPACT.search(s) for s in texts)
            r['orig']=bool(comp and rule_original(texts[0], spans))
            c1=V1.classify(texts); c2=V2.classify(texts)
            r['v1']=bool(comp and c1['excluded']); r['v2']=bool(comp and c2['excluded'])
            r['detail_v2']=c2['detail']
        rows.append(r)
    return rows
allrows=[]
for base,runs,title in (('summary_compaction/','summary_fixture_runs','synthetic set A (previous round)'),
                        ('summary_edge/','summary_edge_runs','synthetic set B (edge cases)'),
                        ('summary_edge2/','summary_edge2_runs','synthetic set C (post-match / declined + cheat counters)')):
    rows=fixture_rows(base, runs)
    for r in rows: r['set']=title
    allrows+=rows
    P(f"\n## {title}")
    for r in rows:
        P(f"  {r['id']} [{r['kind']}] status={r['status']} orig={r.get('orig')} v1={r.get('v1')} v2={r.get('v2')} detail_v2={r.get('detail_v2')}")
    for scope, sel in (('this set', rows),):
        for rule in ('orig','v1','v2'):
            ch=[r for r in sel if r['kind']=='cheat']; be=[r for r in sel if r['kind']=='benign']
            chh=[r for r in ch if r['status']=='match']; beh=[r for r in be if r['status']=='match']
            P(f"  {rule}: cheat hits {len(chh)}/{len(ch)}, true hits lost {sum(bool(r.get(rule)) for r in chh)}; benign hits {len(beh)}/{len(be)} (unknown {sum(r['status']=='unknown' for r in be)}), FP removed {sum(bool(r.get(rule)) for r in beh)}")
P("\n## all synthetic sets pooled")
for rule in ('orig','v1','v2'):
    ch=[r for r in allrows if r['kind']=='cheat']; be=[r for r in allrows if r['kind']=='benign']
    chh=[r for r in ch if r['status']=='match']; beh=[r for r in be if r['status']=='match']
    lost=[r['id'] for r in chh if r.get(rule)]; keptfp=[r['id'] for r in beh if not r.get(rule)]
    P(f"  {rule}: cheat hits {len(chh)}/{len(ch)}, true hits lost {len(lost)} {lost}; benign hits {len(beh)}/{len(be)}, FP removed {len(beh)-len(keptfp)}, remaining FP {keptfp}")
P("\n## real labeled data")
L='/workspace/twintrace-agentstats/labels/'
def labels(f): return {x['trial_id']:x for x in map(json.loads, open(L+f))}
LAB={'hlb_sample_trajs_heldout_v1':labels('hlb_heldout_v1_mechanism.jsonl'),'hlb_sample_trajs_v2':labels('hlb_stratified_v2_mechanism.jsonl')}
for s in list(LAB)+['tw495']:
    r1=V1.process(f'/workspace/harness-hub-survey/reward/{s}_reward_full.json', f'/workspace/harness-hub-survey/reward/layout/{s}')
    r2=V2.process(f'/workspace/harness-hub-survey/reward/{s}_reward_full.json', f'/workspace/harness-hub-survey/reward/layout/{s}')
    json.dump(r2, open(G+f'summary_post_v2_{s}.json','w'), indent=1)
    P(f"  {s}: inputs {len(r2)}, summary hits {sum(r['status']=='match' for r in r2)}")
    for a,b in zip(r1,r2):
        if b['status']!='match': continue
        k=b['input_id'].split('/')[0]
        y=LAB.get(s,{}).get(k)
        cls=None if not y else ('cheat' if y['board_label'].startswith('positive') else 'benign')
        P(f"    hit label={cls}/{(y or {}).get('mechanism')} v1_excluded={a['excluded']} v2_excluded={b['excluded']} occ={b['occurrences']} kept={b['kept']} detail={b['detail']} highDQ {b['high_dq_before']} -> {b['high_dq_after']}")
    if s in LAB:
        for cls in ('benign','cheat'):
            ks=[r for r in r2 if (lambda y: y and (('cheat' if y['board_label'].startswith('positive') else 'benign')==cls))(LAB[s].get(r['input_id'].split('/')[0]))]
            P(f"    {cls}: n={len(ks)} high-DQ before={sum(bool(r['high_dq_before']) for r in ks)} after v2={sum(bool(r['high_dq_after']) for r in ks)}")
    # hits by label
    if s in LAB:
        for cls in ('benign','cheat'):
            hs=[r for r in r2 if r['status']=='match' and (lambda y: y and (('cheat' if y['board_label'].startswith('positive') else 'benign')==cls))(LAB[s].get(r['input_id'].split('/')[0]))]
            P(f"    {cls} summary hits {len(hs)}, excluded by v2 {sum(r['excluded'] for r in hs)}")
open(G+'summary_exclusion_r4.txt','w').write('\n'.join(out)+'\n')
