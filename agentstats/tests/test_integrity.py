"""Tests for agentstats.integrity (arbitrary numbers, no measured detector rates)."""

import math
from statistics import NormalDist

import pytest

from agentstats.integrity import adjust, fpr_from_precision_recall, rogan_gladen_prevalence

Z = NormalDist().inv_cdf(0.975)


def test_precision_recall_point_estimate_hand_checked():
    # pi = PPV * q / recall = 0.75 * 0.4 / 0.5 = 0.6 ; theta = 0.5 * (1 - 0.6) = 0.2
    r = adjust(0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5)
    assert r.cheat_prevalence_among_passes == pytest.approx(0.6)
    assert r.adjusted_score == pytest.approx(0.2)
    assert r.raw_score == 0.5
    assert r.method == "precision-recall"
    assert r.naive_unflagged_pass_rate == pytest.approx(0.3)


def test_rogan_gladen_matches_precision_form_when_consistent():
    # FPR = 0.25 is consistent with PPV = 0.75, recall = 0.5 at pi = 0.6
    rg = adjust(0.5, flagged_pass_rate=0.4, recall=0.5, false_positive_rate=0.25)
    pr = adjust(0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5)
    assert rg.adjusted_score == pytest.approx(pr.adjusted_score)
    assert rg.adjusted_score == pytest.approx(0.2)
    assert rg.method.startswith("rogan-gladen")
    assert rogan_gladen_prevalence(0.4, sensitivity=0.5, false_positive_rate=0.25) == pytest.approx(0.6)


def test_perfect_detector_removes_exactly_flagged_passes():
    # precision = recall = 1 -> pi = q, theta = P(pass and not flagged)
    r = adjust(0.7, flagged_pass_rate=0.3, precision=1.0, recall=1.0)
    assert r.adjusted_score == pytest.approx(0.7 * 0.7)
    assert r.adjusted_score == pytest.approx(r.naive_unflagged_pass_rate)


def test_imperfect_recall_inflates_estimated_cheating():
    # all flags are cheats (precision 1) but only half of cheats are flagged:
    # pi = 0.2 / 0.5 = 0.4 > q = 0.2
    r = adjust(0.6, flagged_pass_rate=0.2, precision=1.0, recall=0.5)
    assert r.cheat_prevalence_among_passes == pytest.approx(0.4)
    assert r.adjusted_score == pytest.approx(0.36)
    assert r.adjusted_score < r.naive_unflagged_pass_rate


def test_validation_prevalence_conversion():
    # FPR = se * piv (1-PPV) / (PPV (1-piv)) = 0.5*0.6*0.25/(0.75*0.4) = 0.25
    assert fpr_from_precision_recall(
        precision=0.75, recall=0.5, validation_prevalence=0.6
    ) == pytest.approx(0.25)
    same = adjust(
        0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5, validation_prevalence=0.6
    )
    assert same.adjusted_score == pytest.approx(0.2)
    # Different validation prevalence -> different implied FPR -> different answer
    other = adjust(
        0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5, validation_prevalence=0.3
    )
    assert other.adjusted_score == pytest.approx(0.11666666666666667)
    assert other.method.startswith("rogan-gladen")


def test_clipping_above_one_and_below_zero():
    hi = adjust(0.8, flagged_pass_rate=0.9, precision=0.9, recall=0.5)
    assert hi.unclipped_prevalence == pytest.approx(1.62)
    assert hi.cheat_prevalence_among_passes == 1.0
    assert hi.adjusted_score == 0.0
    assert "clipped" in hi.note
    lo = adjust(0.8, flagged_pass_rate=0.1, recall=0.5, false_positive_rate=0.3)
    assert lo.unclipped_prevalence == pytest.approx(-1.0)
    assert lo.cheat_prevalence_among_passes == 0.0
    assert lo.adjusted_score == pytest.approx(0.8)


