"""Small resampling helpers shared by interval estimators.

The percentile used here is the linear (Hyndman–Fan type 7) sample quantile,
the same convention as NumPy's default ``percentile``. It is a Monte Carlo
summary of whatever replicates the caller supplies, not a BCa interval and
not an exact confidence interval.
"""

from __future__ import annotations

import math
from typing import Sequence


def percentile(sorted_values: Sequence[float], p: float) -> float:
    """Linear interpolation quantile of an already sorted sample."""
    if not sorted_values:
        raise ValueError("percentile requires at least one value")
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"p must be in [0, 1], got {p}")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    k = (len(sorted_values) - 1) * p
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return float(sorted_values[lo])
    weight = k - lo
    return float(sorted_values[lo]) * (1.0 - weight) + float(sorted_values[hi]) * weight


def percentile_interval(samples: Sequence[float], *, alpha: float = 0.05) -> tuple[float, float]:
    """Two-sided central percentile interval at level ``1 - alpha``."""
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    ordered = sorted(float(x) for x in samples)
    return percentile(ordered, alpha / 2.0), percentile(ordered, 1.0 - alpha / 2.0)
