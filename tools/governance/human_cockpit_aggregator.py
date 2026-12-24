#!/usr/bin/env python3
"""L3 Unified Human Escape-Hatch Inbox Aggregator.

Formal Spec Anchors:
  - WorkflowSupervision.lean: Theorem 4 & Cockpit Conservation
    (`total_items == sum(counts_by_source.values())`)
  - UnifiedWorkflowChainModel.lean (Part F — System C):
    * `shared_fault_cockpit_cards_le_one`: <= 1 cockpit card per FaultDomain
    * `resolve_shared_fault_resets_cleanly`: resolving clears a domain cleanly
    * `cross_domain_fault_isolation`: reporting/resolving one domain never mutates another

Read-only aggregator that converges all human-actionable items across:
  1. publish (18770) unapproved/packaged releases & BLOCKED_AUTH tasks
  2. workbench-bridge SQLite WAL outboxes (DEAD_LETTER entries)
  3. L2 circuit breaker state (CIRCUIT_OPEN)
  4. Optional workflow HUMAN_REQUIRED cases
  5. Domain-indexed shared-fault incident folding (`FaultDomain`)
Guarantees conservation: total_items == sum(counts_by_source.values()).
"""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

FAULT_DOMAINS: tuple[str, ...] = (
    "authsvcPrivilege",
    "llmUpstream",
    "dbConnectionPool",
    "feishuGateway",
)

_FAULT_DOMAIN_SIGNATURES: dict[str, tuple[str, ...]] = {
    "authsvcPrivilege": (
        "authsvc",
        "auth_provision",
        "direct_agent_token",
        "jwks_unavailable",
        "token_mint_failed",
    ),
    "llmUpstream": (
        "llm_upstream",
        "model_quota_exceeded",
        "upstream_rate_limit",
        "llm_503",
        "llm_429",
    ),
    "dbConnectionPool": (
        "db_connection_pool",
        "connection_pool_exhausted",
        "too_many_connections",
        "pg_pool_timeout",
    ),
    "feishuGateway": (
        "feishu_gateway",
        "feishu_webhook_down",
        "lark_gateway_timeout",
    ),
}

_FAULT_DOMAIN_TITLES: dict[str, str] = {
    "authsvcPrivilege": "共享底层故障：authsvc 鉴权/特权通道异常",
    "llmUpstream": "共享底层故障：LLM 上游服务限流或不可用",
    "dbConnectionPool": "共享底层故障：数据库连接池耗尽或不可用",
    "feishuGateway": "共享底层故障：飞书网关投递通道异常",
}


@dataclass
class FaultBucket:
    """Domain-indexed fault aggregation bucket (mirrors Lean `FaultBucket`)."""

    domain: str
    affected_count: int = 0
    cockpit_card_active: bool = False
    circuit_tripped: bool = False
    affected_item_keys: list[str] = field(default_factory=list)
    sample_detail: str = ""
    workbench_url: str = ""
    first_seen_at: Any = None
    last_seen_at: Any = None

    def to_summary(self) -> dict[str, Any]:
        return {
            "domain": self.domain,
            "affected_count": self.affected_count,
            "cockpit_card_active": self.cockpit_card_active,
            "circuit_tripped": self.circuit_tripped,
            "affected_item_keys": list(self.affected_item_keys),
            "sample_detail": self.sample_detail,
        }


