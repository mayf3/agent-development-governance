#!/usr/bin/env python3
"""Offline governance gate for Module 21: Token Budget & Session Context Bound.

Audits local agent-core session logs and scheduler/jobs.json against:
  - MAX_SESSION_CTX_TOKENS (default 60,000): flags bloated main/long sessions needing rotation
  - MAX_AGENT_DAILY_TOKENS (default 20,000,000 for core/HR/CTO, 5,000,000 for standard agents)
  - MAX_GLOBAL_DAILY_TOKENS (default 80,000,000)
  - MAX_CRON_JOBS_PER_AGENT (default 5)
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any

TZ = timezone(timedelta(hours=8))

DEFAULT_POLICY = {
    "max_session_ctx_tokens": 60_000,
    "max_run_tokens": 2_000_000,
    "max_run_steps": 20,
    "max_agent_daily_tokens_core": 20_000_000,
    "max_agent_daily_tokens_default": 5_000_000,
    "core_agents": ["agt_hr-agent", "agt_cto-agent", "agt_ceo-agent"],
    "max_global_daily_tokens": 80_000_000,
    "core_reserve_daily_tokens": 30_000_000,
    "cron_cap_daily_tokens": 50_000_000,
    "max_enabled_cron_per_agent": 5,
}


def evaluate_policy_invariants(policy: dict[str, Any]) -> list[str]:
    """Check static Module 21 arithmetic invariants on a budget policy dict."""
    errors: list[str] = []
    if policy["core_reserve_daily_tokens"] + policy["cron_cap_daily_tokens"] > policy["max_global_daily_tokens"]:
        errors.append("priority_reserve_violation: core_reserve + cron_cap > max_global_daily_tokens")
    if policy["max_session_ctx_tokens"] <= 0 or policy["max_session_ctx_tokens"] > 100_000:
        errors.append("session_ctx_ceiling_out_of_range: must be in (0, 100000]")
    if policy["max_run_steps"] <= 0 or policy["max_run_steps"] > 50:
        errors.append("max_run_steps_out_of_range: must be in (0, 50]")
    if policy["max_run_tokens"] > policy["max_agent_daily_tokens_default"]:
        errors.append("run_cap_exceeds_agent_day_cap")
    return errors


def check_admission(
    policy: dict[str, Any],
    *,
    run_tokens: int,
    agent_day_tokens: int,
    global_day_tokens: int,
    cron_day_tokens: int,
    est_tokens: int,
    agent_id: str,
    is_cron: bool,
) -> tuple[bool, str]:
    """Runtime three-tier + priority-reserve admission reference implementation."""
    agent_cap = (
        policy["max_agent_daily_tokens_core"]
        if agent_id in policy.get("core_agents", [])
        else policy["max_agent_daily_tokens_default"]
    )
    if run_tokens + est_tokens > policy["max_run_tokens"]:
        return False, "run_budget_exceeded"
    if agent_day_tokens + est_tokens > agent_cap:
        return False, "agent_daily_budget_exceeded"
    if global_day_tokens + est_tokens > policy["max_global_daily_tokens"]:
        return False, "global_daily_budget_exceeded"
    if is_cron and (cron_day_tokens + est_tokens > policy["cron_cap_daily_tokens"]):
        return False, "cron_quota_exceeded_preserving_core_reserve"
    return True, "ok"


def audit_agent_core(agent_core_dir: Path, policy: dict[str, Any] = DEFAULT_POLICY) -> dict[str, Any]:
    """Read-only audit of jobs.json enabled counts and recent 24h session context peaks."""
    violations: list[str] = []
    jobs_path = agent_core_dir / "scheduler" / "jobs.json"
    enabled_by_agent: dict[str, int] = defaultdict(int)
    if jobs_path.is_file():
        data = json.loads(jobs_path.read_text(encoding="utf-8"))
        jlist = data.get("jobs", data) if isinstance(data, dict) else data
        if isinstance(jlist, dict):
            jlist = list(jlist.values())
        for j in jlist:
            if isinstance(j, dict) and j.get("enabled", True) and not j.get("disabled"):
                ag = j.get("agentId") or (j.get("target") or {}).get("agentId") or "unknown"
                enabled_by_agent[ag] += 1
        for ag, cnt in sorted(enabled_by_agent.items()):
            if cnt > policy["max_enabled_cron_per_agent"]:
                violations.append(
                    f"cron_fanout:{ag} has {cnt} enabled jobs (max {policy['max_enabled_cron_per_agent']})"
                )

    cutoff_ts = (datetime.now(TZ) - timedelta(hours=24)).timestamp()
    homes = agent_core_dir / "homes"
    bloated_sessions: list[dict[str, Any]] = []
    if homes.is_dir():
        for root, subdirs, files in os.walk(homes):
            if "archive" in root or "backup" in root:
                subdirs[:] = []
                continue
            for fn in files:
                if fn != "session.jsonl":
                    continue
                p = Path(root) / fn
                try:
                    st = p.stat()
                    if st.st_mtime < cutoff_ts or st.st_size < 100_000:
                        continue
                except OSError:
                    continue
                # Inspect tail 64KB for max context seen
                max_ctx = 0
                try:
                    with p.open("rb") as f:
                        f.seek(max(0, st.st_size - 65536))
                        tail = f.read().decode("utf-8", errors="ignore").splitlines()
                    for line in tail:
                        if '"assistant/message"' not in line or '"usage"' not in line:
                            continue
                        obj = json.loads(line)
                        if obj.get("type") != "assistant/message":
                            continue
                        u = (obj.get("data") or {}).get("usage") or {}
                        ctx = int(u.get("inputTokens") or 0) + int(u.get("cacheReadTokens") or 0)
                        if ctx > max_ctx:
                            max_ctx = ctx
                except Exception:
                    continue
                if max_ctx > policy["max_session_ctx_tokens"]:
                    rel = str(p.relative_to(homes))
                    bloated_sessions.append({"session": rel, "max_ctx": max_ctx, "size_mb": round(st.st_size / 1e6, 2)})

    bloated_sessions.sort(key=lambda x: -x["max_ctx"])
    return {
        "policy_errors": evaluate_policy_invariants(policy),
        "cron_violations": violations,
        "enabled_cron_total": sum(enabled_by_agent.values()),
        "bloated_sessions_24h": bloated_sessions[:15],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Module 21 token budget & session context invariants.")
    parser.add_argument("--agent-core", type=Path, default=Path("/Users/yanfenma/.local/services/agent-core"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = audit_agent_core(args.agent_core)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"policy_errors={len(report['policy_errors'])} cron_violations={len(report['cron_violations'])} enabled_cron={report['enabled_cron_total']} bloated_sessions_24h={len(report['bloated_sessions_24h'])}")
        for v in report["cron_violations"]:
            print("  CRON:", v)
        for s in report["bloated_sessions_24h"][:5]:
            print(f"  BLOATED: ctx={s['max_ctx']:,} ({s['size_mb']} MB) {s['session']}")
    return 1 if (report["policy_errors"] or report["cron_violations"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
