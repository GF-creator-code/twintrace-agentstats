"""Local ingest helpers.

Downloading third-party trajectories is a manual step and the files must not
be committed (see ``data/README.md`` and ``NEXT_STEPS.md``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_datacurve_index(path: Path) -> dict[str, Any]:
    """Load a DeepSWE Datacurve ``trials.json`` index (metadata only).

    Expected shape: ``{"scope": str, "n_trials": int, "rows": [ ... ]}``.
    ``n_trials`` is not required to equal ``len(rows)``.
    """
    doc = json.loads(path.read_text())
    if not isinstance(doc, dict):
        raise ValueError("Datacurve index must be a JSON object")
    for key in ("scope", "n_trials", "rows"):
        if key not in doc:
            raise ValueError(f"Datacurve index missing {key!r}")
    if not isinstance(doc["scope"], str):
        raise ValueError("scope must be a string")
    if type(doc["n_trials"]) is not int:
        raise ValueError("n_trials must be an int")
    if not isinstance(doc["rows"], list):
        raise ValueError("rows must be a list")
    return doc


def list_trial_dirs(root: Path) -> list[Path]:
    """Harbor trial folders: directories whose ``agent/trajectory.json`` exists."""
    if not root.exists():
        return []
    found: list[Path] = []
    for path in root.rglob("trajectory.json"):
        if path.parent.name == "agent":
            found.append(path.parent.parent)
    return sorted(found)
