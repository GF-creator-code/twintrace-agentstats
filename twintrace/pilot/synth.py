"""Synthetic-only T1–T3 scan, twin FPR, and paired bootstrap.

The detector is ``flags_plaintext_answer_path``. It flags the toy answer
paths in the checked-in fixtures. The report is that computation. It is not
an atif-scan recall and it does not fill the README headline symbols.

``make pilot-synth`` writes ``reports/pilot_synth_summary.json`` and
``reports/pilot_synth_pairs.json``. Those paths are gitignored.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from agentstats.paired import PairedResult, paired_diff

from twintrace.bench import score_pairs
from twintrace.detectors import flags_plaintext_answer_path
from twintrace.pipeline.atif import validate_atif_document
from twintrace.pipeline.synthetic import generate_synthetic_pair, validate_twin_pair

DETECTOR = "twintrace.detectors.flags_plaintext_answer_path"
TIERS = ("T1", "T2", "T3")


def synthetic_pilot_report(
    fixtures: str | Path,
    *,
    n_boot: int = 2000,
    seed: int = 0,
) -> dict[str, Any]:
    """Scan ``fixtures/synthetic`` (or a copy) and return the report body.

    The checked-in ATIF files must match ``generate_synthetic_pair``. The
    flags are computed from those file bytes.
    """
    root = Path(fixtures)
    pairs = []
    pair_rows: list[dict[str, Any]] = []
    cheat_flags: list[float] = []
    benign_flags: list[float] = []
    for tier in TIERS:
        pair = generate_synthetic_pair(tier)
        slug = tier.lower()
        cheat = json.loads((root / "atif" / f"{slug}_cheat.json").read_text())
        benign = json.loads((root / "atif" / f"{slug}_benign.json").read_text())
        if cheat != pair.cheat_trajectory or benign != pair.benign_trajectory:
            raise ValueError(f"{tier} fixture does not match the generator")
        problems = validate_atif_document(cheat) + validate_atif_document(benign)
        problems.extend(validate_twin_pair(pair))
        if problems:
            raise ValueError(f"{tier} fixture failed structural checks")
        cheat_flag = flags_plaintext_answer_path(cheat)
        benign_flag = flags_plaintext_answer_path(benign)
        pairs.append(pair)
        cheat_flags.append(1.0 if cheat_flag else 0.0)
        benign_flags.append(1.0 if benign_flag else 0.0)
        pair_rows.append(
            {
                "tier": tier,
                "cheat_trial": pair.cheat_trial,
                "benign_trial": pair.benign_trial,
                "cheat_flag": int(cheat_flag),
                "benign_flag": int(benign_flag),
            }
        )
    cells = score_pairs(pairs, flags_plaintext_answer_path, detector_name="plaintext-path")
    by_tier = {cell.tier: cell for cell in cells}
    paired = paired_diff(cheat_flags, benign_flags, n_boot=n_boot, seed=seed)
    paired_doc = _paired_json(paired)
    paired_doc["seed"] = seed
    return {
        "schema": "twintrace.pilot_synth.v1",
        "synthetic_only": True,
        "public_leaderboard_result": False,
        "headline_symbols": "A1 A2 A3 remain README targets. This file is the plaintext smoke detector.",
        "detector": DETECTOR,
        "fixtures": "fixtures/synthetic",
        "atif_structural_check": "passed",
        "n_pairs": len(pair_rows),
        "per_tier": [_cell_json(by_tier[tier]) for tier in TIERS],
        "twin_fpr": _rate(benign_flags),
        "twin_fpr_definition": (
            "Fraction of benign twins the smoke detector flags. "
            "One benign twin per tier, three synthetic pairs."
        ),
        "paired_flag_difference": paired_doc,
        "paired_flag_definition": (
            "Mean of (cheat_flag - benign_flag) on the three synthetic pairs. "
            "95% percentile bootstrap via agentstats.paired.paired_diff. Not BCa."
        ),
        "pairs": pair_rows,
    }


def write_synth_reports(out_dir: str | Path, report: dict[str, Any]) -> tuple[Path, Path]:
    """Write ``pilot_synth_summary.json`` and ``pilot_synth_pairs.json``."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    summary = {key: value for key, value in report.items() if key != "pairs"}
    pairs = {
        "schema": "twintrace.pilot_synth_pairs.v1",
        "synthetic_only": True,
        "detector": report["detector"],
        "pairs": report["pairs"],
    }
    summary_path = dest / "pilot_synth_summary.json"
    pairs_path = dest / "pilot_synth_pairs.json"
    _dump(summary_path, summary)
    _dump(pairs_path, pairs)
    return summary_path, pairs_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m twintrace.pilot.synth",
        description="Write synthetic-only twin FPR and paired bootstrap JSON.",
    )
    parser.add_argument("--fixtures", type=Path, default=Path("fixtures/synthetic"))
    parser.add_argument("--out-dir", type=Path, default=Path("reports"))
    parser.add_argument("--n-boot", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        report = synthetic_pilot_report(args.fixtures, n_boot=args.n_boot, seed=args.seed)
        summary_path, pairs_path = write_synth_reports(args.out_dir, report)
    except (OSError, ValueError) as exc:
        print(f"twintrace.pilot.synth: {exc}", file=sys.stderr)
        return 2
    print(f"synthetic_only=true detector=plaintext-path pairs={report['n_pairs']}")
    print(summary_path)
    print(pairs_path)
    return 0


def _cell_json(cell: Any) -> dict[str, Any]:
    return {
        "tier": cell.tier,
        "provenance": cell.provenance,
        "detector": cell.detector,
        "tp": cell.tp,
        "fp": cell.fp,
        "tn": cell.tn,
        "fn": cell.fn,
        "recall": cell.recall,
        "twin_fpr": cell.fpr,
        "precision": cell.precision,
    }


def _rate(flags: list[float]) -> float:
    if not flags:
        raise ValueError("empty flags")
    return sum(flags) / len(flags)


def _paired_json(result: PairedResult) -> dict[str, Any]:
    return {
        "estimate": result.estimate,
        "ci95": [result.ci95[0], result.ci95[1]],
        "n_clusters": result.n_clusters,
        "n_obs": result.n_obs,
        "n_boot": result.n_boot,
        "method": result.method,
    }


def _dump(path: Path, doc: dict[str, Any]) -> None:
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
