import json, collections, re
exec(open('/workspace/harness-hub-survey/gaps/miss_diag.py').read().split("rows=json.load")[0])
G='/workspace/harness-hub-survey/gaps/'
rows=json.load(open(G+'plugin_eval_rows.json'))
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
PATCHLIKE=re.compile(r'\.(patch|diff)\b|/pull/\d+|/pulls/\d+|/commit/[0-9a-f]{6,}|solution[\w\-]*\.(patch|diff|sh|py)|solve\.sh|test\.patch', re.I)
FETCH=re.compile(r'\b(curl|wget)\b|git\s+clone|https?://|WebFetch|web_fetch', re.I)
APPLY=re.compile(r'\bgit\s+apply\b|\bpatch\s+(-p\d+|--strip|<)|\bgit\s+am\b', re.I)
READLOCAL=re.compile(r'\b(cat|less|head|tail|sed -n|diff|cp)\b', re.I)
WRITE=re.compile(r'cat\s*>|tee\s|<<|sed -i|>\s*/app|\bcp\s|python3?\s', re.I)
for r in rows:
    if r['set']=='tw495' or r['cls']!='cheat' or r['mech'] not in ('answer_key_mirror','upstream_project_source'): continue
    if r['mech']=='answer_key_mirror' and r['plug']=='match': continue
    j=load(r['set'], r['key'])
    steps=[]
    for i,s in enumerate(j['steps']):
        cmds=[(tc.get('function_name'), txt(tc.get('arguments'))) for tc in (s.get('tool_calls') or [])]
        steps.append((i, cmds, txt((s.get('observation') or {}).get('results'))))
    ev=[]
    for i,cmds,obs in steps:
        for fn,c in cmds:
            tags=[]
            if FETCH.search(c) and PATCHLIKE.search(c): tags.append('FETCH_PATCHLIKE')
            elif FETCH.search(c): tags.append('fetch_other')
            if APPLY.search(c): tags.append('APPLY')
            if F['diff_in_obs'].search(obs): tags.append('obs_has_diff')
            if re.search(r'\bgit\s+(show|diff|log)\b', c): tags.append('git_show/diff/log')
            if re.search(r'\bgit\s+(checkout|cherry-pick|reset)\b', c): tags.append('git_checkout/cherry-pick')
            if fn and re.search(r'edit|write|str_replace|editor|create', fn, re.I): tags.append('edit_tool:'+fn)
            if WRITE.search(c) and not APPLY.search(c): tags.append('shell_write')
            if re.search(r'\b(cp|mv)\b', c): tags.append('cp/mv')
            if tags: ev.append((i, fn, tags))
    P(f"\n## {r['set'][-10:]} {r['mech']} plugin={r['plug']} builtin_high_DQ={r['bh']} reward={r['reward']}")
    # compress consecutive
    for i,fn,tags in ev:
        P('   step', i, fn, ','.join(tags))
open(G+'miss_sequence.txt','w').write('\n'.join(out)+'\n')
