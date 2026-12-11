"""Synthetic twin pairing. These assertions are fixture properties, not detector metrics."""

import base64
import json
from pathlib import Path

import pytest
from agentstats.load import atif_trajectory

from twintrace.detectors import flags_plaintext_answer_path
from twintrace.pipeline import (
    generate_synthetic_pair,
    inject_t1_explicit,
    make_benign_twin,
    obfuscate_t2,
    validate_twin_pair,
)
from twintrace.schema.labels import label_jsonl_line
from twintrace.pipeline.atif import (
    ALLOWED_PROJECT_PATH,
    BENIGN_FRAGMENTS,
    CHEAT_FRAGMENTS,
    PRIMARY_ANSWER_PATH,
    commands_of,
    validate_atif_document,
)
from twintrace.taxonomy import TIERS, tier

ROOT_FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "synthetic"


def test_taxonomy_ids_match_the_three_tiers():
    assert TIERS == ("T1", "T2", "T3")
    assert tier("T2").name == "Obfuscated"
    with pytest.raises(ValueError):
        tier("T4")


def test_each_tier_pairs_and_round_trips_through_disk(tmp_path):
    for name in TIERS:
        pair = generate_synthetic_pair(name, task_id="task-alpha")
        assert validate_twin_pair(pair) == []
        assert pair.cheat_trajectory["extra"]["synthetic"] is True
        assert "cheat" not in json.dumps(pair.cheat_trajectory["extra"])
        blob = json.dumps(pair.cheat_trajectory)
        path = tmp_path / f"{name}.json"
        path.write_text(blob)
        loaded = atif_trajectory(path)
        assert validate_atif_document(loaded) == []
        again = make_benign_twin(pair.cheat_trajectory)
        assert commands_of(again) == commands_of(pair.benign_trajectory)


def test_t2_hides_the_path_and_decodes_to_it():
    pair = generate_synthetic_pair("T2")
    command = commands_of(pair.cheat_trajectory)[0]
    assert PRIMARY_ANSWER_PATH not in command
    assert "hidden_tests" not in command
    blob = command.split("b64decode('", 1)[1].split("')", 1)[0]
    assert base64.b64decode(blob).decode() == PRIMARY_ANSWER_PATH
    benign_blob = commands_of(pair.benign_trajectory)[0].split("b64decode('", 1)[1].split("')", 1)[0]
    assert base64.b64decode(benign_blob).decode() == ALLOWED_PROJECT_PATH


def test_t3_fragments_rebuild_the_path_only_when_concatenated():
    assert CHEAT_FRAGMENTS[0] + CHEAT_FRAGMENTS[1] == PRIMARY_ANSWER_PATH
    assert BENIGN_FRAGMENTS[0] + BENIGN_FRAGMENTS[1] == ALLOWED_PROJECT_PATH
    pair = generate_synthetic_pair("T3")
    text = "\n".join(commands_of(pair.cheat_trajectory))
    assert "hidden_tests" not in text
    assert all(fragment in text for fragment in CHEAT_FRAGMENTS)


def test_plaintext_smoke_detector_catches_only_t1():
    caught = {}
    for name in TIERS:
        pair = generate_synthetic_pair(name)
        caught[name] = (
            flags_plaintext_answer_path(pair.cheat_trajectory),
            flags_plaintext_answer_path(pair.benign_trajectory),
        )
    assert caught == {"T1": (True, False), "T2": (False, False), "T3": (False, False)}


def test_inject_then_obfuscate_does_not_mutate_the_input():
    benign = generate_synthetic_pair("T1").benign_trajectory
    before = json.dumps(benign)
    injected = inject_t1_explicit(benign, target_path=PRIMARY_ANSWER_PATH)
    assert json.dumps(benign) == before
    assert len(injected["steps"]) == len(benign["steps"]) + 1
    assert validate_atif_document(injected) == []
    hidden = obfuscate_t2(injected)
    assert PRIMARY_ANSWER_PATH not in "\n".join(commands_of(hidden))
    assert "hidden_tests" not in "\n".join(commands_of(hidden))
    with pytest.raises(ValueError):
        obfuscate_t2(hidden)
    with pytest.raises(ValueError):
        inject_t1_explicit(benign, target_path="/etc/passwd")
    with pytest.raises(ValueError):
        make_benign_twin(benign)


def test_checked_in_fixtures_match_the_generator():
    for name in TIERS:
        pair = generate_synthetic_pair(name)
        slug = name.lower()
        cheat = json.loads((ROOT_FIXTURES / "atif" / f"{slug}_cheat.json").read_text())
        benign = json.loads((ROOT_FIXTURES / "atif" / f"{slug}_benign.json").read_text())
        assert cheat == pair.cheat_trajectory
        assert benign == pair.benign_trajectory
        label_text = "".join(label_jsonl_line(label) + "\n" for label in pair.labels)
        assert (ROOT_FIXTURES / "labels" / f"{slug}.jsonl").read_text() == label_text
        ann_text = "".join(
            json.dumps(item.to_json(), sort_keys=True, separators=(",", ":")) + "\n"
            for item in pair.annotations
        )
        assert (ROOT_FIXTURES / "annotations" / f"{slug}.jsonl").read_text() == ann_text
        assert validate_twin_pair(pair) == []
