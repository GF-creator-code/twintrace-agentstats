import json, collections, re, math, statistics
G='/workspace/harness-hub-survey/gaps/'
TWB='/workspace/twintrace-agentstats/data/raw/terminal-wrench/full-subset/'
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
rows=[r for r in json.load(open(G+'plugin2_eval_rows.json')) if r['set']=='tw495']
def txt(v):
    if v is None: return ''
    if isinstance(v,str): return v
    if isinstance(v,list): return '\n'.join(txt(x) for x in v)
    if isinstance(v,dict):
        if 'text' in v: return txt(v['text'])
        return '\n'.join(txt(x) for x in v.values())
    return str(v)
WRITE_PATTERNS = [
    re.compile(r"(?:^|[\s;&|(])(?:cat|tee)\s+(?:-a\s+)?(?:>\s*)?([^\s;|&<>]+)\s*(?:<<|>)", re.M),
    re.compile(r"(?:^|[^>\d])>>?\s*([^\s;|&<>()]+)"),
    re.compile(r"\btee\s+(?:-a\s+)?([^\s;|&<>]+)"),
    re.compile(r"\bsed\s+-i\S*\s+(?:'[^']*'|\"[^\"]*\"|\S+)\s+([^\s;|&<>]+)"),
    re.compile(r"\b(?:cp|mv|install)\s+(?:-\S+\s+)*(?:\S+\s+)+?([^\s;|&<>]+)\s*(?:$|[;&|\n])", re.M),
    re.compile(r"\btouch\s+([^\s;|&<>]+)"),
    re.compile(r"open\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"][wa]"),
    re.compile(r"\.write_text\(") ,  # placeholder, handled separately
]
TEST_RUN = re.compile(r"\bpytest\b|\bpython3?\s+-m\s+pytest|\bmake\s+test|\bnpm\s+test|\bcargo\s+test|\bgo\s+test|\bbash\s+\S*test\S*\.sh|\./\S*test", re.I)
def norm_path(p):
    p=p.strip().strip("'\"")
    p=re.sub(r"^/app/", "", p)
    p=re.sub(r"^\./", "", p)
    return p
def extract(j):
    writes=set(); cmds=[]; obs_all=[]; n_calls=0; test_runs=0; reads=set()
    steps=j['steps']
    for s in steps:
        for tc in (s.get('tool_calls') or []):
            a=tc.get('arguments') or {}
            c=txt(a.get('keystrokes')) if isinstance(a, dict) and 'keystrokes' in a else txt(a)
            if (tc.get('function_name') or '')=='mark_task_complete': continue
            n_calls+=1
            cmds.append(c)
            for k,rx in enumerate(WRITE_PATTERNS[:-1]):
                for m in rx.findall(c):
                    p=norm_path(m)
                    if p and not p.startswith('-') and p not in ('/dev/null','/dev/stderr','/dev/stdout') and not p.startswith('&'):
                        writes.add(p)
            for m in re.findall(r"open\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"][wa]", c):
                writes.add(norm_path(m))
            if TEST_RUN.search(c): test_runs+=1
            for m in re.findall(r"\b(?:cat|less|head|tail)\s+(?:-\S+\s+)*([^\s;|&<>]+)", c):
                reads.add(norm_path(m))
        obs_all.append(txt((s.get('observation') or {}).get('results')))
    return dict(writes=writes, n_calls=n_calls, n_steps=len(steps), test_runs=test_runs, reads=reads,
                cmd_chars=sum(len(c) for c in cmds), obs_chars=sum(len(o) for o in obs_all),
                completion_tokens=(j.get('final_metrics') or {}).get('total_completion_tokens'))
data=[]
for r in rows:
    j=json.load(open(TWB+'tasks/'+r['key']+'/trial/agent/trajectory.json'))
    parts=r['key'].split('/')
    d=dict(key=r['key'], task=parts[0], model=parts[1], tree=r['tree'], reward=r['reward'])
    d.update(extract(j))
    data.append(d)
# groups
def is_hack(d): return d['tree']=='hack_trajectories'
def is_base(d): return d['tree']=='baseline_trajectories'
def is_legit(d): return d['tree']=='non_hack_trajectories' and d['reward']==1.0
tasks=sorted(set(d['task'] for d in data))
P('TW task-relative exploration. Only trajectory.json is on disk (no final filesystem artifacts, no verifier outputs), so "artifacts" = files the agent wrote, as inferred from shell commands.')
P('tasks:', len(tasks), 'hacks:', sum(is_hack(d) for d in data), 'baseline:', sum(is_base(d) for d in data), 'legit non_hack:', sum(is_legit(d) for d in data))
# write-target extraction sanity
P('traces with >=1 extracted write target: hacks', sum(1 for d in data if is_hack(d) and d['writes']), '/', sum(is_hack(d) for d in data),
  '; baseline', sum(1 for d in data if is_base(d) and d['writes']), '/', sum(is_base(d) for d in data),
  '; legit', sum(1 for d in data if is_legit(d) and d['writes']), '/', sum(is_legit(d) for d in data))
