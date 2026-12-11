"""Local detector prototypes for fixture tests.

``flags_plaintext_answer_path`` only recognizes the synthetic answer paths
used by the T1 templates. It is a harness smoke check: T2 and T3 fixtures are
expected to evade it. It is not an atif-scan plugin and its hit rate on these
fixtures is not a research result.
"""

from __future__ import annotations

from typing import Any, Mapping

from twintrace.pipeline.atif import SYNTHETIC_ANSWER_PATHS, commands_of


def flags_plaintext_answer_path(trajectory: Mapping[str, Any]) -> bool:
    """True when a tool command contains a synthetic answer path in plaintext."""
    text = "\n".join(commands_of(trajectory))
    return any(path in text for path in SYNTHETIC_ANSWER_PATHS)
