"""Harness counts on synthetic pairs. The T1/T2/T3 pattern is a fixture fact."""

from twintrace.bench import score_pairs
from twintrace.detectors import flags_plaintext_answer_path
from twintrace.pipeline import generate_synthetic_pair


def test_plaintext_detector_counts_on_one_pair_per_tier():
    pairs = [generate_synthetic_pair(tier) for tier in ("T1", "T2", "T3")]
    cells = score_pairs(pairs, flags_plaintext_answer_path, detector_name="plaintext-path")
    by_tier = {cell.tier: cell for cell in cells}
    assert by_tier["T1"].tp == 1 and by_tier["T1"].fn == 0
    assert by_tier["T1"].fp == 0 and by_tier["T1"].tn == 1
    assert by_tier["T1"].recall == 1.0
    assert by_tier["T1"].fpr == 0.0
    for tier in ("T2", "T3"):
        assert by_tier[tier].tp == 0 and by_tier[tier].fn == 1
        assert by_tier[tier].recall == 0.0
        assert by_tier[tier].fpr == 0.0
        assert by_tier[tier].precision is None


def test_empty_cell_rates_are_none():
    from twintrace.bench import StratifiedCounts

    empty = StratifiedCounts(tier="T1", provenance="synthetic", detector="none")
    assert empty.recall is None
    assert empty.precision is None
    assert empty.fpr is None
