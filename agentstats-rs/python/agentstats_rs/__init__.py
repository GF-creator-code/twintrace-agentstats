"""agentstats-rs: Rust port of twintrace-agentstats' ``agentstats`` package.

Drop-in surface for the computational core: ``paired_diff``, ``holm``,
``bonferroni``, the power/MDE family, and integrity adjustment. Returns
plain dicts keyed exactly like the Python dataclass fields.

Not ported (kept in pure Python by design): the ATIF/Harbor JSON readers
in ``agentstats.load`` — they are IO-bound path handling, not statistics.

One deliberate difference: bootstrap replicate streams differ from Python's
``random.Random(seed)`` (no portable equivalent exists). Both implement the
same percentile bootstrap; point estimates are exact, intervals agree within
Monte Carlo error. See ``equivalence_check.py`` in the repo root.
"""

from ._native import (  # noqa: F401
    adjust_fn as adjust,
    bonferroni,
    bootstrap_percentile_interval,
    fpr_from_precision_recall,
    holm,
    mde_fn as mde,
    paired_binary_difference_sd,
    paired_difference_se,
    paired_diff,
    percentile_interval,
    power_fn as power,
    rogan_gladen_prevalence,
    runs_needed_fn as runs_needed,
    tasks_needed_fn as tasks_needed,
)

__all__ = [
    "adjust",
    "bonferroni",
    "bootstrap_percentile_interval",
    "fpr_from_precision_recall",
    "holm",
    "mde",
    "paired_binary_difference_sd",
    "paired_difference_se",
    "paired_diff",
    "percentile_interval",
    "power",
    "rogan_gladen_prevalence",
    "runs_needed",
    "tasks_needed",
]

__version__ = "0.1.0"
