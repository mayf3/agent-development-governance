#!/usr/bin/env python3
"""L2 Independent Deterministic Circuit Breaker (Formal Spec: Step.circuitTrip).

Runs independently of svc-workflow (8989). Evaluates local outbox dead-letters
and consecutive error counters; if thresholds are breached, atomically writes
a local breaker state file forcing relay shadow_mode=true and escalating to L3.
"""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class BreakerThresholds:
    max_dead_letters: int = 1
    max_pending_age_seconds: int = 1800
    max_consecutive_errors: int = 3


def inspect_outbox_db(db_path: Path) -> dict[str, Any]:
    if not db_path.is_file():
        return {"db": str(db_path), "exists": False, "pending": 0, "dead_letter": 0, "oldest_pending_age_s": 0}
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        pending = int(conn.execute("SELECT COUNT(*) AS c FROM outbox_entries WHERE status = 'PENDING'").fetchone()["c"])
        dead = int(conn.execute("SELECT COUNT(*) AS c FROM outbox_entries WHERE status = 'DEAD_LETTER'").fetchone()["c"])
        oldest = conn.execute("SELECT MIN(created_at) AS m FROM outbox_entries WHERE status = 'PENDING'").fetchone()["m"]
        age_s = max(0, int(time.time() - float(oldest))) if oldest is not None else 0
        return {
            "db": str(db_path),
            "exists": True,
            "pending": pending,
            "dead_letter": dead,
            "oldest_pending_age_s": age_s,
        }
    finally:
        conn.close()


def evaluate_circuit_breaker(
    *,
    outbox_dbs: list[Path],
    consecutive_errors: int = 0,
    thresholds: BreakerThresholds | None = None,
) -> dict[str, Any]:
    th = thresholds or BreakerThresholds()
    scans = [inspect_outbox_db(p) for p in outbox_dbs]
    total_dead = sum(s["dead_letter"] for s in scans)
    total_pending = sum(s["pending"] for s in scans)
    max_age = max((s["oldest_pending_age_s"] for s in scans), default=0)

    reasons: list[str] = []
    if total_dead >= th.max_dead_letters:
        reasons.append(f"dead_letter_count={total_dead} >= {th.max_dead_letters}")
    if total_pending > 0 and max_age >= th.max_pending_age_seconds:
        reasons.append(f"oldest_pending_age_s={max_age} >= {th.max_pending_age_seconds}")
    if consecutive_errors >= th.max_consecutive_errors:
        reasons.append(f"consecutive_errors={consecutive_errors} >= {th.max_consecutive_errors}")

    tripped = len(reasons) > 0
    return {
        "schema_version": "l2-circuit-breaker.v1",
        "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "state": "CIRCUIT_OPEN" if tripped else "CLOSED",
        "force_shadow_mode": tripped,
        "escalate_to_human_cockpit": tripped,
        "reasons": reasons,
        "metrics": {
            "total_dead_letters": total_dead,
            "total_pending": total_pending,
            "max_pending_age_s": max_age,
            "consecutive_errors": consecutive_errors,
        },
        "outboxes": scans,
    }


def write_breaker_state_atomic(state_path: Path, state: dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".relay-breaker.", dir=str(state_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, state_path)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
