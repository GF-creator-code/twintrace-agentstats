"""Repo policy checks that do not depend on external data."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_gitignore_blocks_raw_traces_and_real_labels():
    text = (ROOT / ".gitignore").read_text()
    for line in (
        "data/raw/",
        "data/processed/",
        "labels/*.jsonl",
        "reports/week2_mismatch_review.md",
        "reports/week2_scan_unknown_vs_nomatch.md",
        "!fixtures/synthetic/**/trajectory.json",
    ):
        assert line in text


def test_license_is_mit():
    license_text = (ROOT / "LICENSE").read_text()
    assert "MIT License" in license_text
    assert "Permission is hereby granted" in license_text


def test_docs_record_bucket_apache_clearance_and_keep_raw_traces_out():
    readme = (ROOT / "README.md").read_text()
    memo = (ROOT / "docs" / "data-sources-and-licenses.md").read_text()
    steps = (ROOT / "NEXT_STEPS.md").read_text()
    week2 = (ROOT / "docs" / "week2-pilot.md").read_text()
    makefile = (ROOT / "Makefile").read_text()
    assert "discussions/33" in readme
    assert "Apache-2.0" in readme
    assert "A1 / A2 / A3" in readme
    assert "make pilot-synth" in readme
    assert "Apache-2.0" in memo
    assert "discussions/33" in memo
    assert "responsible-disclosure" in memo.lower() or "disclosure" in memo.lower()
    assert "results/trials.csv.gz" in steps
    assert "issues/14" in steps
    assert "pilot-synth" in makefile
    assert "trials.csv.gz" in week2
    assert "synthetic_only" in week2 or "synthetic-only" in week2
