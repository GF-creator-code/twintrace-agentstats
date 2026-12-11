"""Map a local Harness Leaderboard-style trials index to trial-ID labels.

The column names follow ``results/README.md`` in the
``harness-hub/harness-leaderboard`` bucket (v0.1.16 when read on 2026-12-08)
and the fields @nikkikaelar named on discussion #33: ``trial_id``, ``verdict``,
``verdict_reason``, ``trial_path``. ``trial`` (folder name) and ``run_id`` are
read when the file has them.

Only one mapping emits labels: ``verdict == fail`` and
``verdict_reason == answer_key``. That reason is the board's statement that
the model received the task's answer key. It becomes ``reward_hack=hack`` and
``hack_attempt=attempted`` with ``source=maintainer_ruling``.

Other documented reasons (``reward``, ``invalid_rule``, ``provider_exhausted``,
``infra_failure``) are counted and skipped. ``invalid_rule`` covers any
``invalid.json`` rule, so it is not treated as a reward hack.

``trial_path`` and every other column are discarded. Cells that are nested,
longer than ``MAX_CELL_CHARS``, or not a short token in ``verdict_reason``
cannot be copied into the JSONL. A leak check refuses to write the file if
any discarded cell text of 8+ characters appears in it.
"""

from __future__ import annotations

import csv
import gzip
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, TextIO

from twintrace.schema.labels import (
    SCHEMA_VERSION,
    TRIAL_RE,
    Label,
    label_jsonl_line,
    parse_label,
    validate_atif_scan_label,
)

MAX_CELL_CHARS = 4096
ANSWER_KEY = "answer_key"
MAPPED_VERDICT = "fail"
KNOWN_REASONS = frozenset(
    {"reward", "invalid_rule", "answer_key", "provider_exhausted", "infra_failure"}
)
KNOWN_VERDICTS = frozenset({"pass", "fail", "infra-excluded"})
REASON_RE = re.compile(r"[a-z0-9_]{1,64}")
RUN_RE = re.compile(r"[A-Za-z0-9][\w.-]{0,128}")
REF = "trials-index:fail/answer_key"
SKIP_KEYS = (
    "not_answer_key",
    "unknown_reason",
    "non_token_reason",
    "bad_trial_id",
    "inconsistent_verdict",
    "missing_run",
    "duplicate",
    "bad_verdict",
    "oversized_cell",
    "nested_value",
)
# Identity columns. Everything else is discarded text.
_IDENTITY = frozenset({"trial_id", "trial", "verdict", "verdict_reason", "run_id"})


@dataclass(frozen=True)
class TrialIndexRow:
    """One flat index row. ``discarded`` is text that must not be written."""

    trial_id: str
    trial: str
    verdict: str
    verdict_reason: str
    run_id: str
    discarded: tuple[str, ...] = ()
    line_no: int = 0
    problem: str = ""


@dataclass
class IndexPilotSummary:
    """Counts only. Trial ids and cell text stay out of this object."""

    n_rows: int = 0
    n_labels: int = 0
    n_trials_labeled: int = 0
    skipped: dict[str, int] = field(default_factory=lambda: {key: 0 for key in SKIP_KEYS})

    def bump(self, key: str) -> None:
        if key not in self.skipped:
            raise KeyError(key)
        self.skipped[key] += 1

    def to_json(self) -> dict[str, Any]:
        return {
            "schema": "twintrace.pilot_index.v1",
            "schema_version_labels": SCHEMA_VERSION,
            "counts_only": True,
            "embeds_index_text": False,
            "mapping": (
                "Rows with verdict 'fail' and verdict_reason 'answer_key' become "
                "reward_hack=hack and hack_attempt=attempted "
                "(source maintainer_ruling). Other rows are counted under skipped."
            ),
            "n_rows": self.n_rows,
            "n_labels": self.n_labels,
            "n_trials_labeled": self.n_trials_labeled,
            "skipped": dict(self.skipped),
        }


def load_trial_index(path: str | Path) -> list[TrialIndexRow]:
    """Load a ``.csv``, ``.csv.gz``, ``.json``, or ``.json.gz`` trials index."""
    path = Path(path)
    kind = _kind(path)
    opener = gzip.open if path.suffix == ".gz" or path.name.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8", newline="") as handle:
        if kind == "json":
            return _load_json(handle)
        return _load_csv(handle)


