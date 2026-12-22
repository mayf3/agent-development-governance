#!/usr/bin/env python3
"""Deterministic OWNER_PENDING reconciler implementing Lean Module 12 (OwnerPendingTerminationAndTTL).

Eliminates the absorbing-state deadlock where repeated POST /execution-escalations
returns escalated=false without waking the Domain Owner or exiting OWNER_PENDING.
"""
from __future__ import annotations

import json
from typing import Any

INTERNAL_FAULTS = {
    "missing_upstream_input",
    "stale_definition_or_superseded",
    "domain_arbiter_resolvable",
}
HUMAN_ONLY_FAULT = "human_only_policy_or_auth"
ALL_FAULTS = INTERNAL_FAULTS | {HUMAN_ONLY_FAULT}


def classify_fault(reason: str, is_superseded: bool = False, is_stale_definition: bool = False) -> str:
    """Classify an assistance case into one of the 4 formal FaultClass buckets."""
    if is_superseded or is_stale_definition:
        return "stale_definition_or_superseded"
    low = (reason or "").lower()
    if any(k in low for k in ("cookie", "login_required", "re-auth", "reauth", "human_policy", "approval_required")):
        return HUMAN_ONLY_FAULT
    if any(k in low for k in ("incomplete", "missing", "outline", "upstream", "缺大纲", "缺材料")):
        return "missing_upstream_input"
    if any(k in low for k in ("422", "submission_validation_failed", "definition_not_found", "superseded", "stale")):
        return "stale_definition_or_superseded"
    return "domain_arbiter_resolvable"


def deterministic_exit_state(fault_class: str) -> str:
    if fault_class == "missing_upstream_input":
        return "RETURNED_TO_UPSTREAM"
    if fault_class == "stale_definition_or_superseded":
        return "SUPERSEDED"
    if fault_class == "domain_arbiter_resolvable":
        return "RETURNED_TO_UPSTREAM"
    if fault_class == HUMAN_ONLY_FAULT:
        return "DEFERRED"
    raise ValueError(f"Unknown fault_class: {fault_class}")


def decide_owner_pending_action(
    state: str,
    fault_class: str,
    age_hours: float,
    *,
    t_reassign: float = 4.0,
    t_max: float = 24.0,
) -> dict[str, Any]:
    """Pure decision function matching OwnerPendingTerminationAndTTL.governedStep & routeNotification."""
    if fault_class not in ALL_FAULTS:
        raise ValueError(f"Invalid fault_class: {fault_class}")

    if state not in ("OWNER_PENDING", "REASSIGNED_TO_ARBITER"):
        return {
            "next_state": state,
            "action": "noop",
            "notify_target": "none",
            "must_wake_principal": False,
        }

    # Bounded TTL exit (guarantees no case remains in OWNER_PENDING past t_max)
    if age_hours > t_max:
        exit_st = deterministic_exit_state(fault_class)
        return {
            "next_state": exit_st,
            "action": f"auto_exit_{exit_st.lower()}",
            "notify_target": "human_inbox" if fault_class == HUMAN_ONLY_FAULT else "domain_arbiter",
            "must_wake_principal": fault_class != HUMAN_ONLY_FAULT,
        }

    # Tier 1 escalation: past t_reassign
    if age_hours > t_reassign:
        if fault_class == HUMAN_ONLY_FAULT:
            return {
                "next_state": "HUMAN_REQUIRED",
                "action": "escalate_to_human_inbox",
                "notify_target": "human_inbox",
                "must_wake_principal": False,
            }
        return {
            "next_state": "REASSIGNED_TO_ARBITER",
            "action": "reassign_and_wake_domain_arbiter",
            "notify_target": "domain_arbiter",
            "must_wake_principal": True,
        }

    # Within initial SLA: actively wake the assigned Domain Owner Agent once
    return {
        "next_state": state,
        "action": "wake_domain_owner",
        "notify_target": "none",
        "must_wake_principal": True,
    }


if __name__ == "__main__":
    sample = decide_owner_pending_action("OWNER_PENDING", "missing_upstream_input", age_hours=10.0)
    print(json.dumps(sample, ensure_ascii=False, indent=2))