class CockpitRegistry:
    """Domain-indexed shared-fault cockpit registry (mirrors Lean `CockpitRegistry`)."""

    def __init__(self, trip_threshold: int = 3) -> None:
        if trip_threshold < 1:
            raise ValueError("trip_threshold must be >= 1")
        self.trip_threshold = trip_threshold
        self._buckets: dict[str, FaultBucket] = {
            domain: FaultBucket(domain=domain) for domain in FAULT_DOMAINS
        }

    def bucket(self, domain: str) -> FaultBucket:
        if domain not in self._buckets:
            raise ValueError(f"Unknown FaultDomain: {domain!r}")
        return self._buckets[domain]

    def report_shared_fault(
        self,
        domain: str,
        *,
        item_key: str,
        detail: str = "",
        workbench_url: str = "",
        created_at: Any = None,
    ) -> FaultBucket:
        b = self.bucket(domain)
        b.affected_count += 1
        b.cockpit_card_active = True
        if b.affected_count >= self.trip_threshold:
            b.circuit_tripped = True
        if item_key and item_key not in b.affected_item_keys:
            b.affected_item_keys.append(item_key)
        if detail and not b.sample_detail:
            b.sample_detail = detail[:200]
        if workbench_url:
            b.workbench_url = workbench_url
        if created_at is not None:
            if b.first_seen_at is None:
                b.first_seen_at = created_at
            b.last_seen_at = created_at
        return b

    def resolve_shared_fault(self, domain: str) -> FaultBucket:
        if domain not in self._buckets:
            raise ValueError(f"Unknown FaultDomain: {domain!r}")
        self._buckets[domain] = FaultBucket(domain=domain)
        return self._buckets[domain]

    def active_cards(self) -> list[dict[str, Any]]:
        cards: list[dict[str, Any]] = []
        for domain in FAULT_DOMAINS:
            b = self._buckets[domain]
            if not b.cockpit_card_active:
                continue
            base_title = _FAULT_DOMAIN_TITLES.get(domain, f"共享底层故障：{domain}")
            trip_suffix = " [已触发背压熔断]" if b.circuit_tripped else ""
            cards.append({
                "source": "shared_fault_incident",
                "fault_domain": domain,
                "reason": f"sharedFault:{domain}",
                "severity": "critical" if b.circuit_tripped else "high",
                "title": f"{base_title}（聚合 {b.affected_count} 条受影响单）{trip_suffix}",
                "item_key": f"shared-fault:{domain}",
                "affected_count": b.affected_count,
                "affected_item_keys": list(b.affected_item_keys),
                "circuit_tripped": b.circuit_tripped,
                "detail": b.sample_detail,
                "workbench_url": b.workbench_url,
                "created_at": b.first_seen_at,
                "last_seen_at": b.last_seen_at,
            })
        return cards

    def buckets_summary(self) -> dict[str, dict[str, Any]]:
        return {domain: self._buckets[domain].to_summary() for domain in FAULT_DOMAINS}


def classify_fault_domain(item: dict[str, Any]) -> str | None:
    explicit = item.get("fault_domain")
    if isinstance(explicit, str) and explicit in FAULT_DOMAINS:
        return explicit
    haystack = " ".join(
        str(item.get(k) or "") for k in ("reason", "detail", "error_code", "title")
    ).lower()
    for domain, signatures in _FAULT_DOMAIN_SIGNATURES.items():
        if any(sig in haystack for sig in signatures):
            return domain
    return None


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
    collapse_shared_faults: bool = True,
    shared_fault_trip_threshold: int = 3,
    resolved_fault_domains: set[str] | None = None,
) -> dict[str, Any]:
    pub_items = _scan_publish_db(publish_db) if publish_db else []
    dlq_items = _scan_outbox_dead_letters(outbox_sources or [])
    brk_items = _scan_circuit_breaker(breaker_file)
    wf_items = list(workflow_human_cases or [])

    raw_item_count = len(brk_items) + len(dlq_items) + len(pub_items) + len(wf_items)
    registry = CockpitRegistry(trip_threshold=shared_fault_trip_threshold)
    resolved = set(resolved_fault_domains or ())

    def _partition(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not collapse_shared_faults:
            return items
        kept: list[dict[str, Any]] = []
        for item in items:
            domain = classify_fault_domain(item)
            if domain is None:
                kept.append(item)
                continue
            if domain in resolved:
                continue
            registry.report_shared_fault(
                domain,
                item_key=str(item.get("item_key") or item.get("title") or ""),
                detail=str(item.get("detail") or item.get("title") or ""),
                workbench_url=str(item.get("workbench_url") or ""),
                created_at=item.get("created_at"),
            )
        return kept

    brk_kept = _partition(brk_items)
    dlq_kept = _partition(dlq_items)
    pub_kept = _partition(pub_items)
    wf_kept = _partition(wf_items)
    shared_cards = registry.active_cards()

    all_items = shared_cards + brk_kept + dlq_kept + pub_kept + wf_kept
    counts_by_source = {
        "shared_fault_incident": len(shared_cards),
        "l2_circuit_breaker": len(brk_kept),
        "outbox_dead_letter": len(dlq_kept),
        "publish_pending_or_auth": len(pub_kept),
        "workflow_human_required": len(wf_kept),
    }
    return {
        "schema_version": "l3-human-cockpit-inbox.v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "total_items": len(all_items),
        "raw_item_count": raw_item_count,
        "counts_by_source": counts_by_source,
        "conservation_holds": len(all_items) == sum(counts_by_source.values()),
        "shared_fault_buckets": registry.buckets_summary(),
        "items": all_items,
    }
