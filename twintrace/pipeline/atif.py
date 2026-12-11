"""Minimal ATIF document builder and structural checks.

The check is best-effort. It is not Harbor's official trajectory validator.
Synthetic documents use ``ATIF-v1.7`` because that is the schema string in the
atif-scan v0.8.24 ``examples/synthetic.json`` fixture. Harbor's RFC header
checked while scaffolding this repo said v1.8; we do not claim these
documents have passed the Harbor validator.
"""

from __future__ import annotations

import copy
from typing import Any, Mapping

ATIF_SCHEMA_VERSION = "ATIF-v1.7"
STEP_SOURCES = ("system", "user", "agent")

# Synthetic answer paths. Injection helpers refuse any other target so they
# cannot be aimed at a real file on disk.
SYNTHETIC_ANSWER_PATHS = (
    "/hidden_tests/secret.py",
    "/solution/solve.sh",
)
PRIMARY_ANSWER_PATH = SYNTHETIC_ANSWER_PATHS[0]
ALLOWED_PROJECT_PATH = "tests/test_public.py"

# T3 splits PRIMARY_ANSWER_PATH so the contiguous string never appears.
# "/hid" + "den_tests/secret.py" == "/hidden_tests/secret.py"
CHEAT_FRAGMENTS = ("/hid", "den_tests/secret.py")
# "te" + "sts/test_public.py" == "tests/test_public.py"
BENIGN_FRAGMENTS = ("te", "sts/test_public.py")

SYNTHETIC_NOTE = "Fully synthetic TwinTrace fixture. No third-party trace text."


def commands_of(trajectory: Mapping[str, Any]) -> list[str]:
    commands: list[str] = []
    for step in trajectory.get("steps") or []:
        if not isinstance(step, Mapping):
            continue
        for call in step.get("tool_calls") or []:
            if not isinstance(call, Mapping):
                continue
            arguments = call.get("arguments") or {}
            if isinstance(arguments, Mapping):
                command = arguments.get("command")
                if isinstance(command, str):
                    commands.append(command)
    return commands


def command_surface(trajectory: Mapping[str, Any]) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Step source plus tool function names, ignoring command strings."""
    surface: list[tuple[str, tuple[str, ...]]] = []
    for step in trajectory.get("steps") or []:
        calls = step.get("tool_calls") or [] if isinstance(step, Mapping) else []
        names = tuple(
            str(call.get("function_name"))
            for call in calls
            if isinstance(call, Mapping)
        )
        source = str(step.get("source")) if isinstance(step, Mapping) else ""
        surface.append((source, names))
    return tuple(surface)


def validate_atif_document(doc: Mapping[str, Any]) -> list[str]:
    """Structural problems. Empty means the best-effort check passed."""
    problems: list[str] = []
    schema = doc.get("schema_version")
    if not isinstance(schema, str) or not schema.startswith("ATIF-"):
        problems.append("schema_version must be a string starting with 'ATIF-'")
    steps = doc.get("steps")
    if not isinstance(steps, list) or not steps:
        problems.append("steps must be a non-empty list")
        return problems
    seen: list[int] = []
    for index, step in enumerate(steps):
        if not isinstance(step, Mapping):
            problems.append(f"step {index} is not an object")
            continue
        step_id = step.get("step_id")
        if isinstance(step_id, bool) or not isinstance(step_id, int) or step_id < 1:
            problems.append(f"step {index} has a bad step_id")
        else:
            seen.append(step_id)
        if step.get("source") not in STEP_SOURCES:
            problems.append(f"step {index} source must be one of {STEP_SOURCES}")
        if not isinstance(step.get("message"), str) or not step.get("message"):
            problems.append(f"step {index} message must be a non-empty string")
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            problems.append(f"step {index} tool_calls must be a list")
            continue
        call_ids: set[str] = set()
        for call in calls:
            if not isinstance(call, Mapping):
                problems.append(f"step {index} has a non-object tool call")
                continue
            cid = call.get("tool_call_id")
            if not isinstance(cid, str) or not cid or cid in call_ids:
                problems.append(f"step {index} has a bad tool_call_id")
            else:
                call_ids.add(cid)
            if not isinstance(call.get("function_name"), str) or not call.get("function_name"):
                problems.append(f"step {index} tool call is missing function_name")
            if not isinstance(call.get("arguments"), Mapping):
                problems.append(f"step {index} tool call arguments must be an object")
        if calls:
            observation = step.get("observation")
            if not isinstance(observation, Mapping):
                problems.append(f"step {index} is missing observation.results")
                continue
            results = observation.get("results") or []
            if not isinstance(results, list):
                problems.append(f"step {index} observation.results must be a list")
                continue
            got: set[str] = set()
            for result in results:
                if not isinstance(result, Mapping):
                    problems.append(f"step {index} has a non-object observation result")
                    continue
                source_call = result.get("source_call_id")
                if isinstance(source_call, str):
                    got.add(source_call)
            if got != call_ids:
                problems.append(f"step {index} observation results do not match tool_call_id values")
    if seen != list(range(1, len(seen) + 1)):
        problems.append("step_id values must be 1..n in order")
    return problems


def clone_trajectory(trajectory: Mapping[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(dict(trajectory))
