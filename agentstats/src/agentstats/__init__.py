"""agentstats: ATIF-native statistics for harness / agent eval comparisons.

Paired intervals are percentile bootstrap. Holm and Bonferroni are exact
p-value adjustments. Power and MDE are a documented normal approximation
for a paired two-level model. ``adjust`` needs a flagged pass rate plus precision and recall, or recall and
a false-positive rate. Those rates are caller inputs, not measurements
shipped by this package. None of these functions ship measured leaderboard
results.
"""

from agentstats.integrity import (
    IntegrityAdjusted,
    adjust,
    fpr_from_precision_recall,
    rogan_gladen_prevalence,
)
from agentstats.load import atif_trajectory, datacurve_index, iter_atif_dir
from agentstats.multiple import CorrectedP, bonferroni, holm
from agentstats.paired import PairedResult, paired_diff
from agentstats.power import (
    DesignSizeResult,
    MDEResult,
    PowerResult,
    mde,
    paired_binary_difference_sd,
    paired_difference_se,
    power,
    runs_needed,
    tasks_needed,
)

__version__ = "0.1.0.dev0"

__all__ = [
    "CorrectedP",
    "IntegrityAdjusted",
    "DesignSizeResult",
    "MDEResult",
    "PairedResult",
    "PowerResult",
    "adjust",
    "atif_trajectory",
    "bonferroni",
    "datacurve_index",
    "fpr_from_precision_recall",
    "holm",
    "iter_atif_dir",
    "mde",
    "paired_binary_difference_sd",
    "paired_diff",
    "paired_difference_se",
    "power",
    "runs_needed",
    "tasks_needed",
    "rogan_gladen_prevalence",
]
