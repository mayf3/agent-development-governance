#!/usr/bin/env python3
"""Deterministic gate mirroring Lean Module 24 (EndToEndWorkflowLiveness).

Validates that every workflow definition / runtime configuration enforces bounded
anti-livelock caps (`max_rework`, `max_owner_bounces`, `sla_minutes`) so the composite
pipeline (`personal` -> `svc-workflow` -> `OWNER_PENDING` -> `HUMAN_REQUIRED`) is
provably deadlock-free and livelock-free.
"""
from __future__ import annotations

import argparse
import json
from typing import Any

PHASE_WEIGHT = {
    "INGRESS": 6,
    "INTAKE": 5,
    "OWNER_PENDING": 4,
    "BUILD": 3,
    "VERIFY": 2,
    "HUMAN_REQUIRED_CARD": 0,
    "DONE": 0,
    "CANCELLED": 0,
}

RESTING_OR_TERMINAL = frozenset({"DONE", "CANCELLED", "HUMAN_REQUIRED_CARD"})


def remaining_machine_budget(
    *,
    phase: str,
    rework_left: int,
    owner_bounces_left: int,
    sla_ticks_left: int,
) -> int:
    if phase not in PHASE_WEIGHT:
        raise ValueError(f"invalid phase: {phase!r}")
    if rework_left < 0 or owner_bounces_left < 0 or sla_ticks_left < 0:
        raise ValueError("budgets must be non-negative")
    return owner_bounces_left * 100 + rework_left * 10 + sla_ticks_left + PHASE_WEIGHT[phase]


def check_liveness_config(cfg: dict[str, Any]) -> dict[str, Any]:
    violations: list[str] = []
    max_rework = cfg.get("max_rework")
    max_owner_bounces = cfg.get("max_owner_bounces")
    sla_minutes = cfg.get("owner_pending_sla_minutes")

    if not isinstance(max_rework, int) or max_rework < 1 or max_rework > 20:
        violations.append("max_rework must be an integer in [1, 20] to prevent build<->verify livelock")
    if not isinstance(max_owner_bounces, int) or max_owner_bounces < 1 or max_owner_bounces > 10:
        violations.append("max_owner_bounces must be an integer in [1, 10] to prevent ownerPending oscillation")
    if not isinstance(sla_minutes, int) or sla_minutes < 1 or sla_minutes > 1440:
        violations.append("owner_pending_sla_minutes must be an integer in [1, 1440] to bound silent wait")

    return {
        "pass": len(violations) == 0,
        "violations": violations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Module 24 E2E workflow liveness bounds.")
    parser.add_argument("--config-json", required=True, help="JSON object with liveness caps")
    args = parser.parse_args(argv)
    res = check_liveness_config(json.loads(args.config_json))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
