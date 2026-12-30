#!/usr/bin/env python3
"""
verify_governance_patch.py — Formal Verification & Closed-Loop Governance Evaluator.

Implements the mathematical model from docs/rationale/autonomous-governance/AUTONOMOUS_GOVERNANCE_SPEC_V1.md:
- Theorem 1: Hard Safety Invariants (I1 ownership, I2 prompt hygiene <=150/150/80,
             I3 human gate on external publish, I4 DAG integrity + rollback anchor).
- Theorem 2: L0 Fault Isolation (circuit-breaker short-circuit when H_t != 1).
- Theorem 3: Discrete Lyapunov Potential V(x_t, theta_k) + Lexicographic Termination
             bound K_total <= K_max * (V_0 + |Sigma|).
- Theorem 4: Timescale separation cooldown T_cool >= T_window + Delta_flush and
             domain-level mutual exclusion lock.

100% read-only by default; never reads or prints secret/token values.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sqlite3
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

DEFAULT_WEIGHTS = {"stall": 3, "err": 2, "drift": 2, "unlanded": 3}
DEFAULT_HYGIENE_LIMITS = {"AGENTS.md": 150, "MEMORY.md": 150, "SOUL.md": 80}
FORBIDDEN_LEGACY_PORTS = (3100, 5174)


@dataclass(frozen=True)
class OperationalSnapshot:
    stalled_count: int
    workbench_error_classes: int
    config_drift_count: int
    unlanded_expected_count: int
    l0_healthy: bool
    has_runtime_bug: bool = False
    needs_value_gate: bool = False


@dataclass
class GovernanceState:
    failure_counts: Dict[str, int] = field(default_factory=dict)
    tripped_signatures: Set[str] = field(default_factory=set)
    domain_cooldown_until: Dict[str, float] = field(default_factory=dict)
    active_domain_locks: Set[str] = field(default_factory=set)
    k_max: int = 2
    b_max_per_round: int = 2

    def remaining_budget(self, signatures: Iterable[str]) -> int:
        return sum(max(0, self.k_max - self.failure_counts.get(s, 0)) for s in signatures)


def compute_lyapunov_potential(
    snap: OperationalSnapshot,
    weights: Mapping[str, int] = DEFAULT_WEIGHTS,
) -> int:
    """Discrete well-founded Lyapunov potential V(x_t, theta_k) in Z_{>=0}."""
    for k in ("stall", "err", "drift", "unlanded"):
        if weights[k] <= 0:
            raise ValueError(f"Weight '{k}' must be a positive integer.")
    if min(
        snap.stalled_count,
        snap.workbench_error_classes,
        snap.config_drift_count,
        snap.unlanded_expected_count,
    ) < 0:
        raise ValueError("Operational counts must be non-negative integers.")
    return (
        weights["stall"] * snap.stalled_count
        + weights["err"] * snap.workbench_error_classes
        + weights["drift"] * snap.config_drift_count
        + weights["unlanded"] * snap.unlanded_expected_count
    )


def classify_and_route(snap: OperationalSnapshot) -> str:
    """
    Mutually exclusive attribution router D(y_t).
    Theorem 2: L0 fault (l0_healthy == False) strictly short-circuits to CIRCUIT_OPEN.
    """
    if not snap.l0_healthy:
        return "CIRCUIT_OPEN"
    if snap.config_drift_count > 0 or snap.workbench_error_classes > 0 or snap.unlanded_expected_count > 0:
        return "GOV_TICKET"
    if snap.has_runtime_bug:
        return "DEBUG_TICKET"
    if snap.needs_value_gate:
        return "HUMAN_GATE"
    if snap.stalled_count > 0:
        return "GOV_TICKET"
    return "NO_OP"


def is_valid_dag(nodes: Sequence[str], edges: Sequence[Tuple[str, str]]) -> bool:
    """Verify graph acyclicity (Kahn's topological sort) and valid endpoints."""
    node_set = set(nodes)
    if not node_set:
        return False
    indeg = {n: 0 for n in node_set}
    adj: Dict[str, List[str]] = {n: [] for n in node_set}
    for u, v in edges:
        if u not in node_set or v not in node_set:
            return False
        adj[u].append(v)
        indeg[v] += 1
    queue = [n for n, d in indeg.items() if d == 0]
    visited = 0
    while queue:
        cur = queue.pop()
        visited += 1
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    return visited == len(node_set)


def check_static_invariants(
    *,
    actor: str,
    allowed_owners: Iterable[str],
    cross_domain_transition: bool,
    contract_line_counts: Mapping[str, int],
    contract_texts: Mapping[str, str],
    external_publish_requested: bool,
    human_gate_approved: bool,
    dag_nodes: Sequence[str],
    dag_edges: Sequence[Tuple[str, str]],
    has_rollback_snapshot: bool,
    hygiene_limits: Mapping[str, int] = DEFAULT_HYGIENE_LIMITS,
    forbidden_ports: Sequence[int] = FORBIDDEN_LEGACY_PORTS,
) -> Tuple[bool, List[str]]:
    """
    Validate Hard Safety Invariants I1-I4 (Theorem 1).
    Returns (passed, list_of_violations).
    """
    violations: List[str] = []

    # I1: Domain Ownership & zero cross-domain proxy transition
    if actor not in set(allowed_owners):
        violations.append(f"I1_OWNERSHIP: actor '{actor}' is not an authorized Domain Owner")
    if cross_domain_transition:
        violations.append("I1_CROSS_DOMAIN_TRANSITION: proxy transition across domains is forbidden")

    # I2: Prompt/Contract hygiene bounds & zero legacy port references
    for filename, count in contract_line_counts.items():
        limit = hygiene_limits.get(filename)
        if limit is not None and count > limit:
            violations.append(f"I2_HYGIENE: {filename} has {count} lines (limit <= {limit})")
    for filename, text in contract_texts.items():
        for port in forbidden_ports:
            if re.search(rf"(?<!\d){port}(?!\d)", text):
                violations.append(f"I2_LEGACY_PORT: {filename} references retired port {port}")

    # I3: External publication human gate
    if external_publish_requested and not human_gate_approved:
        violations.append("I3_HUMAN_GATE: external publish attempted without APPROVED 18770 gate")

    # I4: DAG integrity & rollback anchor
    if not is_valid_dag(dag_nodes, dag_edges):
        violations.append("I4_INVALID_DAG: candidate workflow graph is empty, cyclic, or has dangling edges")
    if not has_rollback_snapshot:
        violations.append("I4_NO_SNAPSHOT: rollback anchor snapshot(theta_k) is missing")

    return (len(violations) == 0, violations)


def evaluate_gated_commit(
    *,
    state: GovernanceState,
    signature: str,
    domain: str,
    now_ts: float,
    v_pre: int,
    v_post: int,
    static_ok: bool,
    canary_ok: bool,
    t_window_sec: float,
    delta_flush_sec: float = 60.0,
) -> Dict[str, Any]:
    """
    Execute Trust-Region Gated Commit + Circuit Breaker (Theorems 3 & 4).
    Mutates `state` atomically and returns a structured decision receipt.
    """
    if signature in state.tripped_signatures or state.failure_counts.get(signature, 0) >= state.k_max:
        state.tripped_signatures.add(signature)
        return {"decision": "ESCALATE_HUMAN_GATE", "reason": "signature_already_tripped", "v_next": v_pre}

    cooldown_until = state.domain_cooldown_until.get(domain, 0.0)
    if now_ts < cooldown_until:
        return {"decision": "DEFER_COOLDOWN", "reason": "timescale_separation_guard", "v_next": v_pre}

    if domain in state.active_domain_locks:
        return {"decision": "DEFER_LOCKED", "reason": "domain_mutex_busy", "v_next": v_pre}

    t_cool = max(t_window_sec + max(delta_flush_sec, 60.0), 60.0)

    if static_ok and canary_ok and v_post < v_pre:
        state.failure_counts[signature] = 0
        state.domain_cooldown_until[domain] = now_ts + t_cool
        return {
            "decision": "COMMIT",
            "v_pre": v_pre,
            "v_next": v_post,
            "delta_v": v_post - v_pre,
            "cooldown_until": state.domain_cooldown_until[domain],
        }

    new_count = state.failure_counts.get(signature, 0) + 1
    state.failure_counts[signature] = new_count
    tripped = new_count >= state.k_max
    if tripped:
        state.tripped_signatures.add(signature)
    return {
        "decision": "ROLLBACK_AND_ESCALATE" if tripped else "ROLLBACK",
        "v_pre": v_pre,
        "v_next": v_pre,
        "failure_count": new_count,
        "tripped": tripped,
    }


def read_l0_alert_status(
    alerts_log_path: str = os.path.expanduser("~/Library/Logs/svc-workflow/alerts.log"),
    monitor_log_path: str = os.path.expanduser("~/Library/Logs/svc-workflow/monitor.log"),
) -> Dict[str, Any]:
    """Read-only L0 circuit-breaker signal from alerts.log and monitor.log."""
    last_alert = ""
    last_recovered = ""
    if os.path.exists(alerts_log_path):
        with open(alerts_log_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f.readlines()[-200:]:
                s = line.strip()
                if "ALERT:" in s:
                    last_alert = s
                elif "RECOVERED:" in s:
                    last_recovered = s

    last_monitor_ok = False
    last_monitor_line = ""
    if os.path.exists(monitor_log_path):
        with open(monitor_log_path, "r", encoding="utf-8", errors="replace") as f:
            lines = [ln.strip() for ln in f.readlines()[-10:] if ln.strip()]
            if lines:
                last_monitor_line = lines[-1]
                last_monitor_ok = "OK " in last_monitor_line and "healthz=200" in last_monitor_line

    # Compare ISO timestamps in brackets [YYYY-MM-DDTHH:MM:SS+0800]
    ts_re = re.compile(r"\[(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{4})\]")
    m_a = ts_re.search(last_alert)
    m_r = ts_re.search(last_recovered)
    m_m = ts_re.search(last_monitor_line)

    alert_ts = m_a.group(1) if m_a else ""
    rec_ts = m_r.group(1) if m_r else ""
    mon_ts = m_m.group(1) if m_m else ""

    # Circuit is open if an ALERT is newer than both RECOVERED and latest OK monitor heartbeat
    # (except proxy/credential alerts that monitor.log OK alone does not clear unless newer RECOVERED)
    unrecovered_alert = bool(alert_ts and (not rec_ts or alert_ts > rec_ts))
    # If the unrecovered alert is a non-healthz alert (e.g. proxy 12000 or codex TTL) within 30m, keep open
    circuit_open = False
    if unrecovered_alert:
        if not last_monitor_ok:
            circuit_open = True
        elif any(k in last_alert for k in ("12000", "TTL", "凭据")):
            # Check if alert is within last 30 minutes of monitor timestamp
            try:
                t_a = dt.datetime.strptime(alert_ts, "%Y-%m-%dT%H:%M:%S%z")
                t_ref = dt.datetime.strptime(mon_ts, "%Y-%m-%dT%H:%M:%S%z") if mon_ts else dt.datetime.now(dt.timezone.utc)
                if (t_ref - t_a).total_seconds() <= 1800:
                    circuit_open = True
            except ValueError:
                circuit_open = True

    return {
        "l0_circuit_open": circuit_open,
        "last_monitor_ok": last_monitor_ok,
        "last_alert_ts": alert_ts,
        "last_recovered_ts": rec_ts,
        "last_monitor_ts": mon_ts,
    }


def collect_local_readonly_snapshot(ssot_path: str) -> Dict[str, Any]:
    """Collect a safe, read-only snapshot of local workbench health and SSOT drift."""
    with open(ssot_path, "r", encoding="utf-8") as f:
        ssot = json.load(f)

    l0 = read_l0_alert_status()

    # Count pending_governance_migration workflows in SSOT
    drift_items = [
        w["name"]
        for w in ssot.get("workflows", [])
        if w.get("status") != "migrated"
    ]

    # Check publish-server.log for 401/5xx lines
    publish_401 = 0
    publish_5xx = 0
    plog = os.path.expanduser("~/workspace/project/publish/var/publish-server.log")
    if os.path.exists(plog):
        with open(plog, "r", encoding="utf-8", errors="replace") as f:
            for line in f.readlines()[-200:]:
                if '" 401 ' in line:
                    publish_401 += 1
                elif re.search(r'" 5\d\d ', line):
                    publish_5xx += 1

    # Check latest release timestamp (read-only sqlite)
    latest_release_at = None
    pdb = os.path.expanduser("~/workspace/project/publish/var/distribution.sqlite3")
    if os.path.exists(pdb):
        try:
            con = sqlite3.connect(f"file:{pdb}?mode=ro", uri=True)
            row = con.execute("SELECT created_at FROM releases ORDER BY created_at DESC LIMIT 1").fetchone()
            latest_release_at = row[0] if row else None
            con.close()
        except sqlite3.Error:
            pass

    err_classes = (1 if publish_401 > 0 else 0) + (1 if publish_5xx > 0 else 0)
    snap = OperationalSnapshot(
        stalled_count=0,
        workbench_error_classes=err_classes,
        config_drift_count=len(drift_items),
        unlanded_expected_count=0,
        l0_healthy=not l0["l0_circuit_open"],
    )
    return {
        "l0": l0,
        "publish_401_recent": publish_401,
        "publish_5xx_recent": publish_5xx,
        "latest_release_at": latest_release_at,
        "pending_migration_workflows": drift_items,
        "lyapunov_potential_v": compute_lyapunov_potential(snap, ssot["policy"]["weights"]),
        "route_decision": classify_and_route(snap),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Autonomous Governance Formal Verifier (Read-Only)")
    parser.add_argument(
        "--ssot",
        default=os.path.join(os.path.dirname(__file__), "governance-ssot.json"),
        help="Path to governance-ssot.json",
    )
    args = parser.parse_args()
    result = collect_local_readonly_snapshot(args.ssot)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
