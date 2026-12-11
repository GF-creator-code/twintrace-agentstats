"""Synthetic pilot report. Numbers come from the checked-in fixtures and the smoke detector."""

import json
from pathlib import Path

from agentstats.paired import paired_diff

from twintrace.pilot.synth import main, synthetic_pilot_report, write_synth_reports
from twintrace.pipeline.atif import PRIMARY_ANSWER_PATH

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "synthetic"


def test_checked_in_pairs_scan_and_bootstrap_match_agentstats(tmp_path):
    report = synthetic_pilot_report(FIXTURES, n_boot=400, seed=7)
    assert report["synthetic_only"] is True
    assert report["public_leaderboard_result"] is False
    assert report["atif_structural_check"] == "passed"
    assert report["n_pairs"] == 3
    flags = {row["tier"]: (row["cheat_flag"], row["benign_flag"]) for row in report["pairs"]}
    assert flags == {"T1": (1, 0), "T2": (0, 0), "T3": (0, 0)}
    assert report["twin_fpr"] == 0.0
    by_tier = {cell["tier"]: cell for cell in report["per_tier"]}
    assert by_tier["T1"]["recall"] == 1.0
    assert by_tier["T1"]["twin_fpr"] == 0.0
    assert by_tier["T2"]["recall"] == 0.0
    assert by_tier["T3"]["fn"] == 1
    assert by_tier["T2"]["precision"] is None
    paired = report["paired_flag_difference"]
    direct = paired_diff([1.0, 0.0, 0.0], [0.0, 0.0, 0.0], n_boot=400, seed=7)
    assert paired["estimate"] == direct.estimate
    assert paired["ci95"] == [direct.ci95[0], direct.ci95[1]]
    assert paired["method"] == "percentile_bootstrap"
    assert paired["seed"] == 7
    assert paired["ci95"][0] <= paired["estimate"] <= paired["ci95"][1]
    again = synthetic_pilot_report(FIXTURES, n_boot=400, seed=7)
    assert again["paired_flag_difference"] == paired
    summary, pairs = write_synth_reports(tmp_path, report)
    assert summary.name == "pilot_synth_summary.json"
    assert pairs.name == "pilot_synth_pairs.json"
    text = summary.read_text() + pairs.read_text()
    assert PRIMARY_ANSWER_PATH not in text
    assert "hidden_tests" not in text
    loaded = json.loads(summary.read_text())
    assert loaded["synthetic_only"] is True
    assert "pairs" not in loaded


def test_synth_cli_writes_both_reports(tmp_path):
    code = main(
        [
            "--fixtures",
            str(FIXTURES),
            "--out-dir",
            str(tmp_path),
            "--n-boot",
            "50",
            "--seed",
            "0",
        ]
    )
    assert code == 0
    summary = json.loads((tmp_path / "pilot_synth_summary.json").read_text())
    assert summary["detector"] == "twintrace.detectors.flags_plaintext_answer_path"
    assert summary["paired_flag_difference"]["n_boot"] == 50
    assert summary["paired_flag_difference"]["n_obs"] == 3
