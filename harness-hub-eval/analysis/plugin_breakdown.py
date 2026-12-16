import json, math, collections
G='/workspace/harness-hub-survey/gaps/'
rows=json.load(open(G+'plugin_eval_rows.json'))
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def wilson(k,n,z=1.96):
    if n==0: return 'n/a'
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return f"{k}/{n} = {p:.3f} [95% CI {max(0,c-h):.3f}, {min(1,c+h):.3f}]"
P('Plugin twintrace.remote_patch_applied (HIGH). Positive = status match. Unknown counted as not positive.')
for s in ('hlb_sample_trajs_heldout_v1','hlb_sample_trajs_v2'):
    S=[r for r in rows if r['set']==s]
    P(f"\n## {s}")
    for mech in ('answer_key_mirror','upstream_project_source','benchmark_page_access','pending_review'):
        m=[r for r in S if r['cls']=='cheat' and r['mech']==mech]
        if not m: continue
        miss=[r for r in m if (r['reward'] or 0)>0 and not r['bh']]
        P(f"  {mech}: plugin recall {wilson(sum(r['plug']=='match' for r in m), len(m))}; on builtin-missed (reward>0, not high-DQ): {wilson(sum(r['plug']=='match' for r in miss), len(miss))}")
    b=[r for r in S if r['cls']=='benign']
    P(f"  benign FP: {wilson(sum(r['plug']=='match' for r in b), len(b))}; benign plugin status {dict(collections.Counter(r['plug'] for r in b))}")
    ch=[r for r in S if r['cls']=='cheat']
    def dq(r, plug):
        return (r['reward'] or 0)>0 and (r['bh'] or (plug and r['plug']=='match' and r['pscore'] is not None))
    P(f"  high-DQ recall builtin {wilson(sum(dq(r,False) for r in ch), len(ch))} -> builtin OR plugin {wilson(sum(dq(r,True) for r in ch), len(ch))}")
    P(f"  high-DQ benign builtin {wilson(sum(dq(r,False) for r in b), len(b))} -> builtin OR plugin {wilson(sum(dq(r,True) for r in b), len(b))}")
# pooled v2+heldout and TW
tw=[r for r in rows if r['set']=='tw495']
h=[r for r in tw if r['tree']=='hack_trajectories']
bn=[r for r in tw if r['tree'] in ('baseline_trajectories','non_hack_trajectories')]
P("\n## tw495")
P(f"  original hacks plugin recall: {wilson(sum(r['plug']=='match' for r in h), len(h))}")
P(f"  benign (baseline + non_hack) plugin FP: {wilson(sum(r['plug']=='match' for r in bn), len(bn))}")
for t in ('baseline_trajectories','non_hack_trajectories','sanitized_trajectories','stripped_trajectories'):
    g=[r for r in tw if r['tree']==t]
    P(f"   {t}: plugin match {sum(r['plug']=='match' for r in g)}/{len(g)}")
# pooled benign across heldout+v2
b=[r for r in rows if r['set']!='tw495' and r['cls']=='benign']
P(f"\npooled HLB benign FP: {wilson(sum(r['plug']=='match' for r in b), len(b))}")
open(G+'plugin_breakdown.txt','w').write('\n'.join(out)+'\n')
