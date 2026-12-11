"""Holm and Bonferroni adjustments for a family of p-values.

Both procedures are exact algebraic adjustments of the supplied p-values
(Holm 1979 step-down; Bonferroni). They do not estimate anything from raw
scores and they are not approximations. ``rejected_at_0_05`` is
``adjusted <= 0.05``.

Ties keep the original input order (Python's stable sort). On a tie in
source strength is not relevant here; equal p-values receive adjustments
consistent with that stable order and the running-maximum step-down rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class CorrectedP:
    raw: float
    adjusted: float
    method: str
    rejected_at_0_05: bool


def _as_p_values(p_values: Sequence[float]) -> list[float]:
    out: list[float] = []
    for p in p_values:
        value = float(p)
        if value != value or value < 0.0 or value > 1.0:  # NaN or outside [0, 1]
            raise ValueError(f"p-value out of [0, 1]: {p!r}")
        out.append(value)
    return out


def holm(p_values: Sequence[float]) -> list[CorrectedP]:
    """Holm–Bonferroni step-down adjusted p-values, in input order.

    For the ordered values ``p_(1) <= ... <= p_(n)``,

        adj_(i) = max_{j <= i} min(1, (n - j + 1) * p_(j)).

    Holm adjusted p-values are less than or equal to the Bonferroni
    adjustment of the same raw p-value.
    """
    raw = _as_p_values(p_values)
    n = len(raw)
    order = sorted(range(n), key=lambda i: raw[i])
    adjusted = [0.0] * n
    running = 0.0
    for rank, i in enumerate(order):
        factor = n - rank
        cand = min(1.0, raw[i] * factor)
        running = max(running, cand)
        adjusted[i] = running
    return [
        CorrectedP(
            raw=raw[i],
            adjusted=adjusted[i],
            method="holm",
            rejected_at_0_05=adjusted[i] <= 0.05,
        )
        for i in range(n)
    ]


def bonferroni(p_values: Sequence[float]) -> list[CorrectedP]:
    """Bonferroni adjusted p-values: ``min(1, n * p)``, in input order."""
    raw = _as_p_values(p_values)
    n = len(raw)
    adjusted = [min(1.0, p * n) for p in raw]
    return [
        CorrectedP(
            raw=raw[i],
            adjusted=adjusted[i],
            method="bonferroni",
            rejected_at_0_05=adjusted[i] <= 0.05,
        )
        for i in range(n)
    ]
