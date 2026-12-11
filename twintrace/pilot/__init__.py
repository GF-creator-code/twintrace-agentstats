"""Local pilot helpers.

``index`` turns a trials table (CSV or JSON) into atif-scan ``SCHEMA_VERSION``
1 labels. ``synth`` scores the checked-in T1–T3 fixtures and writes a
synthetic-only report. Import ``twintrace.pilot.synth`` on its own: it depends
on ``agentstats``, and this package init does not. Neither module downloads
data or copies trajectory text into its output.
"""

from twintrace.pilot.index import (
    IndexPilotSummary,
    TrialIndexRow,
    labels_from_index,
    load_trial_index,
    write_label_jsonl,
)

__all__ = [
    "IndexPilotSummary",
    "TrialIndexRow",
    "labels_from_index",
    "load_trial_index",
    "write_label_jsonl",
]
