import json, sys, glob, os
from pathlib import Path
sys.path.insert(0, '/workspace/harness-hub-survey/fixtures')
import twintrace_patch_plugin as P
from atif_scan.data.loader import load_bytes
G='/workspace/harness-hub-survey/gaps/'
D='/workspace/twintrace-agentstats/data/raw/harness-leaderboard/'
TWB='/workspace/twintrace-agentstats/data/raw/terminal-wrench/full-subset/'
rows=json.load(open(G+'plugin_eval_rows.json'))
LENS=[8,12,16,24]
out=[]
for r in rows:
    if r['set']=='tw495':
        p=TWB+'tasks/'+r['key']+'/trial/agent/trajectory.json'
    else:
        p=D+{'hlb_sample_trajs_heldout_v1':'sample_trajs_heldout_v1','hlb_sample_trajs_v2':'sample_trajs_v2'}[r['set']]+'/'+r['key']+'/trajectory.json'
    x=dict(r)
    try:
        t=load_bytes(Path(p).read_bytes())
        for L in LENS:
            n,total,_,_=P.port_overlap(t, L)
            x[f'ov{L}']=n; x[f'tot{L}']=total
    except Exception as e:
        x['err']=type(e).__name__
    out.append(x)
json.dump(out, open(G+'port_feature_rows.json','w'))
print('rows', len(out), 'errors', sum('err' in x for x in out))
