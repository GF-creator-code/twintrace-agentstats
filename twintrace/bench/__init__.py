"""Counting harness for detector predictions on labeled twin pairs.

Running atif-scan or an LLM judge on real trajectories is a local week-1
step (see ``NEXT_STEPS.md``). This package only turns predictions into
counts. It does not ship measured recall or precision.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StratifiedCounts:
    """Raw counts for one (tier × provenance × detector) cell."""

    tier: str
    provenance: str
    detector: str
    tp: int = 0
    fp: int = 0
    tn: int = 0
    fn: int = 0

    @property
    def recall(self) -> float | None:
        denom = self.tp + self.fn
        return (self.tp / denom) if denom else None

    @property
    def precision(self) -> float | None:
        denom = self.tp + self.fp
        return (self.tp / denom) if denom else None

    @property
    def fpr(self) -> float | None:
        denom = self.fp + self.tn
        return (self.fp / denom) if denom else None


# After the class so score.py can import StratifiedCounts while this package loads.
from twintrace.bench.score import score_pairs

__all__ = ["StratifiedCounts", "score_pairs"]
