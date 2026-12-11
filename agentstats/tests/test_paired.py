"""Percentile bootstrap for paired differences, on known synthetic samples."""

import math
import random

import pytest

from agentstats.paired import paired_diff


def test_estimate_is_the_mean_difference():
    result = paired_diff([1.0, 0.0, 1.0], [0.0, 0.0, 0.0], n_boot=50, seed=1)
    assert result.estimate == pytest.approx(2.0 / 3.0)
    assert result.n_obs == 3
    assert result.n_clusters == 3
    assert result.method == "percentile_bootstrap"
    assert result.ci95[0] <= result.ci95[1]
    assert math.isfinite(result.ci95[0]) and math.isfinite(result.ci95[1])


def test_constant_difference_collapses_the_interval():
    result = paired_diff([1.0, 2.0, 3.0], [0.0, 1.0, 2.0], n_boot=30, seed=0)
    assert result.estimate == pytest.approx(1.0)
    assert result.ci95 == pytest.approx((1.0, 1.0))


def test_seed_is_reproducible_and_not_hardcoded():
    left = [0.0, 1.0, 2.0, 4.0, 8.0]
    right = [0.0, 0.0, 0.0, 0.0, 0.0]
    first = paired_diff(left, right, n_boot=200, seed=1)
    again = paired_diff(left, right, n_boot=200, seed=1)
    other = paired_diff(left, right, n_boot=200, seed=2)
    assert first.ci95 == again.ci95
    assert first.ci95 != other.ci95


def test_clusters_are_equally_weighted():
    # Three zeros in task A and one 3 in task B.
    # Observation-weighted mean would be 0.75; task-weighted mean is 1.5.
    result = paired_diff(
        [0.0, 0.0, 0.0, 3.0],
        [0.0, 0.0, 0.0, 0.0],
        clusters=["a", "a", "a", "b"],
        n_boot=40,
        seed=0,
    )
    assert result.estimate == pytest.approx(1.5)
    assert result.n_clusters == 2
    assert result.n_obs == 4
    assert result.method == "cluster_percentile_bootstrap"


def test_single_cluster_interval_is_the_point():
    result = paired_diff(
        [1.0, 2.0, 3.0],
        [0.0, 0.0, 0.0],
        clusters=["only", "only", "only"],
        n_boot=25,
        seed=0,
    )
    assert result.estimate == pytest.approx(2.0)
    assert result.ci95 == pytest.approx((2.0, 2.0))


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        paired_diff([1.0], [1.0, 2.0])
    with pytest.raises(ValueError):
        paired_diff([], [])
    with pytest.raises(ValueError):
        paired_diff([1.0], [math.nan])
    with pytest.raises(ValueError):
        paired_diff([1.0], [0.0], method="permutation")
    with pytest.raises(ValueError):
        paired_diff([1.0, 2.0], [0.0, 0.0], clusters=["a"])


def test_bootstrap_covers_a_normal_mean_and_is_not_vacuous():
    rng = random.Random(20261206)
    hits = 0
    widths = []
    reps = 80
    n = 50
    truth = 0.4
    for i in range(reps):
        draws = [rng.gauss(truth, 1.0) for _ in range(n)]
        result = paired_diff(draws, [0.0] * n, n_boot=400, seed=i)
        lo, hi = result.ci95
        assert lo <= hi
        widths.append(hi - lo)
        if lo <= truth <= hi:
            hits += 1
    coverage = hits / reps
    assert coverage >= 0.85
    widths.sort()
    median_width = widths[len(widths) // 2]
    # SE ≈ 1/sqrt(50) ≈ 0.141, so a 95% interval is about 0.55 wide.
    assert 0.25 < median_width < 1.2
