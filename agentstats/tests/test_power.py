"""Numerical tests for agentstats.power (hand-checked normal-approximation values)."""

import math
from statistics import NormalDist

import pytest

from agentstats.power import (
    mde,
    paired_binary_difference_sd,
    paired_difference_se,
    power,
    runs_needed,
    tasks_needed,
)

N = NormalDist()
Z_A = N.inv_cdf(0.975)  # 1.959963984540054
Z_B = N.inv_cdf(0.8)  # 0.841621233572914


def test_se_hand_checked():
    # sqrt(0.2^2/50 + 0.3^2/(50*4)) = sqrt(0.0008 + 0.00045) = sqrt(0.00125)
    se = paired_difference_se(sd_task=0.2, sd_run=0.3, n_tasks=50, k_runs=4)
    assert se == pytest.approx(math.sqrt(0.00125), rel=1e-12)
    assert se == pytest.approx(0.03535533905932738, rel=1e-12)


def test_mde_hand_checked_no_sqrt2():
    r = mde(sd_task=0.2, sd_run=0.3, n_tasks=50, k_runs=4)
    expected = (Z_A + Z_B) * math.sqrt(0.00125)
    assert r.mde == pytest.approx(0.09905099528998364, rel=1e-12)
    assert r.mde == pytest.approx(expected, rel=1e-12)
    assert r.se == pytest.approx(math.sqrt(0.00125), rel=1e-12)
    # The old stub multiplied by sqrt(2); make sure that is gone.
    assert r.mde != pytest.approx(expected * math.sqrt(2), rel=1e-6)
    assert (r.alpha, r.power, r.n_tasks, r.k_runs) == (0.05, 0.8, 50, 4)


def test_mde_respects_alpha_and_power():
    base = mde(sd_task=0.2, sd_run=0.0, n_tasks=40, k_runs=1).mde
    stricter = mde(sd_task=0.2, sd_run=0.0, n_tasks=40, k_runs=1, alpha=0.01).mde
    higher_power = mde(sd_task=0.2, sd_run=0.0, n_tasks=40, k_runs=1, power=0.9).mde
    assert stricter > base
    assert higher_power > base
    mult_01_90 = N.inv_cdf(0.995) + N.inv_cdf(0.9)
    r = mde(sd_task=0.2, sd_run=0.0, n_tasks=40, k_runs=1, alpha=0.01, power=0.9)
    assert r.mde == pytest.approx(mult_01_90 * 0.2 / math.sqrt(40), rel=1e-12)


def test_mde_scales_with_sqrt_n():
    a = mde(sd_task=0.2, sd_run=0.1, n_tasks=25, k_runs=2).mde
    b = mde(sd_task=0.2, sd_run=0.1, n_tasks=100, k_runs=2).mde
    assert b == pytest.approx(a / 2, rel=1e-12)


def test_power_at_zero_effect_equals_alpha():
    for alpha in (0.05, 0.01, 0.1):
        r = power(effect=0.0, sd_task=0.2, sd_run=0.3, n_tasks=50, k_runs=4, alpha=alpha)
        assert r.power == pytest.approx(alpha, abs=1e-12)


def test_power_at_conventional_mde_is_target_plus_tiny_tail():
    m = mde(sd_task=0.2, sd_run=0.3, n_tasks=50, k_runs=4)
    p = power(effect=m.mde, sd_task=0.2, sd_run=0.3, n_tasks=50, k_runs=4)
    assert p.power == pytest.approx(0.8000009605622266, abs=1e-12)
    assert 0.8 < p.power < 0.8 + 1e-5


def test_power_hand_checked_lambda_two():
    # SE = 0.1, effect = 0.2 -> lambda = 2
    se = paired_difference_se(sd_task=1.0, sd_run=0.0, n_tasks=100, k_runs=1)
    assert se == pytest.approx(0.1, rel=1e-12)
    p = power(effect=0.2, sd_task=1.0, sd_run=0.0, n_tasks=100, k_runs=1).power
    expected = N.cdf(2 - Z_A) + N.cdf(-2 - Z_A)
    assert p == pytest.approx(expected, rel=1e-12)
    assert p == pytest.approx(0.516005273976175, abs=1e-12)


