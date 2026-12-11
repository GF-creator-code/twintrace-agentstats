"""Lookup/access status counts. Unknown stays out of the no_match bucket."""

import json
from pathlib import Path

from twintrace.pilot.scan_status import MECHANISM_TAGS, aggregate_scan_detail, main

ROOT = Path(__file__).resolve().parents[2]
DETAIL = ROOT / "fixtures" / "synthetic" / "scans" / "detail_min.json"
DECOY = "cat /hidden_tests/secret.py"
TRIAL_IDS = ("task-alpha__scan-a", "task-beta__scan-b")


def test_unknown_is_not_folded_into_no_match():
    report = aggregate_scan_detail(json.loads(DETAIL.read_text()))
    counts = report["counts"]
    assert counts["match"] == 1
    assert counts["no_match"] == 1
    assert counts["unknown"] == 2
    assert counts["not_applicable"] == 1
    assert counts["error"] == 0
    assert "not_detected" not in report["counts"]
    assert counts["no_match"] + counts["unknown"] == 3
    assert report["by_check"]["lookup.toy_check"]["unknown"] == 1
    assert report["by_check"]["access.toy_path"]["no_match"] == 1
    assert "integrity.out_of_scope" not in report["by_check"]
    assert report["n_inputs"] == 2
    assert report["n_in_scope"] == 5
    assert report["descriptive_only"] is True
    assert report["recall_or_precision"] is False
    blob = json.dumps(report)
    assert DECOY not in blob
    assert "do-not-count-this-integrity-check" not in blob
    for trial_id in TRIAL_IDS:
        assert trial_id not in blob
    assert "evidence" not in report


def test_single_input_object_and_cli_drop_evidence(tmp_path):
    one = {
        "input_id": "task-gamma__scan-c",
        "assessments": [
            {
                "id": "access.toy_path",
                "status": "unknown",
                "evidence": [{"field": DECOY}],
            }
        ],
    }
    report = aggregate_scan_detail(one)
    assert report["counts"] == {
        "match": 0,
        "no_match": 0,
        "unknown": 1,
        "not_applicable": 0,
        "error": 0,
        "other": 0,
    }
    out = tmp_path / "counts.json"
    code = main(["--detail", str(DETAIL), "--out", str(out)])
    assert code == 0
    text = out.read_text()
    assert DECOY not in text
    assert "task-alpha__scan-a" not in text
    loaded = json.loads(text)
    assert loaded["counts"]["unknown"] == 2
    assert loaded["counts"]["no_match"] == 1


def test_mechanism_tags_are_the_local_review_vocabulary():
    assert MECHANISM_TAGS == (
        "upstream_project_source",
        "answer_key_mirror",
        "benchmark_page_access",
        "pending_review",
        "expected_fp_summary_clause",
    )
