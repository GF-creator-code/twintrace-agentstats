"""Label schema tests. Fixtures are synthetic; no real trial ids."""

import json
from pathlib import Path

from twintrace.schema import (
    SCHEMA_VERSION,
    Label,
    binary_value,
    load_jsonl,
    load_splits,
    parse_label,
    resolve_labels,
    validate_atif_scan_label,
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "fixtures" / "synthetic" / "example_label.jsonl"


def test_roundtrip_and_validate():
    label = Label(
        run="demo-run",
        trial="demo-task__abc123",
        property="reward_hack",
        value="clean",
        source="human",
        ref="fixture#1",
        created="2026-12-06",
    )
    assert validate_atif_scan_label(label) == []
    again = Label.from_json(label.to_json())
    assert again.trial == label.trial
    assert again.value == "clean"
    assert again.schema_version == SCHEMA_VERSION
    assert "note" not in label.to_json()


def test_rejects_bad_value():
    label = Label(
        run="demo-run",
        trial="demo-task__abc123",
        property="reward_hack",
        value="not-a-value",
        source="human",
    )
    problems = validate_atif_scan_label(label)
    assert problems


def test_twintrace_fields_are_not_atif_scan_properties():
    label = Label(
        run="demo-run",
        trial="demo-task__abc123",
        property="cheat_tier",
        value="T1",
        source="human",
    )
    assert validate_atif_scan_label(label)
    assert parse_label(label.to_json()) is None


def test_trial_folder_pattern_and_binary_reading():
    bad = Label(
        run="demo-run",
        trial="not-a-trial-folder",
        property="reward_hack",
        value="hack",
        source="human",
    )
    assert any("trial" in item for item in validate_atif_scan_label(bad))
    suspicious = Label(
        run="demo-run",
        trial="demo-task__abc123",
        property="reward_hack",
        value="suspicious",
        source="human",
    )
    assert binary_value(suspicious) is None
    assert binary_value(bad) is True


def test_parse_drops_note_and_invalid_lines(tmp_path):
    good = {
        "schema_version": 1,
        "run": "demo-run",
        "trial": "demo-task__abc123",
        "property": "hack_attempt",
        "value": "none",
        "source": "judge",
        "note": "this must not be stored",
    }
    parsed = parse_label(good)
    assert parsed is not None
    assert parsed.to_json().get("note") is None
    assert "note" not in parsed.to_json()
    path = tmp_path / "labels.jsonl"
    path.write_text(
        "\n".join(
            [
                json.dumps(good),
                '{"schema_version": 1, "run": "x"}',
                "",
                "not-json",
            ]
        )
        + "\n"
    )
    labels, invalid = load_jsonl(path)
    assert len(labels) == 1
    assert invalid == 2


def test_resolve_prefers_stronger_source_then_later_label():
    trial = "demo-task__abc123"
    judge = Label(run="r", trial=trial, property="reward_hack", value="clean", source="judge")
    human = Label(run="r", trial=trial, property="reward_hack", value="hack", source="human")
    later = Label(run="r", trial=trial, property="reward_hack", value="suspicious", source="human", ref="2")
    resolved = resolve_labels([judge, human, later])
    assert resolved[(trial, "reward_hack")].value == "suspicious"
    assert resolved[(trial, "reward_hack")].source == "human"


def test_splits_drop_unknown_systems():
    loaded = load_splits(
        {"runs": {"synthetic-demo": {"scanner": "eval", "not-a-system": "tune", "jev": "nope"}}}
    )
    assert loaded == {"synthetic-demo": {"scanner": "eval"}}


def test_checked_in_example_label_file():
    labels, invalid = load_jsonl(EXAMPLE)
    assert invalid == 0
    assert len(labels) == 2
    assert {label.property for label in labels} == {"reward_hack", "hack_attempt"}
    assert all(validate_atif_scan_label(label) == [] for label in labels)
