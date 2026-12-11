"""Readers for a local Datacurve index and ATIF / Harbor trees.

These helpers only read paths the caller already has. They do not download
trajectories and they do not know about the Harness Leaderboard bucket.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator


def datacurve_index(path: str | Path) -> dict[str, Any]:
    """Load a DeepSWE Datacurve ``trials.json`` index (metadata only).

    Required shape: a JSON object with ``scope`` (str), ``n_trials`` (int),
    and ``rows`` (list). ``n_trials == len(rows)`` is not enforced; this
    reader does not assume that invariant.
    """
    doc = json.loads(Path(path).read_text())
    if not isinstance(doc, dict):
        raise ValueError("Datacurve index must be a JSON object")
    for key in ("scope", "n_trials", "rows"):
        if key not in doc:
            raise ValueError(f"Datacurve index missing {key!r}")
    if not isinstance(doc["scope"], str):
        raise ValueError("scope must be a string")
    if isinstance(doc["n_trials"], bool) or not isinstance(doc["n_trials"], int):
        raise ValueError("n_trials must be an int")
    if not isinstance(doc["rows"], list):
        raise ValueError("rows must be a list")
    return doc


def atif_trajectory(path: str | Path) -> dict[str, Any]:
    """Load one ATIF trajectory JSON file.

    Checks only that ``schema_version`` is a string starting with ``ATIF-``
    and that ``steps`` is a non-empty list. This is not Harbor's official
    trajectory validator.
    """
    doc = json.loads(Path(path).read_text())
    if not isinstance(doc, dict):
        raise ValueError("ATIF trajectory must be a JSON object")
    schema = doc.get("schema_version")
    if not isinstance(schema, str) or not schema.startswith("ATIF-"):
        raise ValueError("schema_version must be a string like 'ATIF-v1.7'")
    steps = doc.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("steps must be a non-empty list")
    return doc


def iter_atif_dir(root: str | Path) -> Iterator[tuple[Path, dict[str, Any]]]:
    """Yield ``(trial_dir, trajectory)`` for Harbor-style ``agent/trajectory.json`` trees."""
    root_p = Path(root)
    if not root_p.exists():
        return
    for traj in sorted(root_p.rglob("trajectory.json")):
        if traj.parent.name != "agent":
            continue
        yield traj.parent.parent, atif_trajectory(traj)
