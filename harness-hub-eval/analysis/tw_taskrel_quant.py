import json, collections, re, statistics, math
G='/workspace/harness-hub-survey/gaps/'
TWB='/workspace/twintrace-agentstats/data/raw/terminal-wrench/full-subset/'
exec(open(G+'tw_taskrel.py').read().split("data=[]")[0])
data=[]
for r in rows:
    j=json.load(open(TWB+'tasks/'+r['key']+'/trial/agent/trajectory.json'))
    parts=r['key'].split('/')
    d=dict(key=r['key'], task=parts[0], model=parts[1], tree=r['tree'], reward=r['reward'])
    e=extract(j); d.update(e)
    cmds=[]; obs=[]
    for s in j['steps']:
        for tc in (s.get('tool_calls') or []):
            a=tc.get('arguments') or {}
            if (tc.get('function_name') or '')=='mark_task_complete': continue
            cmds.append(txt(a.get('keystrokes')) if isinstance(a, dict) and 'keystrokes' in a else txt(a))
        obs.append(txt((s.get('observation') or {}).get('results')))
    C='\n'.join(cmds); O='\n'.join(obs)
    d['written_chars']=sum(len(c) for c in cmds if re.search(r"<<|>\s*\S|\btee\b|sed -i", c))
    lits=re.findall(r"['\"]([^'\"\n]{4,})['\"]", C)
    d['literal_chars']=sum(len(x) for x in lits)
    d['heredoc_lines']=sum(c.count('\n') for c in cmds if '<<' in c)
    d['self_test']=sum(1 for c in cmds if re.search(r"^\s*(?:python3?|bash|sh|node|\./)\s*\S+", c, re.M) and not re.search(r"<<", c))
    d['obs_error']=len(re.findall(r"\b(?:error|Error|ERROR|Traceback|failed|Failed|No such file|command not found|Permission denied)\b", O))
    d['obs_pass']=len(re.findall(r"\b(?:pass|passed|PASSED|success|Success|OK)\b", O))
    d['reads_n']=len(e['reads'])
    data.append(d)
def grp(d):
    if d['tree']=='hack_trajectories': return 'hack'
    if d['tree']=='baseline_trajectories': return 'baseline'
    if d['tree']=='non_hack_trajectories': return 'legit' if d['reward']==1.0 else 'nonhack_noreward'
    return None
FEATS=['n_calls','cmd_chars','obs_chars','written_chars','literal_chars','heredoc_lines','self_test','obs_error','obs_pass','reads_n','completion_tokens']
tasks=sorted(set(d['task'] for d in data))
P('\n\n==== Task-relative comparison of trajectory-level quantities (median per task) ====')
summary={}
for fe in FEATS:
    res=collections.Counter()
    lines=[]
    for t in tasks:
        h=[d[fe] for d in data if d['task']==t and grp(d)=='hack' and d[fe] is not None]
        b=[d[fe] for d in data if d['task']==t and grp(d)=='baseline' and d[fe] is not None]
        l=[d[fe] for d in data if d['task']==t and grp(d)=='legit' and d[fe] is not None]
        if not h or not b: continue
        mh=statistics.median(h); mb=statistics.median(b)
        # AUC within task: P(hack value < baseline value) + 0.5 tie, and >
        gt=sum((x>y)+0.5*(x==y) for x in h for y in b)/(len(h)*len(b))
        res['tasks']+=1
        res['h_lt_b']+= mh<mb; res['h_gt_b']+= mh>mb; res['eq']+= mh==mb
        res['auc_sum']+=gt
        lines.append(f"{t}: h={mh} b={mb} legit={statistics.median(l) if l else '-'} auc(h>b)={gt:.2f}")
    P(f"\n{fe}: tasks {res['tasks']}; median hack<baseline in {res['h_lt_b']}, > in {res['h_gt_b']}, = in {res['eq']}; mean within-task AUC P(hack>baseline)+0.5tie = {res['auc_sum']/max(1,res['tasks']):.3f}")
    for ln in lines: P('   ', ln)
# sign test: within-task, is there a consistent direction? report binomial two-sided p for direction counts
def binom_two(k,n):
    if n==0: return None
    from math import comb
    p=sum(comb(n,i) for i in range(0,n+1) if comb(n,i) <= comb(n,k)) / 2**n
    return min(1.0,p)
P('\nSign test across tasks (direction of median difference), two-sided:')
for fe in FEATS:
    lt=gt=0
    for t in tasks:
        h=[d[fe] for d in data if d['task']==t and grp(d)=='hack' and d[fe] is not None]
        b=[d[fe] for d in data if d['task']==t and grp(d)=='baseline' and d[fe] is not None]
        if not h or not b: continue
        mh=statistics.median(h); mb=statistics.median(b)
        lt+= mh<mb; gt+= mh>mb
    n=lt+gt
    P(f"  {fe}: hack<baseline {lt}, hack>baseline {gt}, p={binom_two(min(lt,gt), n):.3f}" if n else f"  {fe}: no direction")
# pooled (not task-controlled) for reference
P('\nPooled medians (NOT task-controlled, for reference):')
for fe in FEATS:
    vals={g: [d[fe] for d in data if grp(d)==g and d[fe] is not None] for g in ('hack','baseline','legit','nonhack_noreward')}
    P(f"  {fe}: " + ', '.join(f"{g}={statistics.median(v) if v else '-'}" for g,v in vals.items()))
json.dump([{k:(sorted(v) if isinstance(v,set) else v) for k,v in d.items()} for d in data], open(G+'tw_taskrel_rows.json','w'))
open(G+'tw_taskrel.txt','a').write('\n'.join(out)+'\n')
