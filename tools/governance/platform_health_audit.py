#!/usr/bin/env python3
"""Read-Only Platform Health Audit CLI (3-second pre-flight & daily diagnostic).

Scans local agent-core runtime state without mutating any file or leaking any secret:
1. Active turn fences in `control/turn-recovery-v3.json` (ControlPlaneRecovery Axiom 1/4)
2. Split-brain `delivery_failed` / `trusted_not_executed_terminal` orphans & stuck
   `unfinished_visit_recheck` backlogs in `workflow-execution/attempts.jsonl` (Axiom 2 & Module 7)
3. Scheduler job health in `scheduler/jobs.json` (enabled failed jobs, critical patrol &
   life-state observation jobs)
4. CLI/runtime version parity for `/usr/local/bin/agentcore-cron` vs live release symlink (Axiom 3)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_AGENT_CORE_DIR = Path.home() / ".local" / "services" / "agent-core"
DEFAULT_CRON_BIN = Path("/usr/local/bin/agentcore-cron")
DEFAULT_RELEASE_LINK = Path("/usr/local/libexec/agent-core/current")


def audit_turn_fences(turn_recovery_path: Path) -> dict[str, Any]:
    if not turn_recovery_path.is_file():
        return {"present": False, "active_fences": [], "status": "MISSING"}
    try:
        data = json.loads(turn_recovery_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"present": True, "active_fences": [], "status": "ERROR", "error": str(exc)}

    records = data.get("records") if isinstance(data, dict) else None
    active: list[dict[str, Any]] = []
    if isinstance(records, dict):
        items = list(records.values())
    elif isinstance(records, list):
        items = records
    else:
        items = []

    for rec in items:
        if not isinstance(rec, dict):
            continue
        state = str(rec.get("state") or rec.get("status") or "").lower()
        abandoned = bool(rec.get("abandoned") or rec.get("abandonedAt") or rec.get("releasedAt"))
        if ("fenced" in state or "fence" in state) and not abandoned:
            active.append({
                "agent_id": rec.get("agentId") or rec.get("agent_id") or "unknown",
                "state": state,
                "reason": rec.get("reason") or rec.get("fenceReason") or "",
            })

    return {
        "present": True,
        "runtime_epoch": data.get("runtimeEpoch") if isinstance(data, dict) else None,
        "active_fence_count": len(active),
        "active_fences": active[:20],
        "status": "OK" if len(active) == 0 else "ALERT_FENCED",
    }


def audit_workflow_attempts(attempts_path: Path, tail_lines: int = 300) -> dict[str, Any]:
    if not attempts_path.is_file():
        return {"present": False, "status": "MISSING"}

    lines = attempts_path.read_text(encoding="utf-8", errors="replace").splitlines()[-tail_lines:]
    latest_by_instance: dict[str, dict[str, Any]] = {}
    recheck_by_agent: Counter[str] = Counter()
    delivery_failed_recent: list[dict[str, Any]] = []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        inst = str(rec.get("workflowInstanceId") or "")
        kind = str(rec.get("kind") or "")
        agent = str(rec.get("agentId") or "unknown")
        reason = str(rec.get("reason") or rec.get("status") or "")
        exp_state = str(rec.get("expectedState") or "")
        if inst:
            latest_by_instance[inst] = {
                "kind": kind,
                "agent": agent,
                "reason": reason,
                "expected_state": exp_state,
            }
        if kind == "delivery_failed" or "trusted_not_executed_terminal" in reason:
            delivery_failed_recent.append({
                "instance_prefix": inst[:8],
                "agent": agent,
                "kind": kind,
                "reason": reason[:120],
            })
        if reason == "unfinished_visit_recheck":
            recheck_by_agent[agent] += 1

    orphan_candidates = [
        {"instance_prefix": k[:8], **v}
        for k, v in latest_by_instance.items()
        if v["kind"] == "delivery_failed" or "trusted_not_executed_terminal" in v["reason"]
    ]
    hot_review_agents = [
        {"agent": ag, "recheck_hits_in_tail": cnt}
        for ag, cnt in recheck_by_agent.most_common(5)
        if cnt >= 2
    ]

    needs_review_instances = [
        {"instance_prefix": k[:8], "agent": v["agent"], "reason": v["reason"]}
        for k, v in latest_by_instance.items()
        if v.get("expected_state") == "NEEDS_REVIEW"
    ]

    status = "OK"
    if orphan_candidates:
        status = "ALERT_ORPHANS"
    elif needs_review_instances:
        status = "ALERT_NEEDS_REVIEW"
    elif hot_review_agents:
        status = "WARN_QUEUE_BACKLOG"

    return {
        "present": True,
        "scanned_lines": len(lines),
        "orphan_candidate_count": len(orphan_candidates),
        "orphan_candidates": orphan_candidates[:15],
        "needs_review_count": len(needs_review_instances),
        "needs_review_instances": needs_review_instances[:20],
        "hot_unfinished_recheck_agents": hot_review_agents,
        "status": status,
    }


def audit_scheduler_jobs(jobs_path: Path) -> dict[str, Any]:
    if not jobs_path.is_file():
        return {"present": False, "status": "MISSING"}
    data = json.loads(jobs_path.read_text(encoding="utf-8"))
    jobs = data if isinstance(data, list) else data.get("jobs", [])

    enabled_jobs = [j for j in jobs if j.get("enabled")]
    failed_enabled: list[dict[str, Any]] = []
    critical_watch: list[dict[str, Any]] = []
    critical_keywords = (
        "HR 平台级协助单超时巡检",
        "每晚随想沉淀",
        "daily-life-state-thought-dissection",
        "每日灵魂拷问",
        "龙虾进化日报",
    )

    for j in enabled_jobs:
        name = str(j.get("name") or j.get("title") or j.get("id") or "unnamed")
        agent = str(j.get("agentId") or j.get("agent_id") or "")
        st = j.get("state") or {}
        last_status = st.get("lastStatus")
        if str(last_status).lower() == "failed":
            failed_enabled.append({"name": name, "agent": agent, "last_status": last_status})
        if any(k in name for k in critical_keywords):
            critical_watch.append({
                "name": name,
                "agent": agent,
                "last_status": last_status,
                "last_run_ms": st.get("lastRunAtMs"),
            })

    prompt_drifts: list[dict[str, Any]] = []
    for j in enabled_jobs:
        name = str(j.get("name") or j.get("title") or "")
        if "协助单超时巡检" in name:
            msg = str((j.get("payload") or {}).get("message") or "")
            issues = []
            if "OWNER_PENDING" not in msg:
                issues.append("missing OWNER_PENDING coverage")
            if "18768/api/human-cockpit/inbox" in msg:
                issues.append("stale cockpit port 18768 (should be 18765)")
            if issues:
                prompt_drifts.append({"name": name, "issues": issues})

    sched_status = "OK"
    if prompt_drifts:
        sched_status = "WARN_CRON_PROMPT_DRIFT"
    elif failed_enabled:
        sched_status = "WARN_FAILED_JOBS"

    return {
        "present": True,
        "total_jobs": len(jobs),
        "enabled_jobs": len(enabled_jobs),
        "failed_enabled_count": len(failed_enabled),
        "failed_enabled": failed_enabled[:15],
        "prompt_drift_count": len(prompt_drifts),
        "prompt_drifts": prompt_drifts,
        "critical_jobs": critical_watch,
        "status": sched_status,
    }


def audit_cli_parity(
    cron_bin: Path = DEFAULT_CRON_BIN,
    release_link: Path = DEFAULT_RELEASE_LINK,
) -> dict[str, Any]:
    cron_resolved = str(cron_bin.resolve()) if cron_bin.exists() else None
    rel_resolved = str(release_link.resolve()) if release_link.exists() else None
    drifted = False
    if cron_resolved and rel_resolved:
        drifted = rel_resolved not in cron_resolved
    return {
        "cron_bin": str(cron_bin),
        "cron_resolved": cron_resolved,
        "release_link": str(release_link),
        "release_resolved": rel_resolved,
        "drifted": drifted,
        "status": "WARN_CLI_DRIFT" if drifted else "OK",
    }


def run_platform_audit(
    agent_core_dir: Path = DEFAULT_AGENT_CORE_DIR,
    cron_bin: Path = DEFAULT_CRON_BIN,
    release_link: Path = DEFAULT_RELEASE_LINK,
) -> dict[str, Any]:
    t0 = time.monotonic()
    fences = audit_turn_fences(agent_core_dir / "control" / "turn-recovery-v3.json")
    attempts = audit_workflow_attempts(agent_core_dir / "workflow-execution" / "attempts.jsonl")
    scheduler = audit_scheduler_jobs(agent_core_dir / "scheduler" / "jobs.json")
    parity = audit_cli_parity(cron_bin=cron_bin, release_link=release_link)

    statuses = [fences["status"], attempts["status"], scheduler["status"], parity["status"]]
    if any(s.startswith("ALERT") for s in statuses):
        overall = "ALERT"
    elif any(s.startswith("WARN") for s in statuses):
        overall = "WARN"
    else:
        overall = "HEALTHY"

    return {
        "overall": overall,
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
        "turn_fences": fences,
        "workflow_attempts": attempts,
        "scheduler": scheduler,
        "cli_parity": parity,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only 3-second platform health audit CLI")
    parser.add_argument(
        "--agent-core-dir",
        default=os.environ.get("AGENT_CORE_STATE_DIR", str(DEFAULT_AGENT_CORE_DIR)),
        help="Path to agent-core state directory",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    args = parser.parse_args(argv)

    report = run_platform_audit(agent_core_dir=Path(args.agent_core_dir))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Platform Health Audit: {report['overall']} ({report['elapsed_ms']} ms)")
        print(f"  - Turn Fences:       {report['turn_fences']['status']} (active={report['turn_fences'].get('active_fence_count', 0)})")
        print(f"  - Workflow Attempts: {report['workflow_attempts']['status']} (orphans={report['workflow_attempts'].get('orphan_candidate_count', 0)}, needs_review={report['workflow_attempts'].get('needs_review_count', 0)})")
        print(f"  - Scheduler Jobs:    {report['scheduler']['status']} (enabled={report['scheduler'].get('enabled_jobs', 0)}, failed={report['scheduler'].get('failed_enabled_count', 0)})")
        print(f"  - CLI/Runtime Parity:{report['cli_parity']['status']} (drifted={report['cli_parity']['drifted']})")
    return 0 if report["overall"] != "ALERT" else 2


if __name__ == "__main__":
    sys.exit(main())
