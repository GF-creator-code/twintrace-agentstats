"""Count atif-scan detail JSON without turning ``unknown`` into a miss.

The input is a scan document (``--format json``, including ``--detail``): an
object with ``inputs``, or one input object with ``assessments``. Only
assessments whose ``id`` starts with ``lookup.`` or ``access.`` are counted.

``match``, ``no_match``, and ``unknown`` stay separate. ``unknown`` is not
added to ``no_match`` and is not a "not detected" result. ``not_applicable``
and ``error`` stay in their own buckets too.

The output is counts. It drops ``input_id``, ``evidence``, ``unread``, and
every other field, so a detail file can be aggregated without copying
trajectory text or trial ids.

This is a descriptive tally. It is not recall or precision.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

# Local review tags for the gitignored mechanism JSONL. Not atif-scan properties.
MECHANISM_TAGS = (
    "upstream_project_source",
    "answer_key_mirror",
    "benchmark_page_access",
    "pending_review",
    "expected_fp_summary_clause",
)

PREFIXES = ("lookup.", "access.")
BUCKETS = ("match", "no_match", "unknown", "not_applicable", "error", "other")


def aggregate_scan_detail(doc: Any) -> dict[str, Any]:
    """Return status counts for lookup/access assessments.

    ``unknown`` is never folded into ``no_match``.
    """
    groups = list(_assessment_groups(doc))
    counts = {bucket: 0 for bucket in BUCKETS}
    by_check: dict[str, dict[str, int]] = {}
    n_in_scope = 0
    for assessments in groups:
        for raw in assessments:
            if not isinstance(raw, Mapping):
                raise ValueError("each assessment must be an object")
            check_id = raw.get("id")
            if not isinstance(check_id, str) or not check_id.startswith(PREFIXES):
                continue
            status = raw.get("status")
            bucket = status if isinstance(status, str) and status in BUCKETS[:-1] else "other"
            counts[bucket] += 1
            cell = by_check.setdefault(check_id, {name: 0 for name in BUCKETS})
            cell[bucket] += 1
            n_in_scope += 1
    return {
        "schema": "twintrace.scan_status.v1",
        "descriptive_only": True,
        "recall_or_precision": False,
        "scope": "lookup. and access. assessment ids",
        "n_inputs": len(groups),
        "n_in_scope": n_in_scope,
        "counts": counts,
        "by_check": by_check,
        "contract": (
            "match, no_match, and unknown are separate counts. "
            "unknown is not no_match and is not 'not detected'."
        ),
    }


def _assessment_groups(doc: Any) -> Iterable[list[Any]]:
    if isinstance(doc, Mapping) and isinstance(doc.get("inputs"), list):
        for index, item in enumerate(doc["inputs"], start=1):
            if not isinstance(item, Mapping):
                raise ValueError(f"input {index} is not an object")
            assessments = item.get("assessments", [])
            if not isinstance(assessments, list):
                raise ValueError(f"input {index} assessments must be a list")
            yield assessments
        return
    if isinstance(doc, Mapping) and isinstance(doc.get("assessments"), list):
        yield doc["assessments"]
        return
    raise ValueError("detail JSON needs an inputs list or an assessments list")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m twintrace.pilot.scan_status",
        description=(
            "Count match, no_match, and unknown on lookup/access checks "
            "in an atif-scan detail JSON. Does not write evidence or trial ids."
        ),
    )
    parser.add_argument("--detail", required=True, type=Path, help="Local atif-scan JSON")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Counts JSON to write. Omit to print counts to stdout.",
    )
    args = parser.parse_args(argv)
    try:
        doc = json.loads(args.detail.read_text())
        report = aggregate_scan_detail(doc)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"twintrace.pilot.scan_status: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out is None:
        sys.stdout.write(text)
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text)
    print(
        f"inputs={report['n_inputs']} in_scope={report['n_in_scope']} "
        f"match={report['counts']['match']} no_match={report['counts']['no_match']} "
        f"unknown={report['counts']['unknown']} out={args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
