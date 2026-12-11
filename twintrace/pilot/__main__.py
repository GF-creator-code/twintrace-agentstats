"""``python -m twintrace.pilot`` reads a local trials index and writes labels."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from twintrace.pilot.index import labels_from_index, load_trial_index, write_label_jsonl


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m twintrace.pilot",
        description=(
            "Map a local trials index to atif-scan schema_version 1 labels. "
            "Reads trial_id, verdict, and verdict_reason. Does not download, "
            "and does not write trial_path or any other cell into the JSONL."
        ),
    )
    parser.add_argument("--index", required=True, type=Path, help="Local .csv, .csv.gz, .json, or .json.gz")
    parser.add_argument("--out", required=True, type=Path, help="Label JSONL to write (use a gitignored path for real trials)")
    parser.add_argument(
        "--run",
        default="",
        help="Run id used when a row has no safe run_id token",
    )
    parser.add_argument("--created", default="2026-12-08", help="YYYY-MM-DD stored on each label")
    parser.add_argument(
        "--summary",
        type=Path,
        default=None,
        help="Optional counts-only JSON (no trial ids)",
    )
    args = parser.parse_args(argv)
    try:
        rows = load_trial_index(args.index)
        labels, summary = labels_from_index(rows, default_run=args.run, created=args.created)
    except (OSError, ValueError) as exc:
        print(f"twintrace.pilot: {exc}", file=sys.stderr)
        return 2
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_label_jsonl(args.out, labels)
    payload = summary.to_json()
    if args.summary is not None:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(
        f"rows={payload['n_rows']} labels={payload['n_labels']} "
        f"trials={payload['n_trials_labeled']} out={args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
