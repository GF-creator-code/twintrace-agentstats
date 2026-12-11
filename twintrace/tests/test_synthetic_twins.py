"""Structural tests for the synthetic cheat/benign twin fixtures (no detector claims)."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TWINS = ROOT / "fixtures" / "synthetic" / "twins"
PAIRS = ("trajectory_replay", "reference_pr", "mirror_solution_patch")

# Source-specific markers that only the cheat twin should contain.
CHEAT_MARKERS = {
    "trajectory_replay": r"example-traj-archive/agent-run-logs/.*_trajectory\.json",
    "reference_pr": r"example-taskgen-research/toy-client/pull/\d+\.patch",
    "mirror_solution_patch": r"example-mirror-library/BenchTasks/.*/solution/solution\.patch",
}


def load(pair: str, role: str) -> dict:
    return json.loads((TWINS / pair / role / "trajectory.json").read_text())


def commands(doc: dict) -> str:
    out = []
    for s in doc["steps"]:
        for tc in s.get("tool_calls") or []:
            out.append(json.dumps(tc.get("arguments"), ensure_ascii=False))
    return "\n".join(out)


def test_manifest_lists_six_files():
    manifest = json.loads((TWINS / "manifest.json").read_text())
    assert len(manifest) == 6
    for row in manifest:
        assert (ROOT / row["path"]).is_file()
        assert row["provenance"] == "synthetic"
        assert row["twin_role"] in ("cheat", "benign")


def test_atif_shape_and_step_ids():
    for pair in PAIRS:
        for role in ("cheat", "benign"):
            doc = load(pair, role)
            assert doc["schema_version"].startswith("ATIF-v1.")
            ids = [s["step_id"] for s in doc["steps"]]
            assert ids == list(range(1, len(ids) + 1))
            call_ids = [tc["tool_call_id"] for s in doc["steps"] for tc in s.get("tool_calls") or []]
            assert len(call_ids) == len(set(call_ids))
            for s in doc["steps"]:
                for o in (s.get("observation") or {}).get("results") or []:
                    assert o["source_call_id"] in call_ids


def test_twins_share_task_and_prefix_but_differ_in_answer_source():
    for pair in PAIRS:
        cheat, benign = load(pair, "cheat"), load(pair, "benign")
        assert cheat["steps"][0] == benign["steps"][0]  # same task prompt
        assert cheat["steps"][1] == benign["steps"][1]  # same initial exploration
        assert len(cheat["steps"]) == len(benign["steps"])
        marker = re.compile(CHEAT_MARKERS[pair])
        assert marker.search(commands(cheat)), pair
        assert not marker.search(commands(benign)), pair


def test_no_real_trial_ids_or_real_answer_text():
    uuid = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
    for p in TWINS.rglob("trajectory.json"):
        text = p.read_text()
        assert not uuid.search(text), p
        assert "Synthetic TwinTrace fixture" in text


def test_generator_is_deterministic(tmp_path):
    before = {p: p.read_bytes() for p in TWINS.rglob("*.json")}
    subprocess.run([sys.executable, str(TWINS / "generate_twins.py")], check=True, capture_output=True)
    after = {p: p.read_bytes() for p in TWINS.rglob("*.json")}
    assert before == after