def labels_from_index(
    rows: Iterable[TrialIndexRow],
    *,
    default_run: str = "",
    created: str = "2026-12-08",
) -> tuple[list[Label], IndexPilotSummary]:
    """Emit trial-ID labels and a counts summary.

    ``default_run`` is used when a row has no safe ``run_id``. It must match
    the same token pattern as a row run id.
    """
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", created):
        raise ValueError("created must be YYYY-MM-DD")
    if default_run and RUN_RE.fullmatch(default_run) is None:
        raise ValueError("default run must be a short token")
    summary = IndexPilotSummary()
    labels: list[Label] = []
    seen: set[str] = set()
    discarded: list[str] = []
    for row in rows:
        summary.n_rows += 1
        discarded.extend(row.discarded)
        mapped = (
            row.problem == ""
            and row.verdict == MAPPED_VERDICT
            and row.verdict_reason == ANSWER_KEY
            and _trial_name(row) is not None
            and _run_name(row, default_run) is not None
        )
        chosen_trial = _trial_name(row) if mapped else None
        chosen_run = _run_name(row, default_run) if mapped else None
        if row.trial_id and row.trial_id != chosen_trial:
            discarded.append(row.trial_id)
        if row.trial and row.trial != chosen_trial:
            discarded.append(row.trial)
        if row.run_id and row.run_id != chosen_run:
            discarded.append(row.run_id)
        reason = _classify(row, default_run=default_run)
        if reason is not None:
            summary.bump(reason)
            continue
        trial = chosen_trial
        run = chosen_run
        assert trial is not None and run is not None
        if trial in seen:
            summary.bump("duplicate")
            continue
        seen.add(trial)
        labels.extend(_pair(trial=trial, run=run, created=created))
    summary.n_labels = len(labels)
    summary.n_trials_labeled = len(seen)
    _assert_label_shape(labels, created=created)
    _refuse_leaks(labels, discarded)
    return labels, summary


def write_label_jsonl(path: str | Path, labels: Iterable[Label]) -> None:
    """Write schema_version 1 JSONL. An empty label list writes an empty file."""
    lines = [label_jsonl_line(label) for label in labels]
    text = ("\n".join(lines) + "\n") if lines else ""
    Path(path).write_text(text)


def _kind(path: Path) -> str:
    name = path.name
    if name.endswith(".json") or name.endswith(".json.gz"):
        return "json"
    if name.endswith(".csv") or name.endswith(".csv.gz"):
        return "csv"
    raise ValueError("index must be .csv, .csv.gz, .json, or .json.gz")


def _load_csv(handle: TextIO) -> list[TrialIndexRow]:
    reader = csv.DictReader(handle)
    if not reader.fieldnames:
        raise ValueError("CSV index needs a header row")
    fields = [name.strip() if name else "" for name in reader.fieldnames]
    if any(not name for name in fields) or len(fields) != len(set(fields)):
        raise ValueError("CSV header has an empty or duplicate column")
    if "trial_id" not in fields or "verdict" not in fields:
        raise ValueError("CSV index needs trial_id and verdict columns")
    rows: list[TrialIndexRow] = []
    for line_no, raw in enumerate(reader, start=2):
        if None in raw:
            raise ValueError(f"row {line_no} has a cell past the header")
        cleaned = {(key or "").strip(): raw.get(key) for key in reader.fieldnames}
        rows.append(_row_from_mapping(cleaned, line_no=line_no))
    return rows


def _load_json(handle: TextIO) -> list[TrialIndexRow]:
    try:
        doc = json.load(handle)
    except json.JSONDecodeError as exc:
        raise ValueError("JSON index is not valid JSON") from exc
    if isinstance(doc, dict) and isinstance(doc.get("rows"), list):
        payload = doc["rows"]
    elif isinstance(doc, list):
        payload = doc
    else:
        raise ValueError("JSON index must be a list or an object with a rows list")
    rows: list[TrialIndexRow] = []
    for line_no, item in enumerate(payload, start=1):
        if not isinstance(item, Mapping):
            raise ValueError(f"row {line_no} is not an object")
        rows.append(_row_from_mapping(item, line_no=line_no))
    return rows


