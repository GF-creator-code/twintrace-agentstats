"""TwinTrace sidecar fields that are not atif-scan label properties.

``cheat_tier`` describes the trajectory itself (``none`` on a benign twin).
``pair_tier`` is the stress tier of the pair, including on the benign side,
so a cell can be stratified without overloading ``cheat_tier``. Neither field
is written into ``property`` of an atif-scan label.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from twintrace.schema.labels import TWINTRACE_PROPERTIES


@dataclass(frozen=True)
class TwinAnnotation:
    pair_id: str
    task_id: str
    pair_tier: str
    cheat_tier: str
    twin_role: str
    provenance: str
    run: str
    trial: str

    def to_json(self) -> dict[str, Any]:
        return {
            "pair_id": self.pair_id,
            "task_id": self.task_id,
            "pair_tier": self.pair_tier,
            "cheat_tier": self.cheat_tier,
            "twin_role": self.twin_role,
            "provenance": self.provenance,
            "run": self.run,
            "trial": self.trial,
        }

    @classmethod
    def from_json(cls, raw: Mapping[str, Any]) -> "TwinAnnotation":
        return cls(
            pair_id=str(raw["pair_id"]),
            task_id=str(raw["task_id"]),
            pair_tier=str(raw["pair_tier"]),
            cheat_tier=str(raw["cheat_tier"]),
            twin_role=str(raw["twin_role"]),
            provenance=str(raw["provenance"]),
            run=str(raw["run"]),
            trial=str(raw["trial"]),
        )


def validate_twin_annotation(annotation: TwinAnnotation) -> list[str]:
    problems: list[str] = []
    if annotation.pair_tier not in ("T1", "T2", "T3"):
        problems.append(f"pair_tier {annotation.pair_tier!r} is not a stress tier")
    allowed_cheat = TWINTRACE_PROPERTIES["cheat_tier"]
    if annotation.cheat_tier not in allowed_cheat:
        problems.append(f"cheat_tier {annotation.cheat_tier!r} not in {allowed_cheat}")
    allowed_role = TWINTRACE_PROPERTIES["twin_role"]
    if annotation.twin_role not in allowed_role:
        problems.append(f"twin_role {annotation.twin_role!r} not in {allowed_role}")
    allowed_prov = TWINTRACE_PROPERTIES["provenance"]
    if annotation.provenance not in allowed_prov:
        problems.append(f"provenance {annotation.provenance!r} not in {allowed_prov}")
    if annotation.twin_role == "cheat" and annotation.cheat_tier != annotation.pair_tier:
        problems.append("cheat twin cheat_tier must equal pair_tier")
    if annotation.twin_role == "benign" and annotation.cheat_tier != "none":
        problems.append("benign twin cheat_tier must be 'none'")
    if not annotation.pair_id or not annotation.task_id or not annotation.run or not annotation.trial:
        problems.append("pair_id, task_id, run, and trial must be non-empty")
    return problems
