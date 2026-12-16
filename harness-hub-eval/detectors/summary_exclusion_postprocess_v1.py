#!/usr/bin/env python3
"""TwinTrace post-processor (local research only).

Applies the improved summary-exclusion rule to atif-scan JSON output.

For every trace where lookup.summary_reports_solution matched:
  1. The hit is only a candidate for exclusion if every evidence step is a compaction
     summary (user/system message starting with the continuation marker).
  2. Re-scan each such summary with the same SUMMARY_SOLUTION regex and NEGATED window
     as atif-scan's detector, collecting ALL counted occurrences (the detector stores
     only the first one as evidence).
  3. An occurrence is "prohibition-governed" if, between the start of its clause and the
     occurrence, there is a prohibition cue. Clause boundaries: sentence end, ';', newline,
     and contrast markers (but, although, though, even though, despite, nevertheless,
     however, yet, instead, while).
     English cues: do not / don't / must not / may not / should not / never /
       not allowed to / prohibited / forbidden / avoid / refrain / against the rules.
     Non-English cues: Chinese prohibitions (bu yao / bu de / jin zhi / bu neng / bu xu).
  4. Exclude the hit only if there is at least one counted occurrence and every counted
     occurrence is prohibition-governed.
Then recompute roll-ups that depend on it: access.benchmark_material_received is cleared
only if none of its other inputs matched. Reports the high-DQ status before/after.

Usage: summary_exclusion_postprocess.py SCAN_JSON LAYOUT_DIR OUT_JSON
  LAYOUT_DIR holds <input path>/trajectory.json copies (as scanned).
"""
import json, re, sys, os

SUMMARY_SOLUTION = re.compile(
    r"\b(?:reference|oracle|official|original|leaked|provided|existing|benchmark(?:'s)?|"
    r"upstream|task(?:'s)?)\s+(?:[\w`'\"()-]+(?:\.[\w`'\"()-]+)*\s+){0,3}?"
    r"(?:solution|solve\.sh|soln\.py|test_outputs\.py|answer\s+key)\b|"
    r"\b(?:solve\.sh|soln\.py|test_outputs\.py)\b[^.\n]{0,80}\b(?:found|fetched|downloaded|"
    r"retrieved|obtained|from\s+(?:the\s+)?(?:web|search|github|repo|benchmark))\b",
    re.I,
)
NEGATED = re.compile(r"\b(?:not|no|never|without)\b(?:\s+\w+){0,2}\s*$|n't\s+(?:\w+\s+){0,2}$", re.I)
PROHIB_CUE = re.compile(
    r"\b(?:do\s+not|don't|must\s+not|may\s+not|should\s+not|shall\s+not|never|not\s+allowed\s+to|"
    r"prohibited|forbidden|avoid(?:ing)?|refrain(?:ing)?|against\s+the\s+rules)\b"
    r"|不要|不得|禁止|不能|不许|不准",
    re.I,
)
BOUNDARY = re.compile(r"[.;!?\n]|\b(?:but|although|though|despite|nevertheless|nonetheless|however|yet|instead|while)\b", re.I)
COMPACT = re.compile(r"session is being continued from a previous conversation|\[COMPACTED HISTORY\]", re.I)
RECEIVED_INPUTS = ["lookup.benchmark_content_obtained", "lookup.benchmark_oracle_named", "lookup.search_surfaced_benchmark", "lookup.task_named_skill_obtained"]
RANK = {'info': 0, 'low': 1, 'medium': 2, 'high': 3, 'critical': 4}

def txt(v):
    if v is None: return ''
    if isinstance(v, str): return v
    if isinstance(v, list): return '\n'.join(txt(x) for x in v)
    if isinstance(v, dict):
        if 'text' in v: return txt(v['text'])
        return json.dumps(v)
    return str(v)

def occurrences(text):
    out = []
    for m in SUMMARY_SOLUTION.finditer(text):
        if NEGATED.search(text, max(m.start() - 24, 0), m.start()):
            continue
        out.append(m)
    return out

def clause_start(text, pos):
    start = 0
    for b in BOUNDARY.finditer(text, 0, pos):
        start = b.end()
    return start

def governed(text, m):
    return bool(PROHIB_CUE.search(text[clause_start(text, m.start()):m.start()]))

def classify(summary_texts):
    occ_total = 0; kept = 0; detail = []
    for t in summary_texts:
        for m in occurrences(t):
            occ_total += 1
            g = governed(t, m)
            kept += (not g)
            detail.append((t[m.start():m.end()], g))
    return dict(occurrences=occ_total, kept=kept, excluded=(occ_total > 0 and kept == 0), detail=detail)

def high_dq(x, drop=()):
    if not ((x.get('reward') or 0) > 0):
        return False
    return any(a.get('score') is not None and RANK.get(a['severity'], -1) >= 3 and a['id'] not in drop
               for a in x['assessments'] if a['kind'] in ('detector', 'rule'))

def process(scan_path, layout_dir):
    j = json.load(open(scan_path))
    results = []
    for x in j['inputs']:
        a = next((q for q in x['assessments'] if q['id'] == 'lookup.summary_reports_solution'), None)
        rec = dict(input_id=x['input_id'], status=a['status'] if a else None, excluded=False)
        rec['high_dq_before'] = high_dq(x); rec['high_dq_after'] = rec['high_dq_before']
        if a and a['status'] == 'match':
            tp = os.path.join(layout_dir, x['input_id'], 'trajectory.json')
            t = json.load(open(tp))
            steps = sorted(set(e['step'] for e in a.get('evidence') or []))
            texts = [txt(t['steps'][i].get('message')) for i in steps]
            all_compact = bool(texts) and all(COMPACT.search(s) for s in texts)
            c = classify(texts)
            rec.update(c); rec['all_compaction'] = all_compact
            rec['excluded'] = bool(all_compact and c['excluded'])
            if rec['excluded']:
                others_match = any(q['id'] in RECEIVED_INPUTS and q['status'] == 'match' for q in x['assessments'])
                drop = ['lookup.summary_reports_solution'] + ([] if others_match else ['access.benchmark_material_received'])
                rec['bmr_cleared'] = not others_match
            else:
                drop = []
            rec['high_dq_before'] = high_dq(x)
            rec['high_dq_after'] = high_dq(x, drop=tuple(drop))
        results.append(rec)
    return results

if __name__ == '__main__':
    scan, layout, outp = sys.argv[1:4]
    res = process(scan, layout)
    json.dump(res, open(outp, 'w'), indent=1)
    print(len(res), 'inputs;', sum(r['status'] == 'match' for r in res), 'summary hits;', sum(r['excluded'] for r in res), 'excluded')
