"""Power and minimum detectable effect (MDE) for paired, task-clustered comparisons.

Design being analysed
---------------------
Two systems (harnesses / agents) A and B are evaluated on the **same**
`n_tasks` tasks, with `k_runs` runs of each system per task. Runs are paired
within a task (run r of A with run r of B; if runs are not naturally paired,
pair them by index or use the task-level means). Let

    D[t, r] = score_A[t, r] - score_B[t, r]

be the paired difference for task t, run r. Scores may be continuous or binary
(0/1); for binary scores the mean of D is the difference in success
proportions, so the same formulas cover paired proportions.

Two-level (random-effects) model for the paired difference:

    D[t, r] = delta + u[t] + e[t, r],
    Var(u[t]) = sd_task**2      (between-task variance of the paired difference)
    Var(e[t, r]) = sd_run**2    (within-task, run-to-run variance of the paired difference)

with u and e independent. The estimator is the mean of the per-task mean
differences (equal weight per task). Its standard error is

    SE = sqrt(sd_task**2 / n_tasks + sd_run**2 / (n_tasks * k_runs)).

Important: `sd_task` and `sd_run` are standard deviations **of the paired
difference**, not of a single system's score. There is therefore no extra
sqrt(2) factor. If you only know a per-system SD `s` and the within-task
correlation rho between A and B, convert with
`sd_diff = s * sqrt(2 * (1 - rho))` (rho = 0 for independent runs).

Test and approximation
----------------------
Two-sided Wald (normal / z) test of H0: delta = 0 at level `alpha`, rejecting
when |estimate| > z_{1-alpha/2} * SE. The variance components are treated as
known (plug-in). For small `n_tasks` a t reference distribution would be more
conservative; that is not implemented here.

The MDE returned by :func:`mde` uses the conventional closed form

    MDE = (z_{1-alpha/2} + z_{power}) * SE,

which ignores the tiny probability of rejecting in the direction opposite to
the true effect. :func:`power` returns the exact two-sided normal power
(both tails), so power at the conventional MDE is very slightly above the
target (about 1e-6 higher at alpha=0.05, power=0.8).

Only the Python standard library is used (`statistics.NormalDist`).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from statistics import NormalDist

__all__ = [
    "MDEResult",
    "PowerResult",
    "DesignSizeResult",
    "paired_difference_se",
    "paired_binary_difference_sd",
    "mde",
    "power",
    "tasks_needed",
    "runs_needed",
]

_NORMAL = NormalDist()

_NOTE = (
    "two-sided normal (z) approximation; sd_task/sd_run are SDs of the paired "
    "difference; variance components treated as known"
)


def _check_nonneg(name: str, x: float) -> float:
    x = float(x)
    if not math.isfinite(x) or x < 0:
        raise ValueError(f"{name} must be a finite number >= 0, got {x!r}")
    return x


def _check_positive(name: str, x: float) -> float:
    x = float(x)
    if not math.isfinite(x) or x <= 0:
        raise ValueError(f"{name} must be a finite number > 0, got {x!r}")
    return x


def _check_open_unit(name: str, x: float) -> float:
    x = float(x)
    if not math.isfinite(x) or not (0.0 < x < 1.0):
        raise ValueError(f"{name} must be strictly between 0 and 1, got {x!r}")
    return x


def _z_multiplier(alpha: float, power_: float) -> float:
    """z_{1-alpha/2} + z_{power} for the conventional two-sided MDE."""
    alpha = _check_open_unit("alpha", alpha)
    power_ = _check_open_unit("power", power_)
    return _NORMAL.inv_cdf(1.0 - alpha / 2.0) + _NORMAL.inv_cdf(power_)


@dataclass(frozen=True)
class MDEResult:
    mde: float
    alpha: float
    power: float
    n_tasks: int
    k_runs: int
    note: str
    se: float = float("nan")


@dataclass(frozen=True)
class PowerResult:
    power: float
    effect: float
    se: float
    alpha: float
    n_tasks: int
    k_runs: int
    note: str


@dataclass(frozen=True)
class DesignSizeResult:
    """Smallest real-valued design size achieving `target_mde`.

    `n_tasks` / `k_runs` may be non-integer; round **up** for a usable
    design. `feasible` is False (and the solved size is `inf`) when no
    finite value of the solved quantity reaches the target, e.g. when the
    between-task variance alone already exceeds the allowed SE.
    """

    n_tasks: float
    k_runs: float
    target_mde: float
    alpha: float
    power: float
    feasible: bool
    note: str


def paired_difference_se(
    *,
    sd_task: float,
    sd_run: float,
    n_tasks: float,
    k_runs: float,
) -> float:
    """Standard error of the mean paired task-level difference.

    SE = sqrt(sd_task**2 / n_tasks + sd_run**2 / (n_tasks * k_runs)).

    `sd_task`: between-task SD of the paired difference (task random effect).
    `sd_run`: within-task, run-to-run SD of the paired difference.
    """
    sd_task = _check_nonneg("sd_task", sd_task)
    sd_run = _check_nonneg("sd_run", sd_run)
    n_tasks = _check_positive("n_tasks", n_tasks)
    k_runs = _check_positive("k_runs", k_runs)
    return math.sqrt(sd_task**2 / n_tasks + sd_run**2 / (n_tasks * k_runs))


def paired_binary_difference_sd(*, p_a_only: float, p_b_only: float) -> float:
    """SD of one paired difference of binary (0/1) outcomes.

    For a single paired run let D = A - B in {-1, 0, 1}, with
    `p_a_only` = P(A=1, B=0) and `p_b_only` = P(A=0, B=1). Then
    E[D] = p_a_only - p_b_only, E[D**2] = p_a_only + p_b_only, so

        Var(D) = (p_a_only + p_b_only) - (p_a_only - p_b_only)**2.

    This is the marginal (total) SD of D. With one run per task and no
    separate task component, pass it as `sd_task` with `sd_run=0` (or
    vice versa). With repeated runs it mixes between- and within-task
    variation; split it into variance components only if you have estimated
    them.
    """
    p_a_only = _check_nonneg("p_a_only", p_a_only)
    p_b_only = _check_nonneg("p_b_only", p_b_only)
    if p_a_only > 1.0 or p_b_only > 1.0 or p_a_only + p_b_only > 1.0 + 1e-12:
        raise ValueError("p_a_only and p_b_only must be probabilities summing to <= 1")
    var = (p_a_only + p_b_only) - (p_a_only - p_b_only) ** 2
    return math.sqrt(max(var, 0.0))


def mde(
    *,
    sd_task: float,
    sd_run: float,
    n_tasks: int,
    k_runs: int,
    alpha: float = 0.05,
    power: float = 0.8,
) -> MDEResult:
    """Two-sided minimum detectable effect for a paired task-mean difference.

    Conventional normal-approximation formula

        MDE = (z_{1-alpha/2} + z_{power}) * SE,
        SE  = sqrt(sd_task**2 / n_tasks + sd_run**2 / (n_tasks * k_runs)).

    Assumptions: balanced design (same tasks for both systems, `k_runs`
    paired runs per task); two-level random-effects model on the paired
    difference (see module docstring); variance components known; sampling
    distribution of the mean difference approximately normal (large
    `n_tasks`). `sd_task` and `sd_run` are SDs of the **paired
    difference**; no sqrt(2) factor is applied. Applies to paired means and,
    with binary scores, to paired differences in proportions.

    The result is on the scale of the outcome difference (e.g. proportion
    points if scores are 0/1).
    """
    mult = _z_multiplier(alpha, power)
    se = paired_difference_se(
        sd_task=sd_task, sd_run=sd_run, n_tasks=n_tasks, k_runs=k_runs
    )
    return MDEResult(
        mde=mult * se,
        alpha=alpha,
        power=power,
        n_tasks=n_tasks,
        k_runs=k_runs,
        note=_NOTE + "; conventional MDE (opposite-tail rejection ignored)",
        se=se,
    )


def power(
    *,
    effect: float,
    sd_task: float,
    sd_run: float,
    n_tasks: int,
    k_runs: int,
    alpha: float = 0.05,
) -> PowerResult:
    """Exact two-sided normal power for a true paired difference `effect`.

    With lambda = |effect| / SE and z = z_{1-alpha/2},

        power = Phi(lambda - z) + Phi(-lambda - z).

    The second term is the probability of rejecting in the direction opposite
    to the true effect. At `effect=0` the power equals `alpha`. Same
    design assumptions as :func:`mde`. `effect` may be negative (the
    absolute value is used).
    """
    alpha = _check_open_unit("alpha", alpha)
    effect = float(effect)
    if not math.isfinite(effect):
        raise ValueError(f"effect must be finite, got {effect!r}")
    se = paired_difference_se(
        sd_task=sd_task, sd_run=sd_run, n_tasks=n_tasks, k_runs=k_runs
    )
    z = _NORMAL.inv_cdf(1.0 - alpha / 2.0)
    if se == 0.0:
        p = 1.0 if effect != 0.0 else alpha
    else:
        lam = abs(effect) / se
        p = _NORMAL.cdf(lam - z) + _NORMAL.cdf(-lam - z)
    return PowerResult(
        power=min(1.0, max(0.0, p)),
        effect=effect,
        se=se,
        alpha=alpha,
        n_tasks=n_tasks,
        k_runs=k_runs,
        note=_NOTE + "; exact two-sided normal power (both tails)",
    )


def tasks_needed(
    *,
    target_mde: float,
    sd_task: float,
    sd_run: float,
    k_runs: float,
    alpha: float = 0.05,
    power: float = 0.8,
) -> DesignSizeResult:
    """Number of tasks needed to reach `target_mde` with `k_runs` paired runs per task.

    Inverting MDE = mult * SE with mult = z_{1-alpha/2} + z_{power}:

        n_tasks = (sd_task**2 + sd_run**2 / k_runs) / (target_mde / mult)**2.

    Returns a real-valued size; round up. Always feasible for target_mde > 0
    (returns 0 when both SDs are 0).
    """
    mult = _z_multiplier(alpha, power)
    target_mde = _check_positive("target_mde", target_mde)
    sd_task = _check_nonneg("sd_task", sd_task)
    sd_run = _check_nonneg("sd_run", sd_run)
    k_runs = _check_positive("k_runs", k_runs)
    se_allowed_sq = (target_mde / mult) ** 2
    n = (sd_task**2 + sd_run**2 / k_runs) / se_allowed_sq
    return DesignSizeResult(
        n_tasks=n,
        k_runs=k_runs,
        target_mde=target_mde,
        alpha=alpha,
        power=power,
        feasible=True,
        note=_NOTE + "; real-valued task count, round up",
    )


def runs_needed(
    *,
    target_mde: float,
    sd_task: float,
    sd_run: float,
    n_tasks: float,
    alpha: float = 0.05,
    power: float = 0.8,
) -> DesignSizeResult:
    """Paired runs per task needed to reach `target_mde` with `n_tasks` tasks.

    Inverting the SE formula:

        k_runs = (sd_run**2 / n_tasks) / ((target_mde / mult)**2 - sd_task**2 / n_tasks).

    If the between-task term sd_task**2 / n_tasks already exceeds the allowed
    SE**2, no number of runs suffices: `feasible=False` and `k_runs=inf`.
    If it is exactly equal and sd_run == 0, the target is met for any k and
    k_runs=1 is returned. If sd_run == 0 and the task term is below the
    budget, runs do not matter and k_runs=1 is returned. Real-valued; round up.
    """
    mult = _z_multiplier(alpha, power)
    target_mde = _check_positive("target_mde", target_mde)
    sd_task = _check_nonneg("sd_task", sd_task)
    sd_run = _check_nonneg("sd_run", sd_run)
    n_tasks = _check_positive("n_tasks", n_tasks)
    budget = (target_mde / mult) ** 2 - sd_task**2 / n_tasks
    if sd_run == 0.0:
        feasible = budget >= 0.0
        k = 1.0 if feasible else math.inf
    elif budget <= 0.0:
        feasible = False
        k = math.inf
    else:
        feasible = True
        k = (sd_run**2 / n_tasks) / budget
    return DesignSizeResult(
        n_tasks=n_tasks,
        k_runs=k,
        target_mde=target_mde,
        alpha=alpha,
        power=power,
        feasible=feasible,
        note=_NOTE + "; real-valued runs per task, round up",
    )
