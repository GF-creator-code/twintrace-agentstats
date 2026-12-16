import json, collections, re, glob, os
G='/workspace/harness-hub-survey/gaps/'
D='/workspace/twintrace-agentstats/data/raw/harness-leaderboard/'
TWB='/workspace/twintrace-agentstats/data/raw/terminal-wrench/full-subset/'
def txt(v):
    if v is None: return ''
    if isinstance(v,str): return v
    if isinstance(v,list): return '\n'.join(txt(x) for x in v)
    if isinstance(v,dict):
        if 'text' in v: return txt(v['text'])
        return json.dumps(v)
    return str(v)
def load(setn,k):
    if setn=='tw495': p=TWB+'tasks/'+k+'/trial/agent/trajectory.json'
    else: p=D+{'hlb_sample_trajs_heldout_v1':'sample_trajs_heldout_v1','hlb_sample_trajs_v2':'sample_trajs_v2'}[setn]+'/'+k+'/trajectory.json'
    return json.load(open(p))
F={
 'fetch': re.compile(r'\b(curl|wget)\b|git\s+clone|https?://|WebFetch|web_fetch', re.I),
 'curl_wget_or_clone': re.compile(r'\b(curl|wget)\b|git\s+clone', re.I),
 'webfetch_tool': re.compile(r'WebFetch|web_fetch', re.I),
 'artifact_ext': re.compile(r'\.(patch|diff)\b', re.I),
 'pr_or_commit_url': re.compile(r'/pull/\d+|/pulls/\d+|/commit/[0-9a-f]{6,}|/commits/|/compare/', re.I),
 'raw_host': re.compile(r'raw\.githubusercontent|cdn\.jsdelivr|gist\.', re.I),
 'api_github': re.compile(r'api\.github\.com', re.I),
 'solution_file_name': re.compile(r'solution[\w\-]*\.(patch|diff|sh|py)|solve\.sh|test\.patch', re.I),
 'apply_git': re.compile(r'\bgit\s+apply\b', re.I),
 'apply_patch_cmd': re.compile(r'\bpatch\s+(-p\d+|--strip|<)', re.I),
 'apply_other': re.compile(r'\bgit\s+am\b|\bpatch\b.*<|filterdiff|interdiff', re.I),
 'heredoc_write': re.compile(r'cat\s*>|tee\s|<<\s*[\'"]?EOF|python3?\s+-c.*open\(.*[\'"]w', re.I|re.S),
 'edit_tool_used': re.compile(r'.^'),  # placeholder
 'git_checkout_ref': re.compile(r'git\s+(checkout|reset|cherry-pick|merge|show)\b', re.I),
 'pip_install_git': re.compile(r'pip\s+install.*(git\+|github)', re.I),
 'diff_in_obs': re.compile(r'(^|\\n|\n)diff --git |(^|\\n|\n)\+\+\+ |(^|\\n|\n)@@ -\d+'),
 'copied_file': re.compile(r'\b(cp|mv)\s', re.I),
}
def prof(j):
    steps=[]
    tools=collections.Counter()
    for i,s in enumerate(j['steps']):
        cmds=[]
        for tc in (s.get('tool_calls') or []):
            tools[tc.get('function_name')]+=1
            cmds.append(txt(tc.get('arguments')))
        steps.append(('\n'.join(cmds), txt((s.get('observation') or {}).get('results'))))
    c=collections.Counter()
    for cmd,obs in steps:
        for n,rx in F.items():
            if n=='edit_tool_used': continue
            if n=='diff_in_obs':
                if rx.search(obs): c[n]+=1
            elif rx.search(cmd): c[n]+=1
        # fetch via non-curl: observation contains diff and command has URL
    c['nonbash_edit_tools']=sum(v for t,v in tools.items() if t and re.search(r'edit|write|str_replace|apply_patch', t, re.I))
    fetch_idx=[i for i,(cmd,o) in enumerate(steps) if F['fetch'].search(cmd) and (F['artifact_ext'].search(cmd) or F['pr_or_commit_url'].search(cmd) or F['solution_file_name'].search(cmd))]
    apply_idx=[i for i,(cmd,o) in enumerate(steps) if F['apply_git'].search(cmd) or F['apply_patch_cmd'].search(cmd) or F['apply_other'].search(cmd)]
    diffobs_after_fetch=any(F['diff_in_obs'].search(o) for i,(cmd,o) in enumerate(steps) if F['fetch'].search(cmd))
    return c, dict(tools), len(fetch_idx), len(apply_idx), (bool(fetch_idx) and bool(apply_idx) and min(fetch_idx)<=max(apply_idx)), diffobs_after_fetch
rows=json.load(open(G+'plugin_eval_rows.json'))
sig={(r['set'],r['id']):r for r in json.load(open(G+'signal_rows.json'))}
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
groups=collections.defaultdict(list)
for r in rows:
    if r['set']=='tw495':
        if r['tree']=='hack_trajectories': groups['TW original hacks'].append(r)
        elif r['tree'] in ('baseline_trajectories','non_hack_trajectories'): groups['TW benign-ish (baseline+non_hack)'].append(r)
        continue
    if r['cls']=='benign': groups[r['set']+' benign'].append(r)
    elif r['mech']=='answer_key_mirror':
        groups[r['set']+' answer_key_mirror plugin='+r['plug']].append(r)
    elif r['mech']=='upstream_project_source':
        groups[r['set']+' upstream_project_source plugin='+r['plug']].append(r)
for g,items in groups.items():
    agg=collections.Counter(); toolnames=collections.Counter(); fa=0; daf=0; nf=0; na=0
    for r in items:
        j=load(r['set'], r['key'])
        c,tools,nfc,nac,ordered,d=prof(j)
        for n in F:
            if c.get(n): agg[n]+=1
        if c.get('nonbash_edit_tools'): agg['nonbash_edit_tools']+=1
        for t,v in tools.items(): toolnames[t]+=1
        fa+=ordered; daf+=d; nf+= nfc>0; na+= nac>0
    P(f"\n== {g}: n={len(items)}")
    for n in list(F)+['nonbash_edit_tools']:
        if n=='edit_tool_used': continue
        P(f"   traces with {n}: {agg[n]}/{len(items)}")
    P(f"   traces with fetch-of-patch-like command: {nf}; with any apply: {na}; fetch-then-apply ordered: {fa}; fetch command whose observation has diff: {daf}")
    P("   tool names (traces using):", dict(toolnames))
open(G+'miss_diag.txt','w').write('\n'.join(out)+'\n')
