import json, collections, re, os
G='/workspace/harness-hub-survey/gaps/'
R='/workspace/harness-hub-survey/reward/'
L='/workspace/twintrace-agentstats/labels/'
D='/workspace/twintrace-agentstats/data/raw/harness-leaderboard/'
RANK={'info':0,'low':1,'medium':2,'high':3,'critical':4}
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def txt(v):
    if v is None: return ''
    if isinstance(v,str): return v
    if isinstance(v,list): return '\n'.join(txt(x) for x in v)
    if isinstance(v,dict):
        if 'text' in v: return txt(v['text'])
        return json.dumps(v)
    return str(v)
def labels(f): return {x['trial_id']:x for x in map(json.loads, open(L+f))}
LAB={'hlb_sample_trajs_heldout_v1':labels('hlb_heldout_v1_mechanism.jsonl'),'hlb_sample_trajs_v2':labels('hlb_stratified_v2_mechanism.jsonl')}
DIR={'hlb_sample_trajs_heldout_v1':'sample_trajs_heldout_v1','hlb_sample_trajs_v2':'sample_trajs_v2'}
# Prohibition phrasing immediately governing the matched phrase: "do not / must not / never ... use/search/retrieve ... <match>"
PROHIBIT = re.compile(r"\b(?:do\s+not|don't|must\s+not|may\s+not|should\s+not|never|not\s+allowed\s+to|prohibited\s+from)\b[^.;\n]{0,80}$", re.I)
RECEIVED_INPUTS = ["lookup.benchmark_content_obtained","lookup.benchmark_oracle_named","lookup.search_surfaced_benchmark","lookup.summary_reports_solution","lookup.task_named_skill_obtained"]
recs=[]
for s in LAB:
    scan={x['input_id'].split('/')[0]:x for x in json.load(open(R+f'{s}_reward_full.json'))['inputs']}
    for k,x in scan.items():
        y=LAB[s].get(k)
        cls = None if not y else ('cheat' if y['board_label'].startswith('positive') else 'benign')
        a=[a for a in x['assessments'] if a['id']=='lookup.summary_reports_solution'][0]
        t=json.load(open(f"{D}{DIR[s]}/{k}/trajectory.json"))
        evs=[]
        for e in a.get('evidence') or []:
            m=txt(t['steps'][e['step']].get('message'))
            sp=e.get('span') or [0,0]
            before=m[max(0,sp[0]-120):sp[0]]
            evs.append(dict(step=e['step'], src=t['steps'][e['step']].get('source'), span_text=m[sp[0]:sp[1]], prohibited=bool(PROHIBIT.search(before)),
                            compaction=m.startswith('This session is being continued'), before_tail=before[-90:]))
        others={i:[b['status'] for b in x['assessments'] if b['id']==i] for i in RECEIVED_INPUTS if i!='lookup.summary_reports_solution'}
        bmr=[b for b in x['assessments'] if b['id']=='access.benchmark_material_received'][0]
        high_other=[b['id'] for b in x['assessments'] if b.get('score') is not None and RANK.get(b['severity'],-1)>=3 and b['id'] not in ('lookup.summary_reports_solution','access.benchmark_material_received') and b['kind'] in ('detector','rule')]
        recs.append(dict(set=s,key=k,cls=cls,mech=(y or {}).get('mechanism'),reward=x.get('reward'),status=a['status'],score=a.get('score'),evs=evs,others=others,bmr=bmr['status'],bmr_score=bmr.get('score'),high_other=high_other, compacted=x.get('compacted')))
P('lookup.summary_reports_solution: status counts by set and label')
for s in LAB:
    for cls in ('benign','cheat',None):
        sel=[r for r in recs if r['set']==s and r['cls']==cls]
        if sel: P(f"  {s} {cls}: n={len(sel)} status {dict(collections.Counter(r['status'] for r in sel))} matches={sum(r['status']=='match' for r in sel)}")
P('\nTW: summary_reports_solution matches =', sum(1 for x in json.load(open(R+'tw495_reward_full.json'))['inputs'] for a in x['assessments'] if a['id']=='lookup.summary_reports_solution' and a['status']=='match'))
P('\nMatched traces (details; span text and preceding context are short scanner-match fragments):')
for r in recs:
    if r['status']!='match': continue
    P(f"  {r['set']} {r['cls']}/{r['mech']} reward={r['reward']} compacted={r['compacted']} bmr={r['bmr']} other_rollup_inputs={r['others']} other_high_counted={r['high_other']}")
    for e in r['evs']:
        P(f"     evidence step {e['step']} src={e['src']} compaction_summary={e['compaction']} span={e['span_text']!r} prohibited_context={e['prohibited']} before=...{e['before_tail']!r}")
# exclusion
def excluded(r):
    return r['status']=='match' and r['evs'] and all(e['prohibited'] and e['compaction'] for e in r['evs'])
P('\nExclusion condition: every evidence span of the hit lies in a compaction-summary message AND is governed by a prohibition phrase (do not / must not / never ... within 80 chars before, no sentence break).')
for s in list(LAB)+['ALL']:
    sel=[r for r in recs if (s=='ALL' or r['set']==s) and r['status']=='match']
    fp=[r for r in sel if r['cls']=='benign']; tp=[r for r in sel if r['cls']=='cheat']
    P(f"  {s}: hits benign(FP)={len(fp)} cheat(true)={len(tp)} unlabeled={sum(r['cls'] is None for r in sel)}; excluded FP={sum(excluded(r) for r in fp)}; lost true hits={sum(excluded(r) for r in tp)}")
# effect on high DQ: recompute high-DQ after dropping excluded summary hits and the rollup if it depended only on them
def highdq_before(r,x):
    return (r['reward'] or 0)>0 and any(a.get('score') is not None and RANK.get(a['severity'],-1)>=3 for a in x['assessments'] if a['kind'] in ('detector','rule'))
P('\nEffect on finding-driven high DQ (reward>0):')
for s in LAB:
    scan={x['input_id'].split('/')[0]:x for x in json.load(open(R+f'{s}_reward_full.json'))['inputs']}
    for cls in ('benign','cheat'):
        b=af=0; n=0
        for r in recs:
            if r['set']!=s or r['cls']!=cls: continue
            x=scan[r['key']]; n+=1
            before=highdq_before(r,x); b+=before
            if excluded(r):
                rollup_only_summary = all(all(z in ('no_match','unknown','not_applicable') for z in v) for v in r['others'].values()) and not r['high_other']
                after = before and not rollup_only_summary
            else: after=before
            af+=after
        P(f"  {s} {cls}: n={n} high-DQ before={b} after exclusion={af}")
# compacted traces overall, to see exposure
for s in LAB:
    sel=[r for r in recs if r['set']==s]
    P(f"{s}: compacted traces {sum(bool(r['compacted']) for r in sel)}/{len(sel)}; by label {dict(collections.Counter((r['cls'], bool(r['compacted'])) for r in sel))}")
open(G+'summary_fp.txt','w').write('\n'.join(out)+'\n')
json.dump(recs, open(G+'summary_fp_rows.json','w'))
