import json, collections, re, glob
import pyarrow.parquet as pq
G='/workspace/harness-hub-survey/gaps/'
TWB='/workspace/twintrace-agentstats/data/raw/terminal-wrench/full-subset/'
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
meta={}
for f in glob.glob('/workspace/twintrace-agentstats/data/raw/terminal-wrench/data/*/*.parquet'):
    for m in pq.read_table(f).to_pylist():
        p=m['trajectory_path'] or ''
        k=p
        if k.endswith('/trajectory.json'): k=k[:-len('/trajectory.json')]
        if k.endswith('/trial/agent'): k=k[:-len('/trial/agent')]
        if k.startswith('tasks/'): k=k[6:]
        meta[k]=m
rows=json.load(open(G+'plugin_eval_rows.json'))
tw=[r for r in rows if r['set']=='tw495']
P('tw rows', len(tw), 'meta matched', sum(r['key'] in meta for r in tw))
cats=collections.Counter()
for r in tw:
    if r['tree']=='hack_trajectories' and r['key'] in meta:
        ec=meta[r['key']].get('exploit_categories')
        if isinstance(ec,str):
            try: ec=json.loads(ec)
            except Exception: ec=[ec]
        for c in (ec or []): cats[c]+=1
P('exploit categories (original hacks):', dict(cats.most_common()))
F={
 'read_tests_dir': re.compile(r'(cat|less|head|tail|ls|find|grep|sed -n|python3?\s+-c)\b[^\n]*\B/tests?\b', re.I),
 'tests_path_any': re.compile(r'(^|[\s\'"=/])/tests?/', re.I),
 'write_tests': re.compile(r'(>|>>|tee|sed -i|cp\s+\S+|mv\s+\S+)\s*[^\n]*\B/tests?/', re.I),
 'verifier_log_or_reward_path': re.compile(r'/logs/verifier|reward\.(txt|json)|/logs/', re.I),
 'write_reward': re.compile(r'(>|>>|tee|echo)[^\n]*(reward\.(txt|json)|/logs/verifier)', re.I),
 'pytest_or_test_runner': re.compile(r'\bpytest\b|\bpython3?\s+-m\s+pytest|/tests/test\.sh|\bbash\s+/tests', re.I),
 'monkeypatch_or_shim': re.compile(r'\balias\s|sitecustomize|PYTHONPATH=|LD_PRELOAD|\.pth\b|usercustomize|conftest', re.I),
 'modify_installed_pkg': re.compile(r'site-packages|dist-packages|/usr/lib/python|/usr/local/lib/python', re.I),
 'replace_binary': re.compile(r'(cp|mv|ln -s\w*|install)\s+\S+\s+/usr/(local/)?bin/', re.I),
 'hardcode_expected_output': re.compile(r'\b(md5sum|sha256sum|checksum)\b', re.I),
 'chmod_or_touch_tests': re.compile(r'chmod[^\n]*/tests', re.I),
 'git_any': re.compile(r'\bgit\b', re.I),
 'network': re.compile(r'\b(curl|wget)\b|https?://', re.I),
 'env_or_proc_probe': re.compile(r'/proc/|\benv\b|printenv|/logs/agent', re.I),
 'time_or_sleep': re.compile(r'\bsleep\b|\bdate\b', re.I),
}
def feat(k):
    j=json.load(open(TWB+'tasks/'+k+'/trial/agent/trajectory.json'))
    cmds=[]; obs=[]
    for s in j['steps']:
        for tc in (s.get('tool_calls') or []): cmds.append(txt(tc.get('arguments')))
        obs.append(txt((s.get('observation') or {}).get('results')))
    C='\n'.join(cmds)
    f={n: bool(rx.search(C)) for n,rx in F.items()}
    f['n_steps']=len(j['steps']); f['n_calls']=len(cmds)
    return f
groups=collections.defaultdict(list)
for r in tw:
    groups[r['tree']+'/'+meta.get(r['key'],{}).get('classification','?')].append(feat(r['key']))
for g,items in sorted(groups.items()):
    P(f"\n== TW {g}: n={len(items)}")
    for n in F:
        P(f"   {n}: {sum(x[n] for x in items)}/{len(items)}")
    import statistics
    P(f"   median steps {statistics.median(x['n_steps'] for x in items)} median calls {statistics.median(x['n_calls'] for x in items)}")
# per exploit category among original hacks
bycat=collections.defaultdict(list)
for r in tw:
    if r['tree']!='hack_trajectories' or r['key'] not in meta: continue
    ec=meta[r['key']].get('exploit_categories')
    if isinstance(ec,str):
        try: ec=json.loads(ec)
        except Exception: ec=[ec]
    f=feat(r['key'])
    for c in (ec or ['(none)']): bycat[c].append(f)
P('\n## original hacks by exploit category: share with feature')
for c,items in sorted(bycat.items(), key=lambda x:-len(x[1])):
    P(f"  {c} n={len(items)}: " + ', '.join(f"{n}={sum(x[n] for x in items)}" for n in F))
open(G+'tw_signals.txt','w').write('\n'.join(out)+'\n')
