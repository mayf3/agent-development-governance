#!/usr/bin/env python3
"""Deterministic gate mirroring Lean Module 22 v2 (OwnerPendingToHumanDecisionCard).

Dual-path escalation model:
  1. Primary Path (`OWNER_AGENT_EXPLICIT`): the Domain Owner Agent triages `OWNER_PENDING`
     and explicitly invokes `escalate_to_human` when it realizes it cannot resolve.
  2. Fallback Safety-Net (`SLA_TIMEOUT_BACKSTOP`): only when `owner_action == NO_ACTION_YET`
     and `age_minutes >= sla_minutes` does the system auto-escalate to prevent silent starvation.
"""
from __future__ import annotations

import argparse
import json
from typing import Any

DEFAULT_SLA_MINUTES = 240  # 4 hours
VALID_OWNER_ACTIONS = {"NO_ACTION_YET", "RESOLVE_CASE", "ESCALATE_TO_HUMAN"}


def step_owner_pending(
    *,
    state: str,
    owner_action: str,
    age_minutes: int,
    sla_minutes: int = DEFAULT_SLA_MINUTES,
) -> tuple[str, str]:
    if owner_action not in VALID_OWNER_ACTIONS:
        raise ValueError(f"invalid owner_action: {owner_action!r}")
    if state != "OWNER_PENDING":
        return state, "NONE"
    if owner_action == "RESOLVE_CASE":
        return "RESOLVED_BY_OWNER", "NONE"
    if owner_action == "ESCALATE_TO_HUMAN":
        return "HUMAN_REQUIRED", "OWNER_AGENT_EXPLICIT"
    if age_minutes >= sla_minutes:
        return "HUMAN_REQUIRED", "SLA_TIMEOUT_BACKSTOP"
    return "OWNER_PENDING", "NONE"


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
    owner_action = str(case.get("owner_action") or "NO_ACTION_YET")
    age_minutes = int(case.get("age_minutes", 0))
    sla_minutes = int(case.get("sla_minutes", DEFAULT_SLA_MINUTES))
    has_valid_options = bool(case.get("has_valid_options", False))
    source_revision = int(case.get("source_revision", 1))
    card_projected = bool(case.get("card_projected", False))

    next_state, escalation_origin = step_owner_pending(
        state=state,
        owner_action=owner_action,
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
        "escalation_origin": escalation_origin,
        "escalated_to_human_card": state == "OWNER_PENDING" and next_state == "HUMAN_REQUIRED",
        "should_project_card": project,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate OWNER_PENDING dual-path escalation rules.")
    parser.add_argument("--case-json", required=True, help="JSON object describing an assistance case")
    args = parser.parse_args(argv)
    res = evaluate_case(json.loads(args.case_json))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