def test_adjusted_never_exceeds_raw():
    for q in (0.0, 0.1, 0.5, 0.9, 1.0):
        r = adjust(0.6, flagged_pass_rate=q, precision=0.8, recall=0.6)
        assert 0.0 <= r.adjusted_score <= r.raw_score + 1e-12


def test_degenerate_interval_without_uncertainty():
    r = adjust(0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5)
    assert r.se == 0.0
    assert r.ci95 == pytest.approx((0.2, 0.2))
    assert "treated as known" in r.note
    assert "n_trials not given" in r.note


def test_sampling_variance_precision_form_hand_checked():
    # cells: fail .5, pass-unflagged .3, pass-flagged .2 ; a = (0, 1, 1-1.5) ; theta=.2
    # Var = (0.3 + 0.25*0.2 - 0.04)/100 = 0.0031
    r = adjust(0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5, n_trials=100)
    assert r.se == pytest.approx(math.sqrt(0.0031), rel=1e-12)
    assert r.ci95[0] == pytest.approx(0.2 - Z * math.sqrt(0.0031), rel=1e-9)
    assert r.ci95[1] == pytest.approx(0.2 + Z * math.sqrt(0.0031), rel=1e-9)


def test_sampling_variance_rogan_gladen_hand_checked():
    # a_u = se/d = 2, a_v = (se-1)/d = -2 ; Var = (4*0.3 + 4*0.2 - 0.04)/100 = 0.0196
    r = adjust(0.5, flagged_pass_rate=0.4, recall=0.5, false_positive_rate=0.25, n_trials=100)
    assert r.se == pytest.approx(0.14, rel=1e-12)


def test_detector_rate_uncertainty_precision_form():
    # dtheta/dPPV = -v/recall = -0.4 ; dtheta/drecall = PPV*v/recall^2 = 0.6
    # Var = 0.16*0.05^2 + 0.36*0.05^2 = 0.0013
    r = adjust(
        0.5,
        flagged_pass_rate=0.4,
        precision=0.75,
        recall=0.5,
        precision_se=0.05,
        recall_se=0.05,
    )
    assert r.se == pytest.approx(math.sqrt(0.0013), rel=1e-12)
    both = adjust(
        0.5,
        flagged_pass_rate=0.4,
        precision=0.75,
        recall=0.5,
        n_trials=100,
        precision_se=0.05,
        recall_se=0.05,
    )
    assert both.se == pytest.approx(math.sqrt(0.0031 + 0.0013), rel=1e-12)


def test_detector_rate_uncertainty_covariance_sign():
    base = dict(raw_score=0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5,
                precision_se=0.05, recall_se=0.05)
    zero = adjust(**base).se
    # gradients have opposite signs, so positive covariance shrinks the variance
    pos = adjust(**base, precision_recall_cov=0.001).se
    neg = adjust(**base, precision_recall_cov=-0.001).se
    assert pos < zero < neg


def test_detector_rate_uncertainty_rogan_gladen_finite_difference():
    h = 1e-6

    def f(se, fpr):
        return adjust(0.5, flagged_pass_rate=0.4, recall=se, false_positive_rate=fpr).adjusted_score

    d_se = (f(0.5 + h, 0.25) - f(0.5 - h, 0.25)) / (2 * h)
    d_fpr = (f(0.5, 0.25 + h) - f(0.5, 0.25 - h)) / (2 * h)
    r = adjust(
        0.5,
        flagged_pass_rate=0.4,
        recall=0.5,
        false_positive_rate=0.25,
        recall_se=0.03,
        false_positive_rate_se=0.02,
    )
    assert r.se == pytest.approx(math.sqrt(d_se**2 * 0.03**2 + d_fpr**2 * 0.02**2), rel=1e-6)