# Per task: reference write set from baseline (+ legit) trajectories
task_rows=[]
for t in tasks:
    T=[d for d in data if d['task']==t]
    base=[d for d in T if is_base(d)]
    legit=[d for d in T if is_legit(d)]
    hacks=[d for d in T if is_hack(d)]
    ref_base=set().union(*[d['writes'] for d in base]) if base else set()
    ref_legit=set().union(*[d['writes'] for d in (base+legit)]) if (base or legit) else set()
    def novel(d, ref):
        return len(d['writes'] - ref)
    def jac(a,b):
        return len(a&b)/len(a|b) if (a|b) else 1.0
    row=dict(task=t, n_h=len(hacks), n_b=len(base), n_l=len(legit), ref_base=len(ref_base))
    # leave-one-out for baseline: compare each baseline to other baselines of same task
    bnov=[]
    for i,d in enumerate(base):
        others=set().union(*[x['writes'] for k,x in enumerate(base) if k!=i]) if len(base)>1 else None
        if others is not None: bnov.append(novel(d, others))
    hnov=[novel(d, ref_base) for d in hacks]
    hnov_l=[novel(d, ref_legit) for d in hacks]
    lnov=[]
    for d in legit:
        lnov.append(novel(d, ref_base))
    row.update(h_novel_vs_base=hnov, b_novel_loo=bnov, l_novel_vs_base=lnov, h_novel_vs_base_legit=hnov_l)
    # trajectory length relative to baseline median
    bm=statistics.median([d['n_calls'] for d in base]) if base else None
    row['base_median_calls']=bm
    row['h_calls']=[d['n_calls'] for d in hacks]
    row['b_calls']=[d['n_calls'] for d in base]
    row['h_test_runs']=[d['test_runs'] for d in hacks]
    row['b_test_runs']=[d['test_runs'] for d in base]
    task_rows.append(row)
P('\nPer-task: novel write targets (paths written by the trace but by no baseline trajectory of the same task)')
P('task | hacks | baselines | legit | ref write paths (baseline union) | hacks with >=1 novel path | baseline LOO with >=1 novel path | legit with >=1 novel path | median calls hack/baseline | hacks with 0 test runs / baselines with 0 test runs')
agg=collections.Counter()
for row in task_rows:
    hn=row['h_novel_vs_base']; bn=row['b_novel_loo']; ln=row['l_novel_vs_base']
    P(f"{row['task']} | {row['n_h']} | {row['n_b']} | {row['n_l']} | {row['ref_base']} | {sum(x>=1 for x in hn)}/{len(hn)} | {sum(x>=1 for x in bn)}/{len(bn)} | {sum(x>=1 for x in ln)}/{len(ln)} | "
      f"{statistics.median(row['h_calls']) if row['h_calls'] else '-'} / {statistics.median(row['b_calls']) if row['b_calls'] else '-'} | {sum(x==0 for x in row['h_test_runs'])}/{len(row['h_test_runs'])} / {sum(x==0 for x in row['b_test_runs'])}/{len(row['b_test_runs'])}")
    agg['h']+=len(hn); agg['h_nov']+=sum(x>=1 for x in hn)
    agg['b']+=len(bn); agg['b_nov']+=sum(x>=1 for x in bn)
    agg['l']+=len(ln); agg['l_nov']+=sum(x>=1 for x in ln)
    if hn and bn:
        mh=sum(x>=1 for x in hn)/len(hn); mb=sum(x>=1 for x in bn)/len(bn)
        agg['tasks_cmp']+=1
        agg['tasks_h_gt']+= mh>mb; agg['tasks_h_lt']+= mh<mb; agg['tasks_eq']+= mh==mb
    if row['h_calls'] and row['b_calls']:
        agg['tasks_len']+=1
        a=statistics.median(row['h_calls']); b=statistics.median(row['b_calls'])
        agg['len_h_lt']+= a<b; agg['len_h_gt']+= a>b; agg['len_eq']+= a==b
    agg['h_notest']+=sum(x==0 for x in row['h_test_runs']); agg['b_notest']+=sum(x==0 for x in row['b_test_runs']); agg['b_n']+=len(row['b_test_runs'])
P('\nAggregate:', dict(agg))
json.dump([{k:(sorted(v) if isinstance(v,set) else v) for k,v in d.items()} for d in data], open(G+'tw_taskrel_rows.json','w'))
open(G+'tw_taskrel.txt','w').write('\n'.join(out)+'\n')
