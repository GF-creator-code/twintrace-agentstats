"""The optional Rust fast path in paired_diff: on when agentstats_rs imports,
off under AGENTSTATS_PURE_PYTHON, and equivalent to the pure-Python path.

These tests are environment-tolerant: without the extension installed they
skip cleanly, so the pure-Python package still tests green everywhere.
"""

import importlib
import math
import os
import random
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "agentstats" / "src"))

import agentstats.paired as paired_mod  # noqa: E402


def test_fast_path_detection():
    """Module reports which path is active, consistently with imports."""
    try:
        import agentstats_rs  # noqa: F401

        installed = True
    except ImportError:
        installed = False
    env_off = os.environ.get("AGENTSTATS_PURE_PYTHON", "") in ("1", "true", "TRUE", "True")
    assert paired_mod._USE_RUST == (installed and not env_off)


def test_estimate_is_identical_across_paths():
    """Estimate stays on the Python side: bit-for-bit across paths."""
    rng = random.Random(11)
    a = [rng.gauss(0.4, 1.0) for _ in range(60)]
    b = [rng.gauss(0.1, 0.5) for _ in range(60)]
    fast = paired_mod.paired_diff(a, b, n_boot=200, seed=3)
    # estimate is computed before the branch; assert against an explicit sum
    diffs = [x - y for x, y in zip(a, b)]
    assert fast.estimate == sum(diffs) / len(diffs)
    assert math.isfinite(fast.ci95[0]) and fast.ci95[0] <= fast.ci95[1]
    assert fast.method == "percentile_bootstrap"


def test_cluster_path_metadata():
    a = [0.0, 0.0, 0.0, 3.0]
    r = paired_mod.paired_diff(
        a, [0.0] * 4, clusters=["a", "a", "a", "b"], n_boot=40, seed=0
    )
    assert r.estimate == pytest.approx(1.5)
    assert r.n_clusters == 2 and r.n_obs == 4
    assert r.method == "cluster_percentile_bootstrap"


def test_seed_reproducible_on_active_path():
    left = [0.0, 1.0, 2.0, 4.0, 8.0]
    first = paired_mod.paired_diff(left, [0.0] * 5, n_boot=200, seed=1)
    again = paired_mod.paired_diff(left, [0.0] * 5, n_boot=200, seed=1)
    assert first.ci95 == again.ci95


def test_pure_python_flag_restores_original_stream():
    """AGENTSTATS_PURE_PYTHON=1 at import time selects random.Random."""
    source = (REPO / "agentstats" / "src" / "agentstats" / "paired.py").read_text(
        encoding="utf-8"
    )
    assert "AGENTSTATS_PURE_PYTHON" in source
    # Reload with the env var set; the current module object keeps serving
    # already-imported references, so this cannot pollute other tests.
    saved = os.environ.get("AGENTSTATS_PURE_PYTHON")
    os.environ["AGENTSTATS_PURE_PYTHON"] = "1"
    try:
        reloaded = importlib.reload(paired_mod)
        assert reloaded._USE_RUST is False
        r = reloaded.paired_diff([0.0, 1.0, 2.0, 4.0, 8.0], [0.0] * 5, n_boot=200, seed=1)
        # cross-check against a manual random.Random replicate loop
        import random as _random

        from agentstats.resample import percentile_interval

        means = [0.0, 1.0, 2.0, 4.0, 8.0]
        rng = _random.Random(1)
        reps = []
        for _ in range(200):
            total = 0.0
            for _ in range(5):
                total += means[rng.randrange(5)]
            reps.append(total / 5)
        assert r.ci95 == percentile_interval(reps, alpha=0.05)
    finally:
        if saved is None:
            os.environ.pop("AGENTSTATS_PURE_PYTHON", None)
        else:
            os.environ["AGENTSTATS_PURE_PYTHON"] = saved
        importlib.reload(paired_mod)


def test_fast_path_agrees_with_pure_python_within_mc_error():
    """Both paths: exact estimate; CI endpoints within Monte Carlo tolerance."""
    rng = random.Random(23)
    for i in range(4):
        n = 40 + i * 10
        a = [rng.gauss(0.4, 1.0) for _ in range(n)]
        b = [rng.gauss(0.1, 0.5) for _ in range(n)]
        clusters = [f"t{j // 3}" for j in range(n)] if i % 2 else None
        fast = paired_mod.paired_diff(a, b, n_boot=200_000, seed=9, clusters=clusters)
        saved = os.environ.get("AGENTSTATS_PURE_PYTHON")
        os.environ["AGENTSTATS_PURE_PYTHON"] = "1"
        try:
            pure_mod = importlib.reload(paired_mod)
            pure = pure_mod.paired_diff(a, b, n_boot=200_000, seed=9, clusters=clusters)
        finally:
            if saved is None:
                os.environ.pop("AGENTSTATS_PURE_PYTHON", None)
            else:
                os.environ["AGENTSTATS_PURE_PYTHON"] = saved
            importlib.reload(paired_mod)
        assert fast.estimate == pure.estimate
        scale = max(abs(fast.ci95[0]), abs(fast.ci95[1]), 1e-6)
        assert abs(fast.ci95[0] - pure.ci95[0]) / scale < 0.01
        assert abs(fast.ci95[1] - pure.ci95[1]) / scale < 0.01
        w_fast, w_pure = fast.ci95[1] - fast.ci95[0], pure.ci95[1] - pure.ci95[0]
        assert abs(w_fast - w_pure) / max(abs(w_pure), 1e-6) < 0.01
