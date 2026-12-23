#!/usr/bin/env python3
"""Deterministic gate mirroring Lean Module 22 (OwnerPendingToHumanDecisionCard).

Evaluates `OWNER_PENDING` assistance cases and determines:
  1. Whether the case must escalate to `HUMAN_REQUIRED` (`PERSONAL_DECISION`) for `personal`
     card projection (`WorkflowDecisionService` + `build_workflow_decision_card`).
  2. Whether a `PERSONAL_DECISION` card is eligible to project without duplicating an already
     projected revision.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

DEFAULT_SLA_MINUTES = 240  # 4 hours


def must_escalate_to_human(
    *,
    owner_can_resolve: bool,
    requires_human_authority: bool,
    age_minutes: int,
    sla_minutes: int = DEFAULT_SLA_MINUTES,
) -> bool:
    return bool(requires_human_authority or (not owner_can_resolve) or (age_minutes >= sla_minutes))


def step_owner_pending(
    *,
    state: str,
    owner_can_resolve: bool,
    requires_human_authority: bool,
    age_minutes: int,
    sla_minutes: int = DEFAULT_SLA_MINUTES,
) -> str:
    if state != "OWNER_PENDING":
        return state
    if must_escalate_to_human(
        owner_can_resolve=owner_can_resolve,
        requires_human_authority=requires_human_authority,
        age_minutes=age_minutes,
        sla_minutes=sla_minutes,
    ):
        return "HUMAN_REQUIRED"
    return "OWNER_PENDING"


def should_project_card(
    *,
    state: str,
    has_valid_options: bool,
    source_revision: int,
    card_projected: bool,
) -> bool:
    return (
        state == "HUMAN_REQUIRED"
        and bool(has_valid_options)
        and isinstance(source_revision, int)
        and source_revision >= 1
        and (not bool(card_projected))
    )


def evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    state = str(case.get("state") or "OWNER_PENDING")
    owner_can_resolve = bool(case.get("owner_can_resolve", False))
    requires_human = bool(case.get("requires_human_authority", False))
    age_minutes = int(case.get("age_minutes", 0))
    sla_minutes = int(case.get("sla_minutes", DEFAULT_SLA_MINUTES))
    has_valid_options = bool(case.get("has_valid_options", False))
    source_revision = int(case.get("source_revision", 1))
    card_projected = bool(case.get("card_projected", False))

    next_state = step_owner_pending(
        state=state,
        owner_can_resolve=owner_can_resolve,
        requires_human_authority=requires_human,
        age_minutes=age_minutes,
        sla_minutes=sla_minutes,
    )
    project = should_project_card(
        state=next_state,
        has_valid_options=has_valid_options,
        source_revision=source_revision,
        card_projected=card_projected,
    )
    return {
        "next_state": next_state,
        "escalated_to_human_card": state == "OWNER_PENDING" and next_state == "HUMAN_REQUIRED",
        "should_project_card": project,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate OWNER_PENDING -> HUMAN_REQUIRED card escalation rules.")
    parser.add_argument("--case-json", required=True, help="JSON object describing an assistance case")
    args = parser.parse_args(argv)
    res = evaluate_case(json.loads(args.case_json))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
