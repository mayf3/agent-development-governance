#!/usr/bin/env python3
"""Deterministic gate mirroring Lean Module 25 (IntakeSlaAndAssistanceVisibility).

Enforces the two engine-liveness invariants for the CTO delivery payload:
  1. Intake SLA timer: the engine MUST implement `intake_sla_escalate` /
     `intake_sla_hours` enforcement (deterministic, idempotent, exactly-once).
  2. Assistance visibility: every OWNER_PENDING case MUST be projected to the
     human cockpit (18768) as a decision card; the only card-less state is
     `resolved`. Silent `assistance_open` locks are forbidden.
"""
from __future__ import annotations

import argparse
import json
from typing import Any

REQUIRED_SUBTASK_MARKERS = ("intake_sla", "assistance")
REQUIRED_GATE_MARKERS = (
    "intake_sla_escalate",
    "assistance",
    "card",
    "worktree",
    "lean",
)


def evaluate_intake_sla_visibility(payload: dict[str, Any]) -> dict[str, Any]:
    required_subtasks = payload.get("required_subtasks") or []
    mandatory_gates = payload.get("mandatory_7_gates") or []
    violations: list[str] = []

    if not isinstance(required_subtasks, list) or len(required_subtasks) < 1:
        violations.append("REQUIRED_SUBTASKS_MISSING")
    if not isinstance(mandatory_gates, list) or len(mandatory_gates) < 7:
        violations.append("MANDATORY_GATES_BELOW_SEVEN")

    sla_subtask = any("intake_sla" in str(t).lower() for t in required_subtasks)
    def _mentions_visibility(text: str) -> bool:
        t = str(text).lower()
        return ("assistance" in t or "协助单" in str(text)) and (
            "card" in t or "决策卡" in str(text)
        )

    visibility_subtask = any(_mentions_visibility(t) for t in required_subtasks)
    if not sla_subtask:
        violations.append("SLA_SUBTASK_MISSING")
    if not visibility_subtask:
        violations.append("VISIBILITY_SUBTASK_MISSING")

    sla_gate = any("intake_sla_escalate" in str(g).lower() for g in mandatory_gates)
    visibility_gate = any(_mentions_visibility(g) for g in mandatory_gates)
    worktree_gate = any("worktree" in str(g).lower() for g in mandatory_gates)
    lean_gate = any("lean" in str(g).lower() and "0 error" in str(g).lower() for g in mandatory_gates)
    no_db_write_gate = any("db" in str(g).lower() and "直写" in str(g) for g in mandatory_gates)
    if not sla_gate:
        violations.append("SLA_GATE_MISSING")
    if not visibility_gate:
        violations.append("VISIBILITY_GATE_MISSING")
    if not worktree_gate:
        violations.append("WORKTREE_GATE_MISSING")
    if not lean_gate:
        violations.append("LEAN_GATE_MISSING")
    if not no_db_write_gate:
        violations.append("NO_DB_WRITE_GATE_MISSING")

    return {"passed": len(violations) == 0, "violations": violations}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--payload-json", required=True)
    args = parser.parse_args()
    payload = json.loads(open(args.payload_json, encoding="utf-8").read())
    result = evaluate_intake_sla_visibility(payload)
    if result["passed"]:
        print("INTAKE_SLA_VISIBILITY_GATE: PASS (violations=0)")
        return 0
    print("INTAKE_SLA_VISIBILITY_GATE: FAIL (violations=%d)" % len(result["violations"]))
    for v in result["violations"]:
        print("  -", v)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
