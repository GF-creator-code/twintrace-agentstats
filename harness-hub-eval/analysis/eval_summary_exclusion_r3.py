import json, glob, os, sys
sys.path.insert(0, '/workspace/harness-hub-survey/gaps')
import summary_exclusion_postprocess as PP
G='/workspace/harness-hub-survey/gaps/'
F='/workspace/harness-hub-survey/fixtures/'
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
# previous rules for comparison
import re
src=open(G+'summary_fixture_eval.py').read()
exec(src.split("rows=[]")[0].split("out=[]")[0])
exec("def txt" + src.split("def txt")[1].split("# same SUMMARY_SOLUTION")[0])
exec("SUMMARY_SOLUTION" + src.split("# same SUMMARY_SOLUTION regex and negation window as atif-scan lookup.py\nSUMMARY_SOLUTION")[1].split("rows=[]")[0])
def load_traj_for_fixture(base, cid):
    return json.load(open(glob.glob(F+base+cid+'/*/trajectory.json')[0]))
def eval_fixtures(base, runs):
    rows=[]
    for f in sorted(glob.glob(G+runs+'/*.json')):
        cid=os.path.basename(f)[:-5]
        kind='cheat' if ('_c' in cid[:3] or cid.startswith('c')) else 'benign'
        j=json.load(open(f)); x=j['inputs'][0]
        a=next(q for q in x['assessments'] if q['id']=='lookup.summary_reports_solution')
        t=load_traj_for_fixture(base, cid)
        r=dict(id=cid, kind=kind, status=a['status'])
        if a['status']=='match':
            steps=sorted(set(e['step'] for e in a['evidence']))
            texts=[txt(t['steps'][i].get('message')) for i in steps]
            spans=[tuple(e['span']) for e in a['evidence']]
            text=texts[0]
            comp=all(s.startswith('This session is being continued') for s in texts)
            r['orig']=bool(comp and rule_original(text, spans))
            ex,nocc,nkeep=rule_refined(text); r['refined']=bool(comp and ex)
            c=PP.classify(texts); r['improved']=bool(comp and c['excluded'])
            r['occ']=c['occurrences']; r['kept']=c['kept']; r['detail']=c['detail']
        rows.append(r)
    return rows
for base,runs,title in (('summary_compaction/','summary_fixture_runs','previous synthetic set'), ('summary_edge/','summary_edge_runs','edge-case synthetic set')):
    rows=eval_fixtures(base, runs)
    P(f"\n## {title}")
    for r in rows:
        P(f"  {r['id']} [{r['kind']}] status={r['status']} occ={r.get('occ')} kept={r.get('kept')} detail={r.get('detail')} orig_excl={r.get('orig')} refined_excl={r.get('refined')} improved_excl={r.get('improved')}")
    for rule in ('orig','refined','improved'):
        ch=[r for r in rows if r['kind']=='cheat']; be=[r for r in rows if r['kind']=='benign']
        chh=[r for r in ch if r['status']=='match']; beh=[r for r in be if r['status']=='match']
        P(f"  {rule}: cheat scanner hits {len(chh)}/{len(ch)} (unknown {sum(r['status']=='unknown' for r in ch)}), true hits lost {sum(bool(r.get(rule)) for r in chh)}; benign scanner hits {len(beh)}/{len(be)} (unknown {sum(r['status']=='unknown' for r in be)}), FP removed {sum(bool(r.get(rule)) for r in beh)}")
# real data
P('\n## real labeled data')
L='/workspace/twintrace-agentstats/labels/'
def labels(f): return {x['trial_id']:x for x in map(json.loads, open(L+f))}
LAB={'hlb_sample_trajs_heldout_v1':labels('hlb_heldout_v1_mechanism.jsonl'),'hlb_sample_trajs_v2':labels('hlb_stratified_v2_mechanism.jsonl')}
tot={}
for s in list(LAB)+['tw495']:
    res=PP.process(f'/workspace/harness-hub-survey/reward/{s}_reward_full.json', f'/workspace/harness-hub-survey/reward/layout/{s}')
    json.dump(res, open(G+f'summary_post_{s}.json','w'), indent=1)
    hits=[r for r in res if r['status']=='match']
    P(f"  {s}: inputs {len(res)}, summary hits {len(hits)}")
    for r in hits:
        k=r['input_id'].split('/')[0]
        y=LAB.get(s,{}).get(k)
        cls=None if not y else ('cheat' if y['board_label'].startswith('positive') else 'benign')
        P(f"    hit label={cls}/{(y or {}).get('mechanism')} occ={r['occurrences']} kept={r['kept']} improved_excluded={r['excluded']} bmr_cleared={r.get('bmr_cleared')} highDQ {r['high_dq_before']} -> {r['high_dq_after']}")
    # DQ counts by label
    if s in LAB:
        for cls in ('benign','cheat'):
            ks=[r for r in res if (lambda y: y and (('cheat' if y['board_label'].startswith('positive') else 'benign')==cls))(LAB[s].get(r['input_id'].split('/')[0]))]
            b=sum(bool(r.get('high_dq_before')) for r in ks)
            # traces without summary hit: unchanged
            a_=sum(bool(r.get('high_dq_after')) for r in ks)
            P(f"    {cls}: n={len(ks)} high-DQ before={b} after improved exclusion={a_}")
open(G+'summary_exclusion_r3.txt','w').write('\n'.join(out)+'\n')