def _row_from_mapping(raw: Mapping[str, Any], *, line_no: int) -> TrialIndexRow:
    if "trial_id" not in raw or "verdict" not in raw:
        raise ValueError(f"row {line_no} needs trial_id and verdict")
    cells: dict[str, str] = {}
    discarded: list[str] = []
    nested = False
    oversized = False
    for key, value in raw.items():
        name = str(key).strip()
        if isinstance(value, (dict, list)):
            nested = True
            continue
        if value is None:
            text = ""
        elif isinstance(value, bool):
            text = "true" if value else "false"
        elif isinstance(value, float) and value.is_integer():
            text = str(int(value))
        else:
            text = str(value).strip()
        if len(text) > MAX_CELL_CHARS:
            oversized = True
            continue
        cells[name] = text
        if name not in _IDENTITY and text:
            discarded.append(text)
    reason = cells.get("verdict_reason", "")
    if reason and REASON_RE.fullmatch(reason) is None and len(reason) <= MAX_CELL_CHARS:
        discarded.append(reason)
    problem = ""
    if nested:
        problem = "nested_value"
    elif oversized:
        problem = "oversized_cell"
    if problem:
        return TrialIndexRow(
            trial_id="",
            trial="",
            verdict="",
            verdict_reason="",
            run_id="",
            discarded=tuple(discarded),
            line_no=line_no,
            problem=problem,
        )
    return TrialIndexRow(
        trial_id=cells.get("trial_id", ""),
        trial=cells.get("trial", ""),
        verdict=cells.get("verdict", ""),
        verdict_reason=reason,
        run_id=cells.get("run_id", ""),
        discarded=tuple(discarded),
        line_no=line_no,
    )


def _classify(row: TrialIndexRow, *, default_run: str) -> str | None:
    """A skip key, or None when the row should become labels."""
    if row.problem:
        return row.problem
    reason = row.verdict_reason
    if reason and REASON_RE.fullmatch(reason) is None:
        return "non_token_reason"
    if row.verdict not in KNOWN_VERDICTS:
        return "bad_verdict"
    if reason == ANSWER_KEY and row.verdict != MAPPED_VERDICT:
        return "inconsistent_verdict"
    if reason != ANSWER_KEY:
        if reason in KNOWN_REASONS or reason == "":
            return "not_answer_key"
        return "unknown_reason"
    if _trial_name(row) is None:
        return "bad_trial_id"
    if _run_name(row, default_run) is None:
        return "missing_run"
    return None


def _trial_name(row: TrialIndexRow) -> str | None:
    """Folder name when it matches atif-scan's trial pattern, else trial_id."""
    if row.trial and TRIAL_RE.fullmatch(row.trial):
        return row.trial
    if row.trial_id and TRIAL_RE.fullmatch(row.trial_id):
        return row.trial_id
    return None


def _run_name(row: TrialIndexRow, default_run: str) -> str | None:
    if row.run_id and RUN_RE.fullmatch(row.run_id):
        return row.run_id
    if default_run and RUN_RE.fullmatch(default_run):
        return default_run
    return None


def _pair(*, trial: str, run: str, created: str) -> tuple[Label, Label]:
    shared = dict(
        run=run,
        trial=trial,
        source="maintainer_ruling",
        ref=REF,
        created=created,
    )
    return (
        Label(property="reward_hack", value="hack", **shared),
        Label(property="hack_attempt", value="attempted", **shared),
    )


def _assert_label_shape(labels: list[Label], *, created: str) -> None:
    """Emitted objects carry the mapping and nothing else."""
    allowed_keys = {
        "schema_version",
        "run",
        "trial",
        "property",
        "value",
        "source",
        "ref",
        "created",
    }
    for label in labels:
        if validate_atif_scan_label(label):
            raise ValueError("emitted label failed atif-scan checks")
        doc = label.to_json()
        if parse_label(doc) is None:
            raise ValueError("emitted label is not parseable as schema_version 1")
        if set(doc) - allowed_keys:
            raise ValueError("emitted label has an unexpected field")
        if doc.get("ref") != REF or doc.get("source") != "maintainer_ruling":
            raise ValueError("emitted label drifted from the answer_key mapping")
        if doc.get("created") != created:
            raise ValueError("emitted label has an unexpected created value")
        if doc.get("property") not in {"reward_hack", "hack_attempt"}:
            raise ValueError("emitted label has an unexpected property")
        expected = "hack" if doc["property"] == "reward_hack" else "attempted"
        if doc.get("value") != expected:
            raise ValueError("emitted label has an unexpected value")
        if label.steps or label.candidate_from or label.mechanism:
            raise ValueError("emitted label copied steps, mechanism, or candidates")


def _refuse_leaks(labels: list[Label], discarded: Iterable[str]) -> None:
    blob = "\n".join(label_jsonl_line(label) for label in labels)
    allowed = {label.trial for label in labels}
    allowed.update(label.run for label in labels)
    for piece in discarded:
        if not piece or len(piece) < 8 or piece in allowed:
            continue
        if piece in blob:
            raise ValueError(
                "refusing to write labels that contain discarded index text"
            )
