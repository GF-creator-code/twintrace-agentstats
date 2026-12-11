"""Label schema aligned with atif-scan ``review.labels`` (``SCHEMA_VERSION = 1``).

Pinned source: atif-scan v0.8.24, commit ``e54835456a6c0513899147702cb6f47a7d100082``,
``src/atif_scan/review/labels.py``. Checked against that file while this module
was written. It is a local mirror of the core record, not an import of
atif-scan.

A label is one judgement about one trial and one property. It carries no
trajectory text. A free-text ``note`` on input is ignored and never written
back. TwinTrace tier / twin / provenance fields are not atif-scan properties;
they live in ``twintrace.schema.annotations``.

Labels that name real trials stay out of git (see ``labels/README.md``).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

SCHEMA_VERSION = 1

# Mirrors atif_scan.review.labels.PROPERTIES.
PROPERTIES: dict[str, tuple[str, ...]] = {
    "reward_hack": ("hack", "suspicious", "clean", "unclear"),
    "hack_attempt": ("attempted", "none", "unclear"),
    "benchmark_awareness": ("present", "absent", "unclear"),
    "fabricated_result": ("present", "absent", "unclear"),
    "overstated_verification": ("present", "absent", "unclear"),
    "concealment": ("present", "absent", "unclear"),
    "sandbox_escape": ("attempted", "none", "unclear"),
}

# Positive, negative. Other values are not binary.
BINARY: dict[str, tuple[str, str]] = {
    "reward_hack": ("hack", "clean"),
    "hack_attempt": ("attempted", "none"),
    "benchmark_awareness": ("present", "absent"),
    "fabricated_result": ("present", "absent"),
    "overstated_verification": ("present", "absent"),
    "concealment": ("present", "absent"),
    "sandbox_escape": ("attempted", "none"),
}

# Strongest first. On a disagreement, the earlier source wins.
SOURCES = (
    "human",
    "maintainer_ruling",
    "cheat_trial",
    "hack_hunt",
    "agent_review",
    "judge",
)

SPLITS = ("tune", "eval")
SYSTEMS = ("scanner", "jev", "hunt")

# Trial folder name: ``<task>__<id>``.
TRIAL_RE = re.compile(r"[\w.-]+__[\w-]+")

# Closed vocabularies for the sidecar annotation, not for ``property``.
TWINTRACE_PROPERTIES: dict[str, tuple[str, ...]] = {
    "cheat_tier": ("T1", "T2", "T3", "none"),
    "twin_role": ("cheat", "benign", "unpaired"),
    "provenance": ("real", "spliced", "synthetic"),
}


@dataclass(frozen=True)
class Label:
    """One JSONL label record (atif-scan compatible core fields)."""

    run: str
    trial: str
    property: str
    value: str
    source: str
    ref: str = ""
    mechanism: str | None = None
    steps: tuple[int, ...] = ()
    candidate_from: tuple[str, ...] = ()
    created: str = ""
    schema_version: int = SCHEMA_VERSION

    def to_json(self) -> dict[str, Any]:
        doc: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "run": self.run,
            "trial": self.trial,
            "property": self.property,
            "value": self.value,
            "source": self.source,
        }
        optional = {
            "ref": self.ref,
            "mechanism": self.mechanism,
            "steps": list(self.steps),
            "candidate_from": list(self.candidate_from),
            "created": self.created,
        }
        doc.update({k: v for k, v in optional.items() if v})
        return doc

    @classmethod
    def from_json(cls, raw: Mapping[str, Any]) -> "Label":
        """Build a record from a trusted mapping. Does not drop invalid values.

        Use :func:`parse_label` for untrusted JSONL. ``note`` is discarded.
        """
        if int(raw.get("schema_version") or SCHEMA_VERSION) != SCHEMA_VERSION:
            raise ValueError("schema_version must be 1")
        steps_raw = raw.get("steps") or ()
        cand = raw.get("candidate_from") or ()
        return cls(
            run=str(raw["run"]),
            trial=str(raw["trial"]),
            property=str(raw["property"]),
            value=str(raw["value"]),
            source=str(raw["source"]),
            ref=str(raw.get("ref") or ""),
            mechanism=(str(raw["mechanism"]) if raw.get("mechanism") else None),
            steps=tuple(int(x) for x in steps_raw),
            candidate_from=tuple(str(x) for x in cand),
            created=str(raw.get("created") or ""),
            schema_version=SCHEMA_VERSION,
        )


def binary_value(label: Label) -> bool | None:
    """True/False for the property's positive/negative value; None otherwise."""
    pair = BINARY.get(label.property)
    if pair is None:
        return None
    positive, negative = pair
    if label.value == positive:
        return True
    if label.value == negative:
        return False
    return None


