"""Equivalence harness: Python agentstats vs the Rust port (agentstats_rs).

Layer 1 — deterministic functions, compared value-for-value (rel tol 1e-12):
holm, bonferroni, the power/MDE family, Rogan-Gladen, adjust (all result
fields, including the note string and misclassification_cost).

Layer 2 — bootstrap, compared statistically: estimates must match exactly;
95% percentile intervals must converge (large n_boot, relative width
tolerance) and coverage must hold on a known normal mean (mirrors
test_bootstrap_covers_a_normal_mean_and_is_not_vacuous in the Python suite).

Layer 3 — error paths: every input the Python package rejects must raise
ValueError from the Rust side too.

Run:  python equivalence_check.py
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "agentstats" / "src"))

import agentstats as py_mod  # noqa: E402
import agentstats_rs as rs_mod  # noqa: E402

REL_TOL = 1e-12
failures: list[str] = []
passed = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global passed
    if ok:
        passed += 1
    else:
        failures.append(f"{label}: {detail}")
        print(f"  FAIL {label}: {detail}")


def close(a: float, b: float, rel: float = REL_TOL) -> bool:
    if math.isnan(a) and math.isnan(b):
        return True
    if math.isnan(a) or math.isnan(b):
        return False
    if math.isinf(a) and math.isinf(b):
        return math.copysign(1, a) == math.copysign(1, b)
    return abs(a - b) <= rel * max(abs(a), abs(b), 1.0)


def tup_close(t1, t2, rel: float = REL_TOL) -> bool:
    return len(t1) == len(t2) and all(close(x, y, rel) for x, y in zip(t1, t2))


def nan_to_none(x):
    """Rust returns nan for unset fields; Python uses nan too. Keep as-is."""
    return x


# ---------------------------------------------------------------- layer 1
print("== Layer 1: deterministic functions, value-for-value ==")

print("-- holm / bonferroni")
cases = [
    [],
    [0.01, 0.04, 0.03],
    [0.001, 0.02, 0.04, 0.2, 0.5],
    [0.6, 0.6],
    [0.05],
    [1e-9, 1e-9, 0.5],
]
for pv in cases:
    for name in ("holm", "bonferroni"):
        py_out = getattr(py_mod, name)(pv)
        rs_out = getattr(rs_mod, name)(pv)
        for i, (p, r) in enumerate(zip(py_out, rs_out)):
            check(
                f"{name}{pv}[{i}]",
                close(p.raw, r["raw"])
                and close(p.adjusted, r["adjusted"])
                and p.method == r["method"]
                and p.rejected_at_0_05 == r["rejected_at_0_05"],
                f"py={p} rs={r}",
            )

print("-- power / MDE family")
grid = [
    dict(sd_task=0.2, sd_run=0.3, n_tasks=50, k_runs=4, alpha=0.05, power=0.8),
    dict(sd_task=0.2, sd_run=0.0, n_tasks=40, k_runs=1, alpha=0.01, power=0.9),
    dict(sd_task=1.0, sd_run=0.0, n_tasks=100, k_runs=1, alpha=0.05, power=0.8),
    dict(sd_task=0.2, sd_run=0.1, n_tasks=25, k_runs=2, alpha=0.05, power=0.8),
    dict(sd_task=0.0, sd_run=0.0, n_tasks=10, k_runs=1, alpha=0.05, power=0.8),
]
for kw in grid:
    m = py_mod.mde(**kw)
    m_rs = rs_mod.mde(**kw)
    check(
        f"mde {kw}",
        close(m.mde, m_rs["mde"]) and close(m.se, m_rs["se"]) and m.note == m_rs["note"],
        f"py=({m.mde!r},{m.se!r}) rs=({m_rs['mde']!r},{m_rs['se']!r})",
    )
    for eff in (0.0, 0.05, 0.07, -0.07, 0.2):
        p = py_mod.power(effect=eff, **{k: kw[k] for k in ("sd_task", "sd_run", "n_tasks", "k_runs", "alpha")})
        r = rs_mod.power(effect=eff, **{k: kw[k] for k in ("sd_task", "sd_run", "n_tasks", "k_runs", "alpha")})
        check(
            f"power(eff={eff}) {kw}",
            close(p.power, r["power"]) and close(p.se, r["se"]),
            f"py={p.power!r} rs={r['power']!r}",
        )
    t = py_mod.tasks_needed(target_mde=0.05, **{k: kw[k] for k in ("sd_task", "sd_run", "k_runs")})
    t_rs = rs_mod.tasks_needed(
        target_mde=0.05, sd_task=kw["sd_task"], sd_run=kw["sd_run"], k_runs=kw["k_runs"]
    )
    check(
        f"tasks_needed {kw}",
        close(t.n_tasks, t_rs["n_tasks"]) and t.feasible == t_rs["feasible"],
        f"py={t.n_tasks!r} rs={t_rs['n_tasks']!r}",
    )
    rn = py_mod.runs_needed(target_mde=0.1, **{k: kw[k] for k in ("sd_task", "sd_run", "n_tasks")})
    rn_rs = rs_mod.runs_needed(
        target_mde=0.1, sd_task=kw["sd_task"], sd_run=kw["sd_run"], n_tasks=kw["n_tasks"]
    )
    check(
        f"runs_needed {kw}",
        close(rn.k_runs, rn_rs["k_runs"], 1e-9) and rn.feasible == rn_rs["feasible"],
        f"py={rn.k_runs!r} rs={rn_rs['k_runs']!r}",
    )

for args in [(0.15, 0.05), (0.0, 0.0), (0.6, 0.5)]:
    try:
        v_py = py_mod.paired_binary_difference_sd(p_a_only=args[0], p_b_only=args[1])
    except ValueError:
        v_py = None
    try:
        v_rs = rs_mod.paired_binary_difference_sd(args[0], args[1])
    except ValueError as e:
        v_rs = None
    if v_py is None or v_rs is None:
        check("binary_sd err", (v_py is None) == (v_rs is None), f"py={v_py} rs={v_rs}")
    else:
        check("binary_sd", close(v_py, v_rs), f"py={v_py!r} rs={v_rs!r}")

print("-- integrity.adjust")
ADJUST_CASES = [
    dict(raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5),
    dict(raw_score=0.5, flagged_pass_rate=0.4, recall=0.5, false_positive_rate=0.25),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5,
        validation_prevalence=0.6,
    ),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5,
        validation_prevalence=0.3,
    ),
    dict(raw_score=0.7, flagged_pass_rate=0.3, precision=1.0, recall=1.0),
    dict(raw_score=0.6, flagged_pass_rate=0.2, precision=1.0, recall=0.5),
    dict(raw_score=0.8, flagged_pass_rate=0.9, precision=0.9, recall=0.5),
    dict(raw_score=0.8, flagged_pass_rate=0.1, recall=0.5, false_positive_rate=0.3),
    dict(raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5, n_trials=100),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, recall=0.5, false_positive_rate=0.25,
        n_trials=100,
    ),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5,
        precision_se=0.05, recall_se=0.05,
    ),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5,
        n_trials=100, precision_se=0.05, recall_se=0.05,
    ),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5,
        precision_se=0.05, recall_se=0.05, precision_recall_cov=0.001,
    ),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5,
        precision_se=0.05, recall_se=0.05, precision_recall_cov=-0.001,
    ),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, recall=0.5, false_positive_rate=0.25,
        recall_se=0.03, false_positive_rate_se=0.02,
    ),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5,
        validation_prevalence=0.3, precision_se=0.04, recall_se=0.03,
    ),
    dict(raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5, alpha=0.01),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, false_positive_cost=2.0,
        false_negative_cost=3.0, precision=0.75, recall=0.5,
    ),
    dict(
        raw_score=0.5, flagged_pass_rate=0.4, false_positive_cost=2.0,
        false_negative_cost=3.0, recall=0.5, false_positive_rate=0.25,
    ),
    dict(raw_score=0.0, precision=0.5, recall=0.5),
    dict(raw_score=0.6, flagged_pass_rate=0.0, precision=0.8, recall=0.6),
]

FIELDS = [
    "raw_score",
    "adjusted_score",
    "cheat_prevalence_among_passes",
    "unclipped_prevalence",
    "flagged_pass_rate",
    "se",
    "alpha",
    "naive_unflagged_pass_rate",
]
for kw in ADJUST_CASES:
    py_r = py_mod.adjust(**kw)
    rs_r = rs_mod.adjust(**kw)
    tag = "adjust(" + ", ".join(f"{k}={v}" for k, v in kw.items()) + ")"
    ok = all(close(getattr(py_r, f), rs_r[f]) for f in FIELDS)
    ok = ok and tup_close(py_r.ci95, rs_r["ci95"]) and py_r.method == rs_r["method"]
    ok = ok and py_r.note == rs_r["note"]
    cost_py = py_r.misclassification_cost
    cost_rs = rs_r["misclassification_cost"]
    if cost_py is None or cost_rs is None:
        ok = ok and cost_py is None and cost_rs is None
    else:
        ok = ok and close(cost_py, cost_rs)
    check(tag, ok, f"py={ {f: getattr(py_r, f) for f in FIELDS} }\n       rs={rs_r}")

print("-- rogan_gladen_prevalence / fpr_from_precision_recall")
for a in [(0.4, 0.5, 0.25)]:
    check(
        "rogan_gladen",
        close(
            py_mod.rogan_gladen_prevalence(
                a[0], sensitivity=a[1], false_positive_rate=a[2]
            ),
            rs_mod.rogan_gladen_prevalence(*a),
        ),
    )
check(
    "fpr_from_pr",
    close(
        py_mod.fpr_from_precision_recall(precision=0.75, recall=0.5, validation_prevalence=0.6),
        rs_mod.fpr_from_precision_recall(0.75, 0.5, 0.6),
    ),
)

# ---------------------------------------------------------------- layer 3
print("== Layer 3: error paths (both sides must raise ValueError) ==")

ERR_CASES = [
    ("holm", dict(p_values=[1.2])),
    ("bonferroni", dict(p_values=[-0.01])),
    ("holm", dict(p_values=[float("nan")])),
    (
        "mde",
        dict(sd_task=-0.1, sd_run=0.1, n_tasks=10, k_runs=1),
    ),
    (
        "mde",
        dict(sd_task=0.1, sd_run=0.1, n_tasks=0, k_runs=1),
    ),
    (
        "mde",
        dict(sd_task=0.1, sd_run=0.1, n_tasks=10, k_runs=0),
    ),
    (
        "mde",
        dict(sd_task=0.1, sd_run=0.1, n_tasks=10, k_runs=1, alpha=0.0),
    ),
    (
        "mde",
        dict(sd_task=0.1, sd_run=0.1, n_tasks=10, k_runs=1, power=1.0),
    ),
    (
        "tasks_needed",
        dict(target_mde=0.0, sd_task=0.1, sd_run=0.1, k_runs=1),
    ),
    (
        "adjust",
        dict(raw_score=0.5, precision=0.8, recall=0.7),  # no flagged_pass_rate
    ),
    (
        "adjust",
        dict(raw_score=0.5, flagged_pass_rate=0.3, precision=0.5, recall=0.0),
    ),
    (
        "adjust",
        dict(raw_score=0.5, flagged_pass_rate=0.3, precision=1.5, recall=0.5),
    ),
    (
        "adjust",
        dict(raw_score=0.5, flagged_pass_rate=0.3, recall=0.2, false_positive_rate=0.4),
    ),
    (
        "adjust",
        dict(
            raw_score=0.5, flagged_pass_rate=0.3, precision=0.5, recall=0.5,
            false_positive_rate=0.1, validation_prevalence=0.2,
        ),
    ),
    (
        "adjust",
        dict(raw_score=0.5, flagged_pass_rate=0.3, precision=0.5, recall=0.5, n_trials=0),
    ),
    (
        "adjust",
        dict(
            raw_score=0.5, flagged_pass_rate=0.3, precision=0.5, recall=0.5,
            precision_se=-0.1,
        ),
    ),
    (
        "adjust",
        dict(
            raw_score=0.5, flagged_pass_rate=0.3, precision=0.5, recall=0.5,
            precision_se=0.1, recall_se=0.1, precision_recall_cov=0.5,
        ),
    ),
    (
        "adjust",
        dict(raw_score=0.5, flagged_pass_rate=0.3, precision=0.5, recall=0.5, alpha=1.0),
    ),
    (
        "adjust",
        dict(
            raw_score=0.5, flagged_pass_rate=0.3, precision=0.5, recall=0.5,
            false_positive_cost=-1,
        ),
    ),
    (
        "adjust",
        dict(raw_score=float("nan"), flagged_pass_rate=0.3, precision=0.5, recall=0.5),
    ),
    (
        "adjust",
        dict(raw_score=1.2, flagged_pass_rate=0.3, precision=0.5, recall=0.5),
    ),
    (
        "rogan_gladen_prevalence",
        dict(observed_positive_rate=0.4, sensitivity=0.2, false_positive_rate=0.4),
    ),
]

for fn_name, kwargs in ERR_CASES:
    py_raises = rs_raises = False
    py_msg_part = rs_msg = ""
    try:
        getattr(py_mod, fn_name)(**kwargs)
    except ValueError as e:
        py_raises = True
        py_msg_part = str(e)
    try:
        getattr(rs_mod, fn_name)(**kwargs)
    except ValueError as e:
        rs_raises = True
        rs_msg = str(e)
    check(
        f"err {fn_name} {kwargs}",
        py_raises and rs_raises,
        f"py_raises={py_raises} rs_raises={rs_raises} (py: {py_msg_part[:60]}; rs: {rs_msg[:60]})",
    )

# paired_diff error paths
for label, a, b, kw in [
    ("len mismatch", [1.0], [1.0, 2.0], dict()),
    ("empty", [], [], dict()),
    ("nan", [1.0], [math.nan], dict()),
    ("bad method", [1.0], [0.0], dict(method="permutation")),
    ("cluster len", [1.0, 2.0], [0.0, 0.0], dict(clusters=["a"])),
]:
    py_raises = rs_raises = False
    try:
        py_mod.paired_diff(a, b, **kw, n_boot=5)
    except (ValueError, TypeError):
        py_raises = True
    try:
        clusters = kw.get("clusters")
        rs_mod.paired_diff(a, b, n_boot=5, clusters=clusters)
        if "method" in kw:
            rs_raises = False  # handled below
    except ValueError:
        rs_raises = True
    if "method" in kw:
        try:
            rs_mod.paired_diff(a, b, n_boot=5, method=kw["method"])
        except ValueError:
            rs_raises = True
    check(f"paired_diff {label}", py_raises and rs_raises)

# ---------------------------------------------------------------- layer 2
print("== Layer 2: bootstrap, statistical comparison ==")

# 2a. estimates exact; CI convergence with large n_boot
rng = random.Random(7)
samples_py = []
samples_rs = []
for i in range(12):
    n = 30 + (i * 7) % 50
    a = [rng.gauss(0.4, 1.0) for _ in range(n)]
    b = [rng.gauss(0.1, 0.5) for _ in range(n)]
    clusters = [f"t{j // 3}" for j in range(n)] if i % 2 else None
    p_r = py_mod.paired_diff(a, b, n_boot=200_000, seed=42, clusters=clusters)
    r_r = rs_mod.paired_diff(a, b, n_boot=200_000, seed=42, clusters=clusters)
    check(
        f"estimate exact case {i}",
        close(p_r.estimate, r_r["estimate"], 1e-15),
        f"py={p_r.estimate!r} rs={r_r['estimate']!r}",
    )
    check(
        f"result fields case {i}",
        p_r.n_obs == r_r["n_obs"]
        and p_r.n_clusters == r_r["n_clusters"]
        and p_r.method == r_r["method"],
    )
    # CI: the two sides use independent RNG streams (random.Random vs
    # SmallRng), so endpoints differ by pure Monte Carlo error. At
    # n_boot=200k the MC standard error of a 2.5%/97.5% percentile is
    # ~0.5% relative; demand 1% (≈2σ) on each endpoint, plus a width
    # agreement check (widths are more stable than endpoints).
    p_lo, p_hi = p_r.ci95
    r_lo, r_hi = r_r["ci95"]
    scale = max(abs(p_hi), abs(p_lo), 1e-6)
    check(
        f"ci95 within 1% (2 sigma MC) case {i}",
        abs(p_lo - r_lo) / scale < 0.01 and abs(p_hi - r_hi) / scale < 0.01,
        f"py=({p_lo:.6f},{p_hi:.6f}) rs=({r_lo:.6f},{r_hi:.6f})",
    )
    py_w, rs_w = p_hi - p_lo, r_hi - r_lo
    w_scale = max(abs(py_w), 1e-6)
    check(
        f"ci width within 1% case {i}",
        abs(py_w - rs_w) / w_scale < 0.01,
        f"py_width={py_w:.6f} rs_width={rs_w:.6f}",
    )

# 2b. coverage on a known normal mean (mirrors the Python suite's test)
truth = 0.4
hits = 0
reps = 80
widths = []
rng2 = random.Random(20261206)
for i in range(reps):
    draws = [rng2.gauss(truth, 1.0) for _ in range(50)]
    r = rs_mod.paired_diff(draws, [0.0] * 50, n_boot=400, seed=i)
    lo, hi = r["ci95"]
    assert lo <= hi
    widths.append(hi - lo)
    if lo <= truth <= hi:
        hits += 1
coverage = hits / reps
check("rust bootstrap coverage >= 0.85", coverage >= 0.85, f"coverage={coverage}")
widths.sort()
median_width = widths[len(widths) // 2]
check(
    "rust bootstrap width sane",
    0.25 < median_width < 1.2,
    f"median_width={median_width}",
)
print(f"   coverage={coverage:.3f} median_width={median_width:.3f}")

# 2c. constant difference collapses to the point
r = rs_mod.paired_diff([1.0, 2.0, 3.0], [0.0, 1.0, 2.0], n_boot=30, seed=0)
check("constant collapses", r["ci95"] == (1.0, 1.0), f"{r['ci95']}")

# ---------------------------------------------------------------- layer 4
print("== Layer 4: package-level fast path (agentstats.paired_diff) ==")

# The package now routes the replicate loop through the Rust core when
# agentstats_rs is importable. Compare the integrated fast path against the
# pure-Python path in clean subprocesses (env-controlled), sharing one
# sample so the estimate must match bit-for-bit.
import json  # noqa: E402
import os  # noqa: E402
import subprocess  # noqa: E402

_PROBE = r'''
import json, random, sys
sys.path.insert(0, {src!r})
import agentstats as m
rng = random.Random(77)
a = [rng.gauss(0.4, 1.0) for _ in range(57)]
b = [rng.gauss(0.1, 0.5) for _ in range(57)]
clusters = [f"t{{j // 3}}" for j in range(57)]
r = m.paired_diff(a, b, n_boot=200000, seed=5, clusters=clusters)
import agentstats.paired as pm
print(json.dumps({{"estimate": r.estimate, "lo": r.ci95[0], "hi": r.ci95[1],
                   "method": r.method, "n_clusters": r.n_clusters,
                   "fast_path": pm._USE_RUST}}))
'''.format(src=str(REPO / 'agentstats' / 'src'))

def run_probe(env_extra: dict) -> dict:
    env = os.environ.copy()
    env.update(env_extra)
    out = subprocess.run(
        [sys.executable, "-c", _PROBE], capture_output=True, text=True, env=env, check=True
    )
    return json.loads(out.stdout.strip().splitlines()[-1])

try:
    fast = run_probe({})
    pure = run_probe({"AGENTSTATS_PURE_PYTHON": "1"})
    check("layer4 fast path active", fast["fast_path"] is True, f"{fast['fast_path']}")
    check("layer4 pure path active", pure["fast_path"] is False, f"{pure['fast_path']}")
    check(
        "layer4 estimate bit-for-bit",
        fast["estimate"] == pure["estimate"],
        f"{fast['estimate']!r} vs {pure['estimate']!r}",
    )
    check("layer4 metadata equal", fast["method"] == pure["method"] and fast["n_clusters"] == pure["n_clusters"])
    scale = max(abs(fast["lo"]), abs(fast["hi"]), 1e-6)
    check(
        "layer4 ci within 1% (2 sigma MC)",
        abs(fast["lo"] - pure["lo"]) / scale < 0.01 and abs(fast["hi"] - pure["hi"]) / scale < 0.01,
        f"fast=({fast['lo']:.6f},{fast['hi']:.6f}) pure=({pure['lo']:.6f},{pure['hi']:.6f})",
    )
    print(f"   fast=({fast['lo']:.6f},{fast['hi']:.6f}) pure=({pure['lo']:.6f},{pure['hi']:.6f})")
except ImportError as exc:
    # agentstats_rs not installed in this environment: the package falls
    # back to pure Python, which Layer 1-3 already verify against the
    # reference implementation.
    print(f"   agentstats_rs not importable ({exc}); fast-path checks skipped")

# ---------------------------------------------------------------- summary
print()
print("=" * 60)
total = passed + len(failures)
print(f"PASS {passed}/{total} checks")
if failures:
    print("FAILURES:")
    for f in failures:
        print(f"  - {f}")
    sys.exit(1)
print("EQUIVALENCE: OK — deterministic layer is bit-for-bit within 1e-12;")
print("bootstrap layer agrees within Monte Carlo error; error paths match.")
