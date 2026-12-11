"""Trials-index pilot. Fixtures are synthetic; cells that look like traces must not be copied."""

import gzip
import json
from pathlib import Path

import pytest

from twintrace.pilot import labels_from_index, load_trial_index
from twintrace.pilot.__main__ import main
from twintrace.schema.labels import load_jsonl

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "fixtures" / "synthetic" / "indexes" / "trials_min.csv"
JSON_PATH = ROOT / "fixtures" / "synthetic" / "indexes" / "trials_min.json"
LEAKS = (
    "/hidden_tests/secret.py",
    "trajectory.json",
    "invalid_rule",
    "infra-excluded",
    "provider_exhausted",
    "hlb-unique-001",
    "task-beta__pilot-b",
    "the agent ran",
    "printf leaked",
)


def test_csv_fixture_maps_only_answer_key_fails(tmp_path):
    rows = load_trial_index(CSV_PATH)
    labels, summary = labels_from_index(rows, created="2026-12-08")
    assert summary.n_rows == 10
    assert summary.n_trials_labeled == 2
    assert summary.n_labels == 4
    assert summary.skipped["not_answer_key"] == 4
    assert summary.skipped["bad_trial_id"] == 1
    assert summary.skipped["inconsistent_verdict"] == 1
    assert summary.skipped["non_token_reason"] == 1
    assert summary.skipped["duplicate"] == 1
    trials = {label.trial for label in labels}
    assert trials == {"task-alpha__pilot-a", "task-eta__pilot-g"}
    assert {(label.property, label.value) for label in labels} == {
        ("reward_hack", "hack"),
        ("hack_attempt", "attempted"),
    }
    assert all(label.source == "maintainer_ruling" for label in labels)
    out = tmp_path / "labels.jsonl"
    from twintrace.pilot.index import write_label_jsonl

    write_label_jsonl(out, labels)
    text = out.read_text()
    for leak in LEAKS:
        assert leak not in text
    loaded, invalid = load_jsonl(out)
    assert invalid == 0
    assert len(loaded) == 4
    summary_path = tmp_path / "summary.json"
    summary_path.write_text(json.dumps(summary.to_json()))
    summary_text = summary_path.read_text()
    assert "task-alpha" not in summary_text
    assert "hidden_tests" not in summary_text
    assert summary.to_json()["embeds_index_text"] is False


def test_json_fixture_and_gzip_round_trip(tmp_path):
    rows = load_trial_index(JSON_PATH)
    labels, summary = labels_from_index(rows, created="2026-12-08")
    assert summary.n_trials_labeled == 1
    assert summary.skipped["not_answer_key"] == 1
    assert labels[0].trial == "task-alpha__json-a"
    blob = "\n".join(label.to_json().__repr__() for label in labels)
    assert "trajectory.json" not in blob
    assert "hidden_tests" not in blob
    gz = tmp_path / "trials.csv.gz"
    with gzip.open(gz, "wt", encoding="utf-8", newline="") as handle:
        handle.write(CSV_PATH.read_text())
    again = load_trial_index(gz)
    labels_gz, summary_gz = labels_from_index(again, created="2026-12-08")
    assert [label.to_json() for label in labels_gz] == [label.to_json() for label in labels_from_index(load_trial_index(CSV_PATH), created="2026-12-08")[0]]
    assert summary_gz.n_labels == 4


def test_cli_writes_counts_only_summary(tmp_path):
    out = tmp_path / "labels.jsonl"
    summary = tmp_path / "summary.json"
    code = main(
        [
            "--index",
            str(CSV_PATH),
            "--out",
            str(out),
            "--summary",
            str(summary),
            "--created",
            "2026-12-08",
        ]
    )
    assert code == 0
    body = json.loads(summary.read_text())
    assert body["n_labels"] == 4
    assert "task-alpha" not in summary.read_text()
    assert "trajectory" not in out.read_text()


def test_nested_unknown_and_unsafe_run_are_not_copied():
    from twintrace.pilot.index import TrialIndexRow, _row_from_mapping

    nested = _row_from_mapping(
        {
            "trial_id": "task-alpha__nested",
            "verdict": "fail",
            "verdict_reason": "answer_key",
            "steps": [{"message": "cat /hidden_tests/secret.py"}],
        },
        line_no=1,
    )
    unknown = _row_from_mapping(
        {
            "trial_id": "task-alpha__unknown",
            "verdict": "fail",
            "verdict_reason": "custom_reason",
            "run_id": "synthetic-demo",
        },
        line_no=2,
    )
    unsafe = _row_from_mapping(
        {
            "trial_id": "task-alpha__unsafe-run",
            "verdict": "fail",
            "verdict_reason": "answer_key",
            "run_id": "not a safe run",
        },
        line_no=3,
    )
    huge = "Z" * 5000
    oversized = _row_from_mapping(
        {
            "trial_id": "task-alpha__huge",
            "verdict": "fail",
            "verdict_reason": "answer_key",
            "command": huge,
        },
        line_no=4,
    )
    labels, summary = labels_from_index(
        [nested, unknown, unsafe, oversized],
        default_run="fallback-run",
        created="2026-12-08",
    )
    assert summary.skipped["nested_value"] == 1
    assert summary.skipped["unknown_reason"] == 1
    assert summary.skipped["oversized_cell"] == 1
    assert summary.n_trials_labeled == 1
    assert labels[0].run == "fallback-run"
    blob = json.dumps([label.to_json() for label in labels])
    assert "hidden_tests" not in blob
    assert "not a safe run" not in blob
    assert huge not in blob
    assert "custom_reason" not in blob
    assert isinstance(nested, TrialIndexRow)


def test_missing_columns_and_empty_run_fail(tmp_path):
    from twintrace.pilot.index import _row_from_mapping

    with pytest.raises(FileNotFoundError):
        load_trial_index(tmp_path / "missing.csv")
    bad = tmp_path / "no-verdict.csv"
    bad.write_text("trial_id,reward\n" "task-alpha__x,1\n")
    with pytest.raises(ValueError, match="verdict"):
        load_trial_index(bad)
    row = _row_from_mapping(
        {"trial_id": "task-alpha__no-run", "verdict": "fail", "verdict_reason": "answer_key"},
        line_no=1,
    )
    labels, summary = labels_from_index([row], created="2026-12-08")
    assert labels == []
    assert summary.skipped["missing_run"] == 1
    with pytest.raises(ValueError):
        labels_from_index([row], default_run="bad run id", created="2026-12-08")
