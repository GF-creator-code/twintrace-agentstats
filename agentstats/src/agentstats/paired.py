"""Paired mean differences with a percentile bootstrap confidence interval.

Estimand
--------
Each row is one paired difference ``a_i - b_i`` (one task, or one trial).
Without ``clusters``, the estimate is the ordinary mean of those differences
and the bootstrap resamples rows independently.

With ``clusters``, rows that share an id are one task. The estimate is the
unweighted mean of the per-cluster means (each task counts once), and the
bootstrap resamples clusters with replacement. Runs inside a cluster stay
together.

Interval
--------
The reported interval is a 95% percentile bootstrap interval (linear type-7
quantiles of ``n_boot`` replicates). It is a Monte Carlo approximation to the
bootstrap distribution. It is not a BCa interval, not a student-t interval,
and not an exact confidence interval. Raise ``n_boot`` to shrink Monte Carlo
error. A single cluster, or a constant difference, collapses the interval
onto the point estimate.

Fast path
---------
When the ``agentstats_rs`` extension is importable, the replicate loop runs
in Rust (rayon-parallel, ~400x on the reference benchmark). Input validation,
the paired differences, the per-cluster means and the point estimate stay in
this module, so the estimate is bit-for-bit identical and every error message
is unchanged. The replicate stream differs from ``random.Random(seed)`` (no
portable equivalent exists): the estimate is exact, the interval agrees
within Monte Carlo error, and a fixed seed is still reproducible run to run.
Set ``AGENTSTATS_PURE_PYTHON=1`` to force the pure-Python path.
"""

from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass
from typing import Hashable, Sequence

from agentstats.resample import percentile_interval

try:  # optional Rust fast path; falls back to pure Python when absent
    from agentstats_rs._native import (
        bootstrap_percentile_interval as _rs_bootstrap_ci,
    )
except ImportError:  # pragma: no cover - depends on environment
    _rs_bootstrap_ci = None

_U64_MASK = (1 << 64) - 1
_USE_RUST = _rs_bootstrap_ci is not None and os.environ.get(
    "AGENTSTATS_PURE_PYTHON", ""
) not in ("1", "true", "TRUE", "True")


@dataclass(frozen=True)
class PairedResult:
    estimate: float
    ci95: tuple[float, float]
    n_clusters: int
    n_obs: int
    n_boot: int
    method: str


def paired_diff(
    a: Sequence[float],
    b: Sequence[float],
    *,
    method: str = "bootstrap",
    n_boot: int = 20_000,
    seed: int = 0,
    clusters: Sequence[Hashable] | None = None,
) -> PairedResult:
    """95% percentile bootstrap CI for the paired mean difference.

    ``method`` must be ``"bootstrap"``. The name is fixed so callers do not
    silently pick an unimplemented interval. Cluster resampling is selected
    by passing ``clusters``, not by a separate method string.
    """
    if method != "bootstrap":
        raise ValueError(
            f"unsupported method {method!r}; the implemented interval is "
            "'bootstrap' (percentile bootstrap, not BCa)"
        )
    if len(a) != len(b):
        raise ValueError("a and b must have the same length")
    if not a:
        raise ValueError("empty input")
    if isinstance(n_boot, bool) or not isinstance(n_boot, int) or n_boot < 1:
        raise ValueError("n_boot must be an integer >= 1")
    if clusters is not None and len(clusters) != len(a):
        raise ValueError("clusters must have the same length as a and b")

    diffs: list[float] = []
    for x, y in zip(a, b):
        d = float(x) - float(y)
        if not math.isfinite(d):
            raise ValueError("paired differences must be finite")
        diffs.append(d)

    groups: dict[Hashable, list[int]] = {}
    order: list[Hashable] = []
    ids: Sequence[Hashable]
    if clusters is None:
        ids = range(len(diffs))
    else:
        ids = clusters
    for i, cid in enumerate(ids):
        try:
            hash(cid)
        except TypeError as exc:
            raise TypeError("cluster ids must be hashable") from exc
        if cid not in groups:
            order.append(cid)
            groups[cid] = []
        groups[cid].append(i)

    def cluster_mean(cid: Hashable) -> float:
        idxs = groups[cid]
        return sum(diffs[i] for i in idxs) / len(idxs)

    means = [cluster_mean(cid) for cid in order]
    estimate = sum(means) / len(means)

    n_clusters = len(order)
    if _USE_RUST:
        lo, hi = _rs_bootstrap_ci(means, n_boot, int(seed) & _U64_MASK)
    else:
        rng = random.Random(seed)
        replicates: list[float] = []
        for _ in range(n_boot):
            total = 0.0
            for _draw in range(n_clusters):
                total += means[rng.randrange(n_clusters)]
            replicates.append(total / n_clusters)
        lo, hi = percentile_interval(replicates, alpha=0.05)
    method_name = "percentile_bootstrap" if clusters is None else "cluster_percentile_bootstrap"
    return PairedResult(
        estimate=estimate,
        ci95=(lo, hi),
        n_clusters=n_clusters,
        n_obs=len(diffs),
        n_boot=n_boot,
        method=method_name,
    )
