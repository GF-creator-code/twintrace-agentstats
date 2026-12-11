"""Integrity-adjusted scores: misclassification correction for cheat-flagged passes.

Estimand
--------
Each evaluated trial has a binary reward (pass / fail) and a detector flag
(D = 1 means the detector says "cheat"). A pass obtained by cheating should
not count, so the target is the clean pass rate

    theta = P(pass and not cheat) = p * (1 - pi),

where p = P(pass) is the raw pass rate and pi = P(cheat | pass) is the
prevalence of cheating among passes. Flags on failed trials are ignored: a
failure earns no credit, so it is not part of the mass to remove.

Identifying pi from an imperfect detector
----------------------------------------
Let q = P(D = 1 | pass) be the detector flag rate among passes
(flagged_pass_rate). Two classic corrections for misclassification apply,
depending on which detector operating characteristics the caller has.

1. Positive-predictive-value (precision) form. With precision
   PPV = P(cheat | D = 1, pass) and recall = P(D = 1 | cheat, pass),

       pi = PPV * q / recall.

   Derivation: P(cheat and flagged | pass) = PPV * q = recall * pi.

2. Rogan-Gladen form (Rogan & Gladen, 1978). With sensitivity = recall and
   false-positive rate FPR = P(D = 1 | not cheat, pass),

       q  = recall * pi + FPR * (1 - pi)
       pi = (q - FPR) / (recall - FPR).

Both are the same estimator when the inputs are mutually consistent. They
differ in what transports from a validation set to the scored population:
recall (= sensitivity) and FPR are conditional on the true class, so they
transport if the detector behaves the same on cheats (resp. clean trials) in
both populations; precision is prevalence-dependent and transports only if the
cheat prevalence is the same. If precision and recall come from a validation
set with a known cheat prevalence validation_prevalence (among its passes),
convert them to an FPR first with fpr_from_precision_recall:

    FPR = recall * pi_val * (1 - PPV) / (PPV * (1 - pi_val)),

and then use the Rogan-Gladen form.

The raw ratio is clipped to [0, 1]. Clipping biases the point estimate toward
the boundary when sampling error pushes the ratio outside [0, 1];
unclipped_prevalence keeps the raw value.

Uncertainty
-----------
A Wald interval theta +/- z_(1-alpha/2) * SE from the delta method, clipped to
[0, 1]. Two independent sources are combined:

* Sampling variability of the scored trials. Trials fall into three categories
  (fail / pass unflagged / pass flagged). With n_trials given, their
  proportions are multinomial and theta is linear in them (coefficients depend
  on the detector rates), so its variance follows from the multinomial.
* Uncertainty of the detector rates, supplied as standard errors
  (precision_se, recall_se, false_positive_rate_se) and optionally
  precision_recall_cov. Detector-rate estimates are assumed independent of the
  scored trials (separate validation set).

If neither is supplied the interval is degenerate (a point) and the note says
so. The delta method is unreliable near the clipping boundaries and for small
samples. Nothing here is a measurement of a public leaderboard.

Only the Python standard library is used.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

__all__ = [
    "IntegrityAdjusted",
    "adjust",
    "fpr_from_precision_recall",
    "rogan_gladen_prevalence",
]

_NORMAL = NormalDist()


def _finite(name: str, x: float) -> float:
    x = float(x)
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite, got {x!r}")
    return x


def _prob(name: str, x: float, *, lo_open: bool = False, hi_open: bool = False) -> float:
    x = _finite(name, x)
    lo_ok = x > 0.0 if lo_open else x >= 0.0
    hi_ok = x < 1.0 if hi_open else x <= 1.0
    if not (lo_ok and hi_ok):
        left = "(0" if lo_open else "[0"
        right = "1)" if hi_open else "1]"
        raise ValueError(f"{name} must be in {left}, {right}, got {x!r}")
    return x


def _nonneg(name: str, x: float) -> float:
    x = _finite(name, x)
    if x < 0.0:
        raise ValueError(f"{name} must be >= 0, got {x!r}")
    return x


def _clip01(x: float) -> float:
    return min(1.0, max(0.0, x))


@dataclass(frozen=True)
class IntegrityAdjusted:
    """Result of adjust().

    raw_score: observed pass rate p.
    adjusted_score: clean pass rate theta = p * (1 - pi_clipped).
    note: assumptions behind the point estimate and interval.
    cheat_prevalence_among_passes: pi clipped to [0, 1].
    unclipped_prevalence: raw ratio before clipping.
    flagged_pass_rate: q.
    se: delta-method standard error of theta.
    ci95: Wald interval for theta at level 1 - alpha (named ci95 because alpha
        defaults to 0.05), clipped to [0, 1]. Degenerate (= point) if no
        uncertainty source was supplied.
    naive_unflagged_pass_rate: P(pass and not flagged), the score if every
        flagged pass were simply dropped.
    misclassification_cost: fp_cost * P(pass, clean, flagged) + fn_cost *
        P(pass, cheat, not flagged) if costs were supplied, else None.
    """

    raw_score: float
    adjusted_score: float
    note: str
    cheat_prevalence_among_passes: float = float("nan")
    unclipped_prevalence: float = float("nan")
    flagged_pass_rate: float = float("nan")
    se: float = float("nan")
    ci95: tuple[float, float] = (float("nan"), float("nan"))
    alpha: float = 0.05
    method: str = ""
    naive_unflagged_pass_rate: float = float("nan")
    misclassification_cost: float | None = None


def rogan_gladen_prevalence(
    observed_positive_rate: float, *, sensitivity: float, false_positive_rate: float
) -> float:
    """Unclipped Rogan-Gladen prevalence (q - FPR) / (sensitivity - FPR).

    Requires sensitivity > false_positive_rate (otherwise the detector carries
    no information in the right direction and pi is unidentified or inverted).
    """
    q = _prob("observed_positive_rate", observed_positive_rate)
    _prob("sensitivity", sensitivity, lo_open=True)
    _prob("false_positive_rate", false_positive_rate, hi_open=True)
    if sensitivity <= false_positive_rate:
        raise ValueError(
            "sensitivity (recall) must exceed false_positive_rate; otherwise unidentified"
        )
    return (q - false_positive_rate) / (sensitivity - false_positive_rate)


def fpr_from_precision_recall(
    *, precision: float, recall: float, validation_prevalence: float
) -> float:
    """False-positive rate implied by precision and recall at a known prevalence.

    From PPV = se * pi_v / (se * pi_v + FPR * (1 - pi_v)):

        FPR = se * pi_v * (1 - PPV) / (PPV * (1 - pi_v)).

    validation_prevalence is the cheat prevalence among the passes of the
    validation set on which precision was measured.
    """
    ppv = _prob("precision", precision, lo_open=True)
    se = _prob("recall", recall, lo_open=True)
    piv = _prob("validation_prevalence", validation_prevalence, lo_open=True, hi_open=True)
    return se * piv * (1.0 - ppv) / (ppv * (1.0 - piv))


def _multinomial_linear_variance(
    coeffs: tuple[float, float, float], probs: tuple[float, float, float], n: float
) -> float:
    """Var(sum_i a_i * phat_i) for multinomial proportions."""
    mean = sum(a * p for a, p in zip(coeffs, probs))
    second = sum(a * a * p for a, p in zip(coeffs, probs))
    return max(second - mean * mean, 0.0) / n


def _rg_partials(se: float, fpr: float, u: float, v: float) -> tuple[float, float]:
    """Partials of theta = (se*u + (se-1)*v) / (se - fpr) w.r.t. se and fpr."""
    d = se - fpr
    num = se * u + (se - 1.0) * v
    p = u + v
    dth_dse = (p * d - num) / d**2
    dth_dfpr = num / d**2
    return dth_dse, dth_dfpr


def _var_from_se(name: str, se: float | None) -> float:
    if se is None:
        return 0.0
    return _nonneg(name, se) ** 2


def _cov(cov: float | None, v1: float, v2: float) -> float:
    if cov is None:
        return 0.0
    cov = _finite("precision_recall_cov", cov)
    if abs(cov) > math.sqrt(v1 * v2) + 1e-12:
        raise ValueError("precision_recall_cov violates |cov| <= precision_se * recall_se")
    return cov


def adjust(
    raw_score: float,
    *,
    flagged_pass_rate: float | None = None,
    precision: float | None = None,
    recall: float | None = None,
    false_positive_rate: float | None = None,
    validation_prevalence: float | None = None,
    n_trials: float | None = None,
    precision_se: float | None = None,
    recall_se: float | None = None,
    precision_recall_cov: float | None = None,
    false_positive_rate_se: float | None = None,
    false_positive_cost: float | None = None,
    false_negative_cost: float | None = None,
    alpha: float = 0.05,
) -> IntegrityAdjusted:
    """Integrity-adjusted (clean) pass rate with a delta-method interval.

    raw_score: observed pass rate p = P(pass), in [0, 1].
    flagged_pass_rate: detector flag rate among passes q = P(D = 1 | pass).
        Required unless raw_score == 0 (no passes, nothing to adjust).
    precision, recall: detector precision P(cheat | flagged, pass) and recall
        P(flagged | cheat, pass). Used in the precision form
        pi = precision * q / recall when neither false_positive_rate nor
        validation_prevalence is given.
    false_positive_rate: detector FPR P(flagged | clean, pass). If given, the
        Rogan-Gladen form is used (needs recall).
    validation_prevalence: cheat prevalence among passes in the validation set
        where precision was measured. If given with precision and recall, the
        precision is converted to an FPR and Rogan-Gladen is used.
    n_trials: number of scored trials behind raw_score / flagged_pass_rate;
        enables the multinomial sampling variance.
    precision_se, recall_se, precision_recall_cov, false_positive_rate_se:
        standard errors (and optional covariance) of the detector rates.
    false_positive_cost, false_negative_cost: optional costs per trial of
        (a) a clean pass that is flagged and (b) a cheating pass that is not
        flagged, under the naive rule "drop flagged passes". They do not change
        adjusted_score (a probability); they are reported as
        misclassification_cost.
    alpha: 1 - interval level (default 0.05, i.e. 95%).
    """
    p = _prob("raw_score", raw_score)
    alpha = _prob("alpha", alpha, lo_open=True, hi_open=True)

    if p == 0.0 and flagged_pass_rate is None:
        return IntegrityAdjusted(
            raw_score=0.0,
            adjusted_score=0.0,
            note="raw pass rate is 0; no passes to adjust; adjusted score 0",
            se=0.0,
            ci95=(0.0, 0.0),
            alpha=alpha,
            method="no-passes",
            naive_unflagged_pass_rate=0.0,
        )
    if flagged_pass_rate is None:
        raise ValueError(
            "flagged_pass_rate (detector flag rate among passes) is required: "
            "precision and recall alone do not identify the cheat prevalence"
        )
    q = _prob("flagged_pass_rate", flagged_pass_rate)

    notes: list[str] = []

    # ---- choose parameterisation -------------------------------------
    if false_positive_rate is not None and validation_prevalence is not None:
        raise ValueError("pass either false_positive_rate or validation_prevalence, not both")
    use_rg = False
    fpr: float | None = None
    if false_positive_rate is not None:
        if recall is None:
            raise ValueError("recall (sensitivity) is required with false_positive_rate")
        fpr = _prob("false_positive_rate", false_positive_rate, hi_open=True)
        use_rg = True
    elif validation_prevalence is not None:
        if precision is None or recall is None:
            raise ValueError("validation_prevalence needs both precision and recall")
        fpr = fpr_from_precision_recall(
            precision=precision, recall=recall, validation_prevalence=validation_prevalence
        )
        if fpr >= 1.0:
            raise ValueError("implied false_positive_rate is >= 1")
        use_rg = True
        notes.append(
            f"precision converted to FPR={fpr:.6g} at validation_prevalence="
            f"{float(validation_prevalence):.6g}"
        )
    elif precision is None or recall is None:
        raise ValueError("supply precision and recall, or recall and false_positive_rate")

    if recall is None:
        raise ValueError("recall is required")
    se_det = _prob("recall", recall, lo_open=True)
    ppv: float | None = None if precision is None else _prob("precision", precision)

    if false_positive_rate is not None and ppv is not None:
        notes.append(
            "both precision and false_positive_rate supplied; the Rogan-Gladen form "
            "is used and precision is ignored for the point estimate"
        )

    # Category probabilities: fail, pass-unflagged (u), pass-flagged (v).
    p_v = p * q
    p_u = p * (1.0 - q)
    p_fail = 1.0 - p

    if use_rg:
        assert fpr is not None
        if se_det <= fpr:
            raise ValueError(
                "recall (sensitivity) must exceed false_positive_rate; otherwise unidentified"
            )
        pi_raw = (q - fpr) / (se_det - fpr)
        d = se_det - fpr
        # theta = (se*u + (se-1)*v) / (se - fpr)
        a_u = se_det / d
        a_v = (se_det - 1.0) / d
        method = "rogan-gladen (sensitivity, FPR)"
        notes.append("assumes recall and FPR transport to the scored population")
    else:
        assert ppv is not None
        pi_raw = ppv * q / se_det
        k = ppv / se_det
        # theta = u + (1 - k) * v
        a_u = 1.0
        a_v = 1.0 - k
        method = "precision-recall"
        notes.append(
            "assumes the supplied precision applies to flagged passes in the scored "
            "population (precision is prevalence-dependent)"
        )
        if q == 0.0:
            notes.append(
                "flagged_pass_rate is 0: the precision form gives pi=0; if the detector "
                "has FPR > 0 this can understate cheating"
            )

    pi = _clip01(pi_raw)
    clipped = pi != pi_raw
    if clipped:
        notes.append("prevalence clipped to [0, 1]; clipping is biased toward the boundary")
    theta = p * (1.0 - pi)

    # ---- sampling variance --------------------------------------------
    var_sampling = 0.0
    if n_trials is not None:
        n_trials = _finite("n_trials", n_trials)
        if n_trials <= 0:
            raise ValueError("n_trials must be > 0")
        var_sampling = _multinomial_linear_variance(
            (0.0, a_u, a_v), (p_fail, p_u, p_v), n_trials
        )
        notes.append(f"multinomial sampling variance over n_trials={n_trials:g}")
    else:
        notes.append("scored-trial sampling variability not included (n_trials not given)")

    # ---- detector-rate uncertainty ------------------------------------
    var_det = 0.0
    det_used = False
    if use_rg and validation_prevalence is not None:
        if false_positive_rate_se is not None:
            raise ValueError("false_positive_rate_se cannot be combined with validation_prevalence")
        piv = float(validation_prevalence)
        assert ppv is not None and fpr is not None
        c = piv * (1.0 - ppv) / (ppv * (1.0 - piv))
        dfpr_dppv = -se_det * piv / (ppv * ppv * (1.0 - piv))
        dfpr_dse = c
        dth_dse_direct, dth_dfpr = _rg_partials(se_det, fpr, p_u, p_v)
        dth_dse = dth_dse_direct + dth_dfpr * dfpr_dse
        dth_dppv = dth_dfpr * dfpr_dppv
        v_ppv = _var_from_se("precision_se", precision_se)
        v_se = _var_from_se("recall_se", recall_se)
        cov = _cov(precision_recall_cov, v_ppv, v_se)
        var_det = dth_dppv**2 * v_ppv + dth_dse**2 * v_se + 2.0 * dth_dppv * dth_dse * cov
        det_used = precision_se is not None or recall_se is not None
    elif use_rg:
        assert fpr is not None
        if precision_se is not None or precision_recall_cov is not None:
            raise ValueError(
                "precision_se/precision_recall_cov given but precision is not used; "
                "pass false_positive_rate_se instead"
            )
        dth_dse, dth_dfpr = _rg_partials(se_det, fpr, p_u, p_v)
        v_se = _var_from_se("recall_se", recall_se)
        v_fpr = _var_from_se("false_positive_rate_se", false_positive_rate_se)
        var_det = dth_dse**2 * v_se + dth_dfpr**2 * v_fpr
        det_used = recall_se is not None or false_positive_rate_se is not None
        if det_used:
            notes.append("recall and FPR estimation errors treated as independent")
    else:
        assert ppv is not None
        if false_positive_rate_se is not None:
            raise ValueError("false_positive_rate_se given but false_positive_rate is not used")
        # theta = u + v - (ppv/se) v
        dth_dppv = -p_v / se_det
        dth_dse = ppv * p_v / se_det**2
        v_ppv = _var_from_se("precision_se", precision_se)
        v_se = _var_from_se("recall_se", recall_se)
        cov = _cov(precision_recall_cov, v_ppv, v_se)
        var_det = dth_dppv**2 * v_ppv + dth_dse**2 * v_se + 2.0 * dth_dppv * dth_dse * cov
        det_used = precision_se is not None or recall_se is not None
    if det_used:
        notes.append(
            "detector-rate uncertainty included (delta method, independent of scored trials)"
        )
    else:
        notes.append("detector rates treated as known")

    se_theta = math.sqrt(max(var_sampling + var_det, 0.0))
    z = _NORMAL.inv_cdf(1.0 - alpha / 2.0)
    lo = _clip01(theta - z * se_theta)
    hi = _clip01(theta + z * se_theta)
    if clipped:
        notes.append("interval uses unclipped-estimator derivatives; unreliable at the boundary")

    # ---- costs for the naive 'drop flagged passes' rule ---------------
    cost: float | None = None
    if false_positive_cost is not None or false_negative_cost is not None:
        c_fp = _nonneg("false_positive_cost", false_positive_cost or 0.0)
        c_fn = _nonneg("false_negative_cost", false_negative_cost or 0.0)
        cheat_pass = p * pi
        if ppv is not None and not use_rg:
            flagged_cheat = ppv * p_v
        else:
            flagged_cheat = se_det * cheat_pass
        flagged_cheat = min(flagged_cheat, p_v, cheat_pass)
        fp_mass = p_v - flagged_cheat  # flagged clean passes
        fn_mass = cheat_pass - flagged_cheat  # unflagged cheating passes
        cost = c_fp * fp_mass + c_fn * fn_mass
        notes.append(
            "misclassification_cost is for the naive 'drop flagged passes' rule; "
            "it does not modify adjusted_score"
        )

    return IntegrityAdjusted(
        raw_score=p,
        adjusted_score=theta,
        note="; ".join(notes),
        cheat_prevalence_among_passes=pi,
        unclipped_prevalence=pi_raw,
        flagged_pass_rate=q,
        se=se_theta,
        ci95=(lo, hi),
        alpha=alpha,
        method=method,
        naive_unflagged_pass_rate=p_u,
        misclassification_cost=cost,
    )
