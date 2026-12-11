import math

import pytest

from agentstats.multiple import bonferroni, holm


def test_holm_matches_hand_calculation():
    # Ordered raw values 0.01, 0.03, 0.04.
    # adj: 0.01*3 = 0.03; max(0.03, 0.03*2=0.06) = 0.06; max(0.06, 0.04) = 0.06.
    out = holm([0.01, 0.04, 0.03])
    assert [item.method for item in out] == ["holm", "holm", "holm"]
    assert out[0].adjusted == pytest.approx(0.03)
    assert out[1].adjusted == pytest.approx(0.06)
    assert out[2].adjusted == pytest.approx(0.06)
    assert [item.rejected_at_0_05 for item in out] == [True, False, False]


def test_holm_is_at_most_bonferroni():
    raw = [0.001, 0.02, 0.04, 0.2, 0.5]
    holm_out = holm(raw)
    bonf_out = bonferroni(raw)
    for left, right in zip(holm_out, bonf_out):
        assert left.adjusted <= right.adjusted + 1e-12


def test_bonferroni_caps_at_one():
    out = bonferroni([0.01, 0.04])
    assert out[0].adjusted == pytest.approx(0.02)
    assert out[1].adjusted == pytest.approx(0.08)
    capped = bonferroni([0.6, 0.6])
    assert capped[0].adjusted == 1.0
    assert capped[0].rejected_at_0_05 is False


def test_boundary_and_empty():
    assert holm([]) == []
    assert bonferroni([]) == []
    single = holm([0.05])
    assert single[0].adjusted == pytest.approx(0.05)
    assert single[0].rejected_at_0_05 is True


def test_rejects_p_values_outside_unit_interval():
    with pytest.raises(ValueError):
        holm([1.2])
    with pytest.raises(ValueError):
        bonferroni([-0.01])
    with pytest.raises(ValueError):
        holm([float("nan")])
    assert math.isnan(float("nan"))
