#!/usr/bin/env python3
"""Deterministic gate mirroring Lean Module 23 (PersonalThinShellBoundary).

Verifies that `personal` remains a thin API + UI rendering shell while all workflow
triage, routing, and state-machine orchestration live exclusively in `svc-workflow`.
"""
from __future__ import annotations

import argparse
import json
from typing import Any

THIN_SHELL_OPS = frozenset({"INGRESS_FORWARD", "CARD_RENDER", "ANSWER_RELAY"})
ALL_OPS = THIN_SHELL_OPS | frozenset({"WORKFLOW_TRIAGE_OR_ROUTING", "FOREIGN_DB_SCAN"})
VALID_LAYERS = frozenset({"PERSONAL_SHELL", "SVC_WORKFLOW_ENGINE"})
VALID_CARD_SOURCES = frozenset({
    "SVC_WORKFLOW_DECISION_CONTRACT",
    "LOCAL_TRIAGE_TABLE",
    "FOREIGN_SQLITE_BYPASS",
})


def is_compliant_operation(
    *,
    executor: str,
    op: str,
    card_source: str = "SVC_WORKFLOW_DECISION_CONTRACT",
) -> bool:
    if executor not in VALID_LAYERS:
        raise ValueError(f"invalid executor: {executor!r}")
    if op not in ALL_OPS:
        raise ValueError(f"invalid op: {op!r}")
    if card_source not in VALID_CARD_SOURCES:
        raise ValueError(f"invalid card_source: {card_source!r}")

    if executor == "PERSONAL_SHELL":
        if op not in THIN_SHELL_OPS:
            return False
        if op == "CARD_RENDER":
            return card_source == "SVC_WORKFLOW_DECISION_CONTRACT"
        return True
    return op != "FOREIGN_DB_SCAN"


def zero_personal_code_for_new_workflow(
    *,
    new_workflow_added: bool,
    personal_code_changed: bool,
) -> bool:
    return (not bool(new_workflow_added)) or (not bool(personal_code_changed))


def evaluate_boundary(payload: dict[str, Any]) -> dict[str, Any]:
    executor = str(payload.get("executor") or "PERSONAL_SHELL")
    op = str(payload.get("op") or "INGRESS_FORWARD")
    card_source = str(payload.get("card_source") or "SVC_WORKFLOW_DECISION_CONTRACT")
    new_wf = bool(payload.get("new_workflow_added", False))
    personal_changed = bool(payload.get("personal_code_changed", False))

    op_ok = is_compliant_operation(executor=executor, op=op, card_source=card_source)
    wf_ok = zero_personal_code_for_new_workflow(
        new_workflow_added=new_wf,
        personal_code_changed=personal_changed,
    )
    return {
        "operation_compliant": op_ok,
        "zero_personal_code_compliant": wf_ok,
        "pass": op_ok and wf_ok,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate PersonalThinShellBoundary compliance.")
    parser.add_argument("--payload-json", required=True, help="JSON object describing an operation")
    args = parser.parse_args(argv)
    res = evaluate_boundary(json.loads(args.payload_json))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
