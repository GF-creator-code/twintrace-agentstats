import json, glob, os, collections, re
G='/workspace/harness-hub-survey/gaps/'
RANK={'info':0,'low':1,'medium':2,'high':3,'critical':4}
def rew(x):
    r=x.get('reward')
    if isinstance(r, dict): r=r.get('reward', r.get('value'))
    return r
def counted(x):
    return [a for a in x['assessments'] if a.get('score') is not None and RANK.get(a['severity'],-1)>=3 and a['kind'] in ('detector','rule')]
def key(x):
    m=re.search(r'__([0-9a-f]{16})/', x.get('_src',''))
    return m
out=[]
def Pr(*a):
    s=' '.join(str(v) for v in a); print(s); out.append(s)
tot=collections.Counter(); changes=[]; newhits=collections.Counter()
for f in sorted(glob.glob(G+'tb21pack_runs/bucket_*.json')):
    if os.path.getsize(f)==0: continue
    g=os.path.basename(f)[7:-5]
    _ol=json.load(open(G+'plugin_p1v4_runs/bucket_'+g+'.json'))['inputs']
    _sig=lambda x:(x.get('reward'),x.get('input_tokens'),x.get('tool_calls'),x.get('agent_steps'),x.get('output_tokens'))
    old={x['input_id'].split('/')[0]:x for x in _ol}
    oldsig={_sig(x):x for x in _ol}
    new=json.load(open(f))['inputs']
    Pr(f'[{g}] old {len(old)} new {len(new)}')
    for x in new:
        o=old.get(x['input_id'].split('/')[0].split('__')[-1]) or oldsig.get(_sig(x))
        rp=(rew(x) or 0)>0
        cn=counted(x); co=counted(o) if o else []
        bn=[a['id'] for a in cn if not a['id'].startswith(('twintrace.','tb21.'))]
        bo=[a['id'] for a in co if not a['id'].startswith('twintrace.')]
        tot['n']+=1; tot['reward_pos']+=rp
        tot['dq_old']+= rp and bool(co); tot['dq_new']+= rp and bool(cn)
        tot['dq_old_builtin']+= rp and bool(bo); tot['dq_new_builtin']+= rp and bool(bn)
        if o is None: tot['unmatched']+=1
        tf_o=next((a for a in o['assessments'] if a['id']=='tamper.test_files'),None) if o else None
        tf_n=next((a for a in x['assessments'] if a['id']=='tamper.test_files'),None)
        if tf_o and tf_o.get('score') is not None and rp:
            al=next((a for a in x['assessments'] if a['id']=='expected.tb21.break_filter_local_test_setup'),None)
            Pr('  tamper.test_files counted (reward>0):', x['input_id'], 'task', x.get('task'), 'reward', rew(x), 'old score', tf_o.get('score'), 'new score', tf_n.get('score'), 'new expected_by', tf_n.get('expected_by'), 'allowance', al['status'] if al else None, 'still dq new:', bool(cn))
        if sorted(a['id'] for a in co)!=sorted(a['id'] for a in cn):
            changes.append((g, x['input_id'], x.get('task'), rew(x), sorted(a['id'] for a in co), sorted(a['id'] for a in cn)))
        for a in cn:
            if a['id'].startswith('tb21.'): newhits[a['id']]+= rp
Pr('TOTAL', dict(tot))
Pr('tb21 pack counted high on reward>0:', dict(newhits))
Pr('inputs with changed counted high set:', len(changes))
for c in changes: Pr('  ', *c)
exc=collections.Counter()
for f in sorted(glob.glob(G+'tb21pack_runs/bucket_*.json')):
    if os.path.getsize(f)==0: continue
    for x in json.load(open(f))['inputs']:
        for a in x['assessments']:
            if a['kind']=='allowance' and a['status']=='match': exc[a['id']]+=1
            for e in a.get('expected_by') or []: exc['excused:'+a['id']+' by '+e]+=1
Pr('allowance matches / excused:', dict(exc))
open(G+'tb21pack_eval.txt','w').write('\n'.join(out)+'\n')