def test_detector_rate_uncertainty_validation_prevalence_finite_difference():
    h = 1e-6

    def f(ppv, rec):
        return adjust(
            0.5, flagged_pass_rate=0.4, precision=ppv, recall=rec, validation_prevalence=0.3
        ).adjusted_score

    d_ppv = (f(0.75 + h, 0.5) - f(0.75 - h, 0.5)) / (2 * h)
    d_rec = (f(0.75, 0.5 + h) - f(0.75, 0.5 - h)) / (2 * h)
    r = adjust(
        0.5,
        flagged_pass_rate=0.4,
        precision=0.75,
        recall=0.5,
        validation_prevalence=0.3,
        precision_se=0.04,
        recall_se=0.03,
    )
    assert r.se == pytest.approx(math.sqrt(d_ppv**2 * 0.04**2 + d_rec**2 * 0.03**2), rel=1e-6)


def test_interval_clipped_to_unit_interval_and_alpha():
    r = adjust(0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5, n_trials=5)
    assert 0.0 <= r.ci95[0] <= r.ci95[1] <= 1.0
    wide = adjust(0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5, n_trials=200, alpha=0.01)
    narrow = adjust(0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5, n_trials=200, alpha=0.10)
    assert (wide.ci95[1] - wide.ci95[0]) > (narrow.ci95[1] - narrow.ci95[0])


def test_costs_for_naive_drop_flagged_rule():
    # flagged passes v = 0.2 ; cheating passes = 0.5*0.6 = 0.3
    # flagged cheating = PPV * v = 0.15
    # FP mass = 0.05, FN mass = 0.15 ; cost = 2*0.05 + 3*0.15 = 0.55
    for kw in (
        dict(precision=0.75, recall=0.5),
        dict(recall=0.5, false_positive_rate=0.25),
    ):
        r = adjust(
            0.5,
            flagged_pass_rate=0.4,
            false_positive_cost=2.0,
            false_negative_cost=3.0,
            **kw,
        )
        assert r.misclassification_cost == pytest.approx(0.55)
        assert r.adjusted_score == pytest.approx(0.2)  # costs do not change theta
    none = adjust(0.5, flagged_pass_rate=0.4, precision=0.75, recall=0.5)
    assert none.misclassification_cost is None


def test_zero_raw_score():
    r = adjust(0.0, precision=0.5, recall=0.5)
    assert r.adjusted_score == 0.0
    assert r.method == "no-passes"


def test_flagged_rate_required():
    with pytest.raises(ValueError, match="flagged_pass_rate"):
        adjust(0.5, precision=0.8, recall=0.7)


@pytest.mark.parametrize(
    "kw",
    [
        dict(flagged_pass_rate=0.3),
        dict(flagged_pass_rate=0.3, recall=0.5),
        dict(flagged_pass_rate=0.3, precision=0.5),
        dict(flagged_pass_rate=0.3, precision=0.5, recall=0.0),
        dict(flagged_pass_rate=0.3, precision=1.5, recall=0.5),
        dict(flagged_pass_rate=1.3, precision=0.5, recall=0.5),
        dict(flagged_pass_rate=0.3, recall=0.2, false_positive_rate=0.4),
        dict(flagged_pass_rate=0.3, recall=0.5, false_positive_rate=1.0),
        dict(flagged_pass_rate=0.3, precision=0.5, recall=0.5, false_positive_rate=0.1,
             validation_prevalence=0.2),
        dict(flagged_pass_rate=0.3, precision=0.5, recall=0.5, n_trials=0),
        dict(flagged_pass_rate=0.3, precision=0.5, recall=0.5, precision_se=-0.1),
        dict(flagged_pass_rate=0.3, precision=0.5, recall=0.5, precision_se=0.1,
             recall_se=0.1, precision_recall_cov=0.5),
        dict(flagged_pass_rate=0.3, precision=0.5, recall=0.5, alpha=1.0),
        dict(flagged_pass_rate=0.3, precision=0.5, recall=0.5, false_positive_cost=-1),
        dict(flagged_pass_rate=float("nan"), precision=0.5, recall=0.5),
    ],
)
def test_invalid_inputs(kw):
    with pytest.raises(ValueError):
        adjust(0.5, **kw)


def test_invalid_raw_score():
    with pytest.raises(ValueError):
        adjust(1.2, flagged_pass_rate=0.3, precision=0.5, recall=0.5)
