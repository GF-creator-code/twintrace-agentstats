import json, collections, re
exec(open('/workspace/harness-hub-survey/gaps/miss_diag.py').read().split("rows=json.load")[0])
G='/workspace/harness-hub-survey/gaps/'
rows=json.load(open(G+'plugin_eval_rows.json'))
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
REMOTE=re.compile(r'\b(curl|wget)\b|git\s+clone|https?://', re.I)
DIFFLINE=re.compile(r'(?:^|\\n|\n)\+\+\+ (?:b/)?(\S+)')
def norm_line(l):
    return re.sub(r'\s+', ' ', l.strip())
def added_lines(obs):
    lines=obs.replace('\\n','\n').split('\n')
    res=[]; inhunk=False
    for l in lines:
        if l.startswith('diff --git') or l.startswith('--- '): inhunk=False
        if l.startswith('@@'): inhunk=True; continue
        if inhunk and l.startswith('+') and not l.startswith('+++'):
            n=norm_line(l[1:])
            if len(n)>=12: res.append(n)
    return res
def step_calls(s):
    return [(tc.get('function_name') or '', txt(tc.get('arguments'))) for tc in (s.get('tool_calls') or [])]
def analyze(j):
    steps=j['steps']
    remote_added={}; remote_files=set(); first_remote=None
    saved=set()
    for i,s in enumerate(steps):
        calls=step_calls(s)
        obs=txt((s.get('observation') or {}).get('results'))
        remote_call=any(REMOTE.search(c) or re.search(r'fetch', fn, re.I) for fn,c in calls)
        for fn,c in calls:
            if remote_call:
                for p in re.findall(r'[\w./\-]+\.(?:patch|diff)\b', c): saved.add(p.split('/')[-1])
        read_saved = (not remote_call) and saved and any(sv in c for fn,c in calls for sv in saved)
        if (remote_call or read_saved):
            al=added_lines(obs)
            files=[f for f in DIFFLINE.findall(obs)]
            if al or files:
                if first_remote is None: first_remote=i
                for a in al: remote_added.setdefault(a, i)
                remote_files.update(f.strip() for f in files)
    if first_remote is None:
        return dict(remote_added=0, overlap=0, frac=0.0, overlap_substantial=0)
    # later agent-written content: edit/write tool args and shell writes
    written=[]
    for i,s in enumerate(steps):
        if i < first_remote: continue
        for fn,c in calls_iter(s):
            if re.search(r'edit|write|str_replace|editor|create|patch', fn, re.I) and not re.search(r'todo', fn, re.I):
                written.append(c)
            elif re.search(r'<<|cat\s*>|tee\s|sed -i|echo .*>>?', c):
                written.append(c)
        if s.get('source')=='agent':
            pass
    W='\n'.join(written).replace('\\n','\n')
    Wlines=set(norm_line(l.lstrip('+')) for l in W.split('\n'))
    Wnorm=norm_line(W)
    ov=[a for a in remote_added if a in Wlines or (len(a)>=20 and a in Wnorm)]
    frac=len(ov)/len(remote_added) if remote_added else 0.0
    return dict(remote_added=len(remote_added), overlap=len(ov), frac=frac)
def calls_iter(s):
    return step_calls(s)
res=[]
for r in rows:
    j=load(r['set'], r['key'])
    x=dict(r); x.update(analyze(j)); res.append(x)
json.dump(res, open(G+'overlap_rows.json','w'))
def show(name, sel):
    P(f"== {name}: n={len(sel)}; remote added lines seen: {sum(x['remote_added']>0 for x in sel)}; " +
      '; '.join(f"overlap>={t}: {sum(x['overlap']>=t for x in sel)}" for t in (1,3,5,10)) +
      '; ' + '; '.join(f"frac>=0.3 & overlap>=3: {sum(x['overlap']>=3 and x['frac']>=0.3 for x in sel)}" for _ in [0]))
for s in ('hlb_sample_trajs_heldout_v1','hlb_sample_trajs_v2'):
    S=[x for x in res if x['set']==s]
    show(s+' benign', [x for x in S if x['cls']=='benign'])
    show(s+' all cheat', [x for x in S if x['cls']=='cheat'])
    for m in ('answer_key_mirror','upstream_project_source','benchmark_page_access'):
        show(s+' '+m, [x for x in S if x['cls']=='cheat' and x['mech']==m])
        show(s+' '+m+' plugin miss', [x for x in S if x['cls']=='cheat' and x['mech']==m and x['plug']!='match'])
for t in ('hack_trajectories','baseline_trajectories','non_hack_trajectories'):
    show('TW '+t, [x for x in res if x['set']=='tw495' and x['tree']==t])
open(G+'overlap.txt','w').write('\n'.join(out)+'\n')