def test_power_symmetric_in_sign_and_monotone():
    kw = dict(sd_task=0.2, sd_run=0.3, n_tasks=50, k_runs=4)
    assert power(effect=0.07, **kw).power == pytest.approx(power(effect=-0.07, **kw).power)
    assert power(effect=0.05, **kw).power < power(effect=0.10, **kw).power


def test_power_zero_variance():
    assert power(effect=0.0, sd_task=0.0, sd_run=0.0, n_tasks=10, k_runs=1).power == pytest.approx(0.05)
    assert power(effect=0.01, sd_task=0.0, sd_run=0.0, n_tasks=10, k_runs=1).power == 1.0


def test_paired_binary_sd():
    # p10=0.15, p01=0.05: Var = 0.20 - 0.10^2 = 0.19
    sd = paired_binary_difference_sd(p_a_only=0.15, p_b_only=0.05)
    assert sd == pytest.approx(math.sqrt(0.19), rel=1e-12)
    # No discordance -> zero variance
    assert paired_binary_difference_sd(p_a_only=0.0, p_b_only=0.0) == 0.0
    with pytest.raises(ValueError):
        paired_binary_difference_sd(p_a_only=0.6, p_b_only=0.5)


def test_paired_proportions_mde():
    sd = paired_binary_difference_sd(p_a_only=0.15, p_b_only=0.05)
    r = mde(sd_task=sd, sd_run=0.0, n_tasks=100, k_runs=1)
    assert r.mde == pytest.approx(0.12211826847471782, rel=1e-12)


def test_tasks_needed_roundtrip():
    r = tasks_needed(target_mde=0.05, sd_task=0.2, sd_run=0.3, k_runs=4)
    assert r.feasible
    assert r.n_tasks == pytest.approx(196.22199335872713, rel=1e-12)
    back = mde(sd_task=0.2, sd_run=0.3, n_tasks=r.n_tasks, k_runs=4)
    assert back.mde == pytest.approx(0.05, rel=1e-12)


def test_runs_needed_roundtrip():
    r = runs_needed(target_mde=0.1, sd_task=0.2, sd_run=0.3, n_tasks=60)
    assert r.feasible
    assert r.k_runs == pytest.approx(2.4695402603018564, rel=1e-12)
    back = mde(sd_task=0.2, sd_run=0.3, n_tasks=60, k_runs=r.k_runs)
    assert back.mde == pytest.approx(0.1, rel=1e-12)


def test_runs_needed_infeasible_when_task_variance_dominates():
    # task term: 0.2^2/10 = 0.004; allowed SE^2 = (0.05/(z_a+z_b))^2 ~ 3.19e-4
    r = runs_needed(target_mde=0.05, sd_task=0.2, sd_run=0.3, n_tasks=10)
    assert not r.feasible
    assert math.isinf(r.k_runs)


def test_runs_needed_zero_run_noise():
    ok = runs_needed(target_mde=0.5, sd_task=0.2, sd_run=0.0, n_tasks=10)
    assert ok.feasible and ok.k_runs == 1.0
    bad = runs_needed(target_mde=0.01, sd_task=0.2, sd_run=0.0, n_tasks=10)
    assert not bad.feasible and math.isinf(bad.k_runs)


@pytest.mark.parametrize(
    "kw",
    [
        dict(sd_task=-0.1, sd_run=0.1, n_tasks=10, k_runs=1),
        dict(sd_task=0.1, sd_run=0.1, n_tasks=0, k_runs=1),
        dict(sd_task=0.1, sd_run=0.1, n_tasks=10, k_runs=0),
        dict(sd_task=float("nan"), sd_run=0.1, n_tasks=10, k_runs=1),
    ],
)
def test_invalid_design_inputs(kw):
    with pytest.raises(ValueError):
        mde(**kw)


@pytest.mark.parametrize("alpha,pw", [(0.0, 0.8), (1.0, 0.8), (0.05, 0.0), (0.05, 1.0)])
def test_invalid_alpha_power(alpha, pw):
    with pytest.raises(ValueError):
        mde(sd_task=0.1, sd_run=0.1, n_tasks=10, k_runs=1, alpha=alpha, power=pw)


def test_invalid_target_mde():
    with pytest.raises(ValueError):
        tasks_needed(target_mde=0.0, sd_task=0.1, sd_run=0.1, k_runs=1)
