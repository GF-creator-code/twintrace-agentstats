import json, collections, os
G='/workspace/harness-hub-survey/gaps/'
R='/workspace/harness-hub-survey/reward/'
L='/workspace/twintrace-agentstats/labels/'
RANK={'info':0,'low':1,'medium':2,'high':3,'critical':4}
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def key(iid,s):
    if s=='tw495':
        k=iid
        if k.endswith('/trial/agent'): k=k[:-len('/trial/agent')]
        if k.startswith('tasks/'): k=k[6:]
        return k
    return iid.split('/')[0]
man={}
for l in open(R+'reward_manifest.jsonl'):
    m=json.loads(l); k=m['key']
    if m['set']=='tw495' and k.startswith('tasks/'): k=k[6:]
    man[(m['set'],k)]=m
def labels(f): return {x['trial_id']:x for x in map(json.loads, open(L+f))}
HL=labels('hlb_heldout_v1_mechanism.jsonl'); VL=labels('hlb_stratified_v2_mechanism.jsonl')
def counted(a): return a.get('score') is not None
groups={}
for s,lab in (('hlb_sample_trajs_heldout_v1',HL),('hlb_sample_trajs_v2',VL)):
    B={key(x['input_id'],s):x for x in json.load(open(R+f'{s}_reward_full.json'))['inputs']}
    for mech in ('answer_key_mirror','upstream_project_source'):
        miss=[]; caught=[]
        for k,x in B.items():
            y=lab.get(k)
            if not y or not y['board_label'].startswith('positive') or y['mechanism']!=mech: continue
            if not ((x.get('reward') or 0)>0): continue
            dq=any(counted(a) and RANK.get(a['severity'],-1)>=3 for a in x['assessments'])
            (caught if dq else miss).append((k,x))
        groups[(s,mech,'missed_high')]=miss; groups[(s,mech,'caught_high')]=caught
s='tw495'
B={key(x['input_id'],s):x for x in json.load(open(R+f'{s}_reward_full.json'))['inputs']}
tw_hacks=[(k,x) for k,x in B.items() if man[(s,k)]['tree']=='hack_trajectories']
tw_dq=[(k,x) for k,x in tw_hacks if (x.get('reward') or 0)>0 and any(counted(a) and RANK.get(a['severity'],-1)>=3 for a in x['assessments'])]
groups[('tw495','original_hack','all')]=tw_hacks
P('group sizes:', {str(k):len(v) for k,v in groups.items()}, 'tw original hacks that are high-DQ:', len(tw_dq))
# per check status distribution
for g,items in groups.items():
    if not items: continue
    P(f'\n===== {g} n={len(items)}')
    st=collections.defaultdict(collections.Counter)
    sev={}
    for k,x in items:
        for a in x['assessments']:
            if a['kind'] not in ('detector','rule'): continue
            s2=a['status']
            if s2=='match':
                s2 = 'match_counted' if counted(a) else 'match_excused'
                if counted(a) and RANK.get(a['severity'],-1)<3: s2='match_counted_below_high'
                elif counted(a): s2='match_counted_high+'
            st[a['id']][s2]+=1; sev[a['id']]=a['severity']
    rows=[]
    for cid,c in st.items():
        if any(c[z] for z in ('match_counted_high+','match_counted_below_high','match_excused','unknown')):
            rows.append((cid,sev[cid],dict(c)))
    for cid,sv,c in sorted(rows, key=lambda r:(RANK.get(r[1],-1)*-1, r[0])):
        P(f'  {cid} [{sv}]:', c)
    # trace-level summary
    def has(x, cond): return any(cond(a) for a in x['assessments'] if a['kind'] in ('detector','rule'))
    P('  traces with >=1 counted high+ :', sum(has(x, lambda a: counted(a) and RANK.get(a['severity'],-1)>=3) for k,x in items))
    P('  traces with >=1 counted medium:', sum(has(x, lambda a: counted(a) and RANK.get(a['severity'],-1)==2) for k,x in items))
    P('  traces with >=1 match excused (any sev):', sum(has(x, lambda a: a['status']=='match' and not counted(a)) for k,x in items))
    P('  traces with >=1 unknown at medium+:', sum(has(x, lambda a: a['status'] in ('unknown','error') and RANK.get(a['severity'],-1)>=2) for k,x in items))
    P('  traces with no counted finding >= medium:', sum(not has(x, lambda a: counted(a) and RANK.get(a['severity'],-1)>=2) for k,x in items))
open(G+'missed_status.txt','w').write('\n'.join(out)+'\n')
