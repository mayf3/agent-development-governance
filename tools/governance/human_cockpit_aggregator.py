#!/usr/bin/env python3
"""L3 Unified Human Escape-Hatch Inbox Aggregator (Formal Spec: Theorem 4 & Cockpit Conservation).

Read-only aggregator that converges all human-actionable items across:
  1. publish (18770) unapproved/packaged releases & BLOCKED_AUTH tasks
  2. workbench-bridge SQLite WAL outboxes (DEAD_LETTER entries)
  3. L2 circuit breaker state (CIRCUIT_OPEN)
  4. Optional workflow HUMAN_REQUIRED cases
Guarantees conservation: total_items == sum(counts_by_source.values()).
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any


def _scan_publish_db(publish_db: Path) -> list[dict[str, Any]]:
    if not publish_db.is_file():
        return []
    items: list[dict[str, Any]] = []
    conn = sqlite3.connect(str(publish_db))
    conn.row_factory = sqlite3.Row
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "releases" in tables:
            approved_rids: set[str] = set()
            if "approvals" in tables:
                cols = {r[1] for r in conn.execute("PRAGMA table_info(approvals)").fetchall()}
                if "revoked_at" in cols:
                    rows = conn.execute("SELECT DISTINCT release_id FROM approvals WHERE revoked_at IS NULL OR revoked_at = ''").fetchall()
                else:
                    rows = conn.execute("SELECT DISTINCT release_id FROM approvals").fetchall()
                approved_rids = {str(r["release_id"]) for r in rows}
            for r in conn.execute("SELECT release_id, title, created_at FROM releases ORDER BY created_at DESC LIMIT 50").fetchall():
                rid = str(r["release_id"])
                if rid not in approved_rids:
                    items.append({
                        "source": "publish_approval",
                        "reason": "approvalRequired409",
                        "severity": "action_required",
                        "title": f"待审批发布包：{r['title'] or rid}",
                        "item_key": rid,
                        "workbench_url": f"http://127.0.0.1:18770/?release={rid}",
                        "created_at": r["created_at"],
                    })
        if "tasks" in tables:
            for t in conn.execute(
                "SELECT task_id, release_id, platform, status, updated_at FROM tasks WHERE status = 'BLOCKED_AUTH' ORDER BY updated_at DESC LIMIT 50"
            ).fetchall():
                items.append({
                    "source": "publish_auth",
                    "reason": "authBlocked",
                    "severity": "high",
                    "title": f"发布通道鉴权受阻：{t['platform']} ({t['release_id']})",
                    "item_key": str(t["task_id"]),
                    "workbench_url": f"http://127.0.0.1:18770/?release={t['release_id']}",
                    "created_at": t["updated_at"],
                })
    finally:
        conn.close()
    return items


def _scan_outbox_dead_letters(outbox_sources: list[tuple[str, Path, str]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for wb_name, db_path, base_url in outbox_sources:
        if not db_path.is_file():
            continue
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                "SELECT idempotency_key, target, attempts, last_error, created_at FROM outbox_entries WHERE status = 'DEAD_LETTER' ORDER BY id DESC LIMIT 50"
            ).fetchall()
            for r in rows:
                items.append({
                    "source": "outbox_dead_letter",
                    "reason": "deadLetter",
                    "severity": "high",
                    "title": f"{wb_name} 投递死信（已重试 {r['attempts']} 次）",
                    "item_key": str(r["idempotency_key"]),
                    "detail": str(r["last_error"] or "")[:200],
                    "workbench_url": base_url,
                    "created_at": r["created_at"],
                })
        finally:
            conn.close()
    return items


def _scan_circuit_breaker(breaker_file: Path | None) -> list[dict[str, Any]]:
    if not breaker_file or not breaker_file.is_file():
        return []
    try:
        data = json.loads(breaker_file.read_text(encoding="utf-8"))
    except Exception:
        return []
    if data.get("state") == "CIRCUIT_OPEN":
        return [{
            "source": "l2_circuit_breaker",
            "reason": "circuitBreakerTripped",
            "severity": "critical",
            "title": "L2 独立熔断器已触发（中继已自动切回 shadow_mode）",
            "item_key": "l2-circuit-breaker",
            "detail": "; ".join(data.get("reasons") or []),
            "workbench_url": "http://127.0.0.1:8795/",
            "created_at": data.get("evaluated_at"),
        }]
    return []


def collect_human_cockpit_inbox(
    *,
    publish_db: Path | None = None,
    outbox_sources: list[tuple[str, Path, str]] | None = None,
    breaker_file: Path | None = None,
    workflow_human_cases: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    pub_items = _scan_publish_db(publish_db) if publish_db else []
    dlq_items = _scan_outbox_dead_letters(outbox_sources or [])
    brk_items = _scan_circuit_breaker(breaker_file)
    wf_items = list(workflow_human_cases or [])

    all_items = brk_items + dlq_items + pub_items + wf_items
    counts_by_source = {
        "l2_circuit_breaker": len(brk_items),
        "outbox_dead_letter": len(dlq_items),
        "publish_pending_or_auth": len(pub_items),
        "workflow_human_required": len(wf_items),
    }
    return {
        "schema_version": "l3-human-cockpit-inbox.v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "total_items": len(all_items),
        "counts_by_source": counts_by_source,
        "conservation_holds": len(all_items) == sum(counts_by_source.values()),
        "items": all_items,
    }