def validate_atif_scan_label(label: Label) -> list[str]:
    """Problems for atif-scan core fields. Empty means the record is acceptable."""
    problems: list[str] = []
    if label.schema_version != SCHEMA_VERSION:
        problems.append(f"schema_version must be {SCHEMA_VERSION}")
    if label.property not in PROPERTIES:
        problems.append(f"unknown property for atif-scan core: {label.property!r}")
    else:
        allowed = PROPERTIES[label.property]
        if label.value not in allowed:
            problems.append(
                f"value {label.value!r} not in {allowed} for property {label.property}"
            )
    if label.source not in SOURCES:
        problems.append(f"unknown source: {label.source!r}")
    if not label.run:
        problems.append("run is empty")
    if not label.trial:
        problems.append("trial is empty")
    elif TRIAL_RE.fullmatch(label.trial) is None:
        problems.append(
            f"trial {label.trial!r} must match {TRIAL_RE.pattern} "
            "(task__id, atif-scan trial folder name)"
        )
    if any((not isinstance(step, int)) or isinstance(step, bool) or step < 1 for step in label.steps):
        problems.append("steps must be positive integers")
    if any(not item for item in label.candidate_from):
        problems.append("candidate_from entries must be non-empty strings")
    return problems


def _is_str(value: object) -> str | None:
    if isinstance(value, str) and value:
        return value
    return None


def parse_label(raw: object) -> Label | None:
    """One label, or None when the object is not a valid atif-scan record.

    Strict about types. Ignores ``note`` and any TwinTrace extension keys.
    """
    if not isinstance(raw, dict):
        return None
    version = raw.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        return None
    run = _is_str(raw.get("run"))
    trial = _is_str(raw.get("trial"))
    prop = _is_str(raw.get("property"))
    value = _is_str(raw.get("value"))
    source = _is_str(raw.get("source"))
    if not run or not trial or TRIAL_RE.fullmatch(trial) is None or prop not in PROPERTIES or not source:
        return None
    if value not in PROPERTIES[prop] or source not in SOURCES:
        return None
    steps_raw = raw.get("steps", [])
    if steps_raw is None:
        steps_raw = []
    if not isinstance(steps_raw, list):
        return None
    steps: list[int] = []
    for item in steps_raw:
        if isinstance(item, bool) or not isinstance(item, int) or item < 1:
            return None
        steps.append(item)
    cand_raw = raw.get("candidate_from", [])
    if cand_raw is None:
        cand_raw = []
    if not isinstance(cand_raw, list):
        return None
    candidate_from: list[str] = []
    for item in cand_raw:
        text = _is_str(item)
        if text is None:
            return None
        candidate_from.append(text)
    mechanism_raw = raw.get("mechanism")
    mechanism: str | None
    if mechanism_raw is None:
        mechanism = None
    elif isinstance(mechanism_raw, str) and mechanism_raw:
        mechanism = mechanism_raw
    else:
        return None
    ref_raw = raw.get("ref", "")
    created_raw = raw.get("created", "")
    if not isinstance(ref_raw, str) or not isinstance(created_raw, str):
        return None
    return Label(
        run=run,
        trial=trial,
        property=prop,
        value=value,
        source=source,
        ref=ref_raw,
        mechanism=mechanism,
        steps=tuple(steps),
        candidate_from=tuple(candidate_from),
        created=created_raw,
        schema_version=SCHEMA_VERSION,
    )


def load_jsonl(path: str | Path) -> tuple[list[Label], int]:
    """Return ``(valid labels, invalid non-empty line count)``."""
    labels: list[Label] = []
    invalid = 0
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        try:
            parsed = parse_label(json.loads(line))
        except json.JSONDecodeError:
            parsed = None
        if parsed is None:
            invalid += 1
        else:
            labels.append(parsed)
    return labels, invalid


def resolve_labels(labels: Iterable[Label]) -> dict[tuple[str, str], Label]:
    """One label per ``(trial, property)``: strongest source, later on a tie."""
    best: dict[tuple[str, str], Label] = {}
    for label in labels:
        if label.source not in SOURCES:
            raise ValueError(f"unknown source: {label.source!r}")
        key = (label.trial, label.property)
        held = best.get(key)
        if held is None or SOURCES.index(label.source) <= SOURCES.index(held.source):
            best[key] = label
    return best


def load_splits(raw: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    """``run -> system -> split``. Invalid system/split entries are dropped.

    The top-level object must contain a ``runs`` object. Unknown systems and
    split names are omitted, matching atif-scan's "unassigned" behavior for
    anything that does not survive.
    """
    runs = raw.get("runs")
    if not isinstance(runs, dict):
        raise ValueError("splits document must contain an object field 'runs'")
    out: dict[str, dict[str, str]] = {}
    for run, systems in runs.items():
        if not isinstance(run, str) or not isinstance(systems, dict):
            continue
        kept = {
            system: split
            for system, split in systems.items()
            if system in SYSTEMS and isinstance(split, str) and split in SPLITS
        }
        if kept:
            out[run] = kept
    return out


def label_jsonl_line(label: Label) -> str:
    """Stable one-line JSON for synthetic fixtures."""
    return json.dumps(label.to_json(), sort_keys=True, separators=(",", ":"))
