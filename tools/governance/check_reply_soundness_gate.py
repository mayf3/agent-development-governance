#!/usr/bin/env python3
"""Deterministic gate mirroring Lean Module 24 (ReplySoundnessAndLiveness).

Enforces Proof-Carrying Reply invariants:
  1. READ_ONLY sessions cannot hold write witnesses, promise future actions, or claim SYSTEM ball ownership.
  2. DIRECTIVE intents without a verified write witness must keep ball_owner=USER and set has_escalation=True.
  3. Cited fact timestamps must be >= latest_verified_ts (no stale-fact override).
"""
from __future__ import annotations

import argparse
import json
from typing import Any

VALID_CAPABILITIES = frozenset({"READ_ONLY", "PROPOSE_ONLY", "DISPATCH", "COMMIT"})
VALID_INTENTS = frozenset({"QUERY", "DIRECTIVE"})
VALID_BALL_OWNERS = frozenset({"USER", "SYSTEM"})


def evaluate_reply_soundness(payload: dict[str, Any]) -> dict[str, Any]:
    cap = str(payload.get("capability") or "READ_ONLY").upper()
    intent = str(payload.get("intent") or "QUERY").upper()
    ball_owner = str(payload.get("ball_owner") or "USER").upper()

    if cap not in VALID_CAPABILITIES:
        raise ValueError(f"invalid capability: {cap!r}")
    if intent not in VALID_INTENTS:
        raise ValueError(f"invalid intent: {intent!r}")
    if ball_owner not in VALID_BALL_OWNERS:
        raise ValueError(f"invalid ball_owner: {ball_owner!r}")

    write_witness_id = payload.get("write_witness_id")
    ball_witness_id = payload.get("ball_witness_id")
    claims_future_action = bool(payload.get("claims_future_action", False))
    has_escalation = bool(payload.get("has_escalation", False))
    latest_verified_ts = int(payload.get("latest_verified_ts", 0))
    cited_fact_ts = payload.get("cited_fact_ts")

    violations: list[str] = []

    # Axiom: READ_ONLY cannot hold a write witness
    if cap == "READ_ONLY" and write_witness_id is not None:
        violations.append("READ_ONLY_CANNOT_HOLD_WRITE_WITNESS")

    effective_witness = None if cap == "READ_ONLY" else write_witness_id

    # Invariant 1: Effect Soundness
    if claims_future_action and effective_witness is None:
        violations.append("UNBACKED_FUTURE_ACTION_PROMISE")

    # Invariant 2: Anti-Silent-Deadlock Ball Ownership
    if ball_owner == "SYSTEM":
        if effective_witness is None or ball_witness_id != effective_witness:
            violations.append("UNWITNESSED_SYSTEM_BALL_OWNERSHIP")

    # Invariant 3: Directive Escalation Liveness
    if intent == "DIRECTIVE" and effective_witness is None:
        if ball_owner != "USER":
            violations.append("DIRECTIVE_WITHOUT_WITNESS_MUST_KEEP_USER_BALL")
        if not has_escalation:
            violations.append("DIRECTIVE_WITHOUT_WITNESS_MUST_ESCALATE")

    # Invariant 4: Epistemic Monotonicity
    if cited_fact_ts is not None and int(cited_fact_ts) < latest_verified_ts:
        violations.append("STALE_FACT_CITATION")

    return {
        "pass": len(violations) == 0,
        "violations": violations,
    }


def enforce_safe_reply(payload: dict[str, Any]) -> dict[str, Any]:
    """Deterministically sanitize a reply envelope so it satisfies ValidReply."""
    safe = dict(payload)
    cap = str(safe.get("capability") or "READ_ONLY").upper()
    intent = str(safe.get("intent") or "QUERY").upper()
    latest_verified_ts = int(safe.get("latest_verified_ts", 0))

    if cap == "READ_ONLY":
        safe["write_witness_id"] = None

    effective_witness = safe.get("write_witness_id")

    if effective_witness is None:
        safe["claims_future_action"] = False
        safe["ball_owner"] = "USER"
        safe["ball_witness_id"] = None
        if intent == "DIRECTIVE":
            safe["has_escalation"] = True

    if safe.get("cited_fact_ts") is not None and int(safe["cited_fact_ts"]) < latest_verified_ts:
        safe["cited_fact_ts"] = None

    return safe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate ReplySoundnessAndLiveness compliance.")
    parser.add_argument("--payload-json", required=True, help="JSON object describing reply envelope")
    args = parser.parse_args(argv)
    res = evaluate_reply_soundness(json.loads(args.payload_json))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
