#!/usr/bin/env python3
"""HR Governance & Workbench Factory Integration Helper.

Provides:
1. Strict validation of `agent-role-upgrade-v1` change request packets, including
   HR L4's AGENTS.md hygiene cap (<= 150 lines total, compact reference snippet).
2. Read-only HR L4 circuit-breaker inspection helper (against wf-observer).
3. Lean 4 proof gate verification across all 3 formal proof modules:
   - WorkflowSupervision.lean
   - WorkbenchFactoryAndLiveness.lean
   - GovernanceClosureAndSoD.lean
4. Runtime checkers aligned with GovernanceClosureAndSoD.lean:
   - Assistance-case SLA anti-starvation check
   - Separation of duties & bounded (<= 1 hop) delegation check
   - AGENTS.md compression semantic conservation check (<= 150 lines & 0 invariant loss)
5. Safe, zero-secret CLI to dry-run or submit an `agent-role-upgrade-v1` packet
   matching svc-workflow's frozen CreateWorkflowInstanceRequest contract.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ALLOWED_CHANGE_TYPES = frozenset({
    "role_expand",
    "role_narrow",
    "redefine",
    "rename",
    "capability_add",
    "capability_remove",
})

REQUIRED_INPUT_FIELDS = ("targetAgentId", "changeType", "changeSummary", "reason")
HR_L4_AGENTS_MD_MAX_LINES = 150
MAX_SNIPPET_LINES = 12
MAX_DELEGATION_HOPS = 1


def validate_role_upgrade_packet(
    packet: dict[str, Any],
    existing_agents_md_lines: int | None = None,
) -> list[str]:
    """Validate a change request packet against `agent-role-upgrade-v1` & HR L4 rules."""
    errors: list[str] = []

    if packet.get("workflow_definition_key") != "agent-role-upgrade-v1":
        errors.append("workflow_definition_key must be 'agent-role-upgrade-v1'")

    idem = packet.get("idempotency_key")
    if not isinstance(idem, str) or len(idem.strip()) < 8:
        errors.append("idempotency_key must be a non-empty string (>= 8 chars)")

    inp = packet.get("input")
    if not isinstance(inp, dict):
        return errors + ["input must be a JSON object"]

    for field in REQUIRED_INPUT_FIELDS:
        val = inp.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"input.{field} is required and must be a non-empty string")

    change_type = inp.get("changeType")
    if change_type not in ALLOWED_CHANGE_TYPES:
        errors.append(
            f"input.changeType '{change_type}' not in {sorted(ALLOWED_CHANGE_TYPES)}"
        )

    for min10 in ("changeSummary", "reason"):
        val = inp.get(min10, "")
        if isinstance(val, str) and len(val.strip()) < 10:
            errors.append(f"input.{min10} must be at least 10 characters")

    affected = inp.get("affectedFiles", [])
    if not isinstance(affected, list) or not all(isinstance(x, str) for x in affected):
        errors.append("input.affectedFiles must be a list of strings")

    details = inp.get("changeDetails", "")
    if "AGENTS.md" in affected:
        if not isinstance(details, str) or not details.strip():
            errors.append("input.changeDetails is required when AGENTS.md is affected")
        else:
            parts = details.split("\n\n", 1)
            snippet = parts[1] if len(parts) == 2 else details
            snippet_lines = [ln for ln in snippet.splitlines() if ln.strip()]
            if len(snippet_lines) > MAX_SNIPPET_LINES:
                errors.append(
                    f"AGENTS.md snippet has {len(snippet_lines)} non-empty lines "
                    f"(limit {MAX_SNIPPET_LINES} to protect HR L4 <= 150-line hygiene cap)"
                )
            if existing_agents_md_lines is not None:
                projected = existing_agents_md_lines + len(snippet.splitlines()) + 1
                if projected > HR_L4_AGENTS_MD_MAX_LINES:
                    errors.append(
                        f"Projected AGENTS.md line count ({projected}) exceeds "
                        f"HR L4 limit ({HR_L4_AGENTS_MD_MAX_LINES})"
                    )

    return errors


def evaluate_circuit_breaker_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Summarize a read-only `/api/circuit-breaker` payload for HR L4 reporting."""
    breakers = snapshot.get("breakers") or snapshot.get("items") or []
    tripped = [
        b for b in breakers
        if str(b.get("state", "")).upper() in ("OPEN", "TRIPPED", "ESCALATED")
    ]
    stale_running = int(snapshot.get("stale_running_count", 0) or 0)
    healthy = (len(tripped) == 0) and (stale_running == 0)
    return {
        "healthy": healthy,
        "total_monitored": len(breakers),
        "tripped_count": len(tripped),
        "stale_running_count": stale_running,
        "tripped_keys": [
            b.get("workflow_key") or b.get("key") or "unknown" for b in tripped
        ],
    }


WAITING_ASSISTANCE_STATUSES = frozenset({"OPEN", "OWNER_PENDING"})


def check_assistance_sla(
    elapsed_hours: float,
    sla_hours: float = 4.0,
    status: str = "OPEN",
) -> dict[str, Any]:
    """Runtime check matching GovernanceClosureAndSoD & ExecutionLivenessAndProgress."""
    st = status.upper()
    if sla_hours <= 0:
        raise ValueError("sla_hours must be > 0")
    if st not in WAITING_ASSISTANCE_STATUSES:
        return {"status": st, "must_escalate_to_human": False, "remaining_hours": 0.0}
    remaining = max(0.0, round(sla_hours - elapsed_hours, 2))
    must_escalate = elapsed_hours >= sla_hours
    return {
        "status": "ESCALATED_TO_HUMAN" if must_escalate else st,
        "must_escalate_to_human": must_escalate,
        "remaining_hours": remaining,
    }


def evaluate_build_submission_gate(
    *,
    baseline_sha: str,
    submitted_sha: str,
    verified_obligations: int,
    total_obligations: int,
    tests_passed: bool,
    zero_progress_returns: int = 0,
    max_zero_progress_returns: int = 2,
) -> dict[str, Any]:
    """Runtime gate matching ExecutionLivenessAndProgress Theorems 2 & 3.

    Prevents zero-delta baseline reuse (game-workbench livelock) and partial stubs
    (wf-observer 20% commit) from passing verification or spinning indefinitely.
    """
    violations: list[str] = []
    has_new_commit = bool(submitted_sha.strip()) and (submitted_sha.strip() != baseline_sha.strip())
    if not has_new_commit:
        violations.append("zero-delta submission: submitted_sha must differ from baseline_sha")
    if total_obligations <= 0 or verified_obligations < total_obligations:
        violations.append(
            f"incomplete obligations: verified {verified_obligations}/{total_obligations}"
        )
    if not tests_passed:
        violations.append("automated tests did not pass")

    if not violations:
        return {"decision": "APPROVE_COMPLETED", "admitted": True, "violations": []}

    next_zero_returns = zero_progress_returns + (0 if has_new_commit else 1)
    if next_zero_returns >= max_zero_progress_returns:
        return {
            "decision": "CIRCUIT_BREAK_ESCALATE",
            "admitted": False,
            "zero_progress_returns": next_zero_returns,
            "violations": violations,
        }
    return {
        "decision": "RETURN_TO_BUILD",
        "admitted": False,
        "zero_progress_returns": next_zero_returns,
        "violations": violations,
    }


def evaluate_watchdog_coverage_and_auth(
    watched_statuses: list[str] | set[str],
    sink_auth_status_code: int,
) -> dict[str, Any]:
    """Runtime preflight matching ExecutionLivenessAndProgress Theorems 5 & 7."""
    watched = {str(s).upper() for s in watched_statuses}
    missing = sorted(WAITING_ASSISTANCE_STATUSES - watched)
    auth_ok = sink_auth_status_code == 200
    violations: list[str] = []
    if missing:
        violations.append(f"watchdog blind spot: missing waiting statuses {missing}")
    if not auth_ok:
        violations.append(
            f"sink preflight auth failed: HTTP {sink_auth_status_code} (expected 200)"
        )
    return {
        "ready": len(violations) == 0,
        "missing_statuses": missing,
        "sink_auth_ok": auth_ok,
        "violations": violations,
    }


def check_separation_of_duties(
    owner: str,
    effective_author: str,
    reviewer: str,
    ticket_scope: str,
    delegation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Runtime check matching GovernanceClosureAndSoD.no_self_approval & delegation bounds."""
    violations: list[str] = []
    if not effective_author or not reviewer:
        violations.append("effective_author and reviewer must both be disclosed")
    elif effective_author == reviewer:
        violations.append(f"self-approval forbidden: effective_author == reviewer ({effective_author})")

    if effective_author != owner:
        if not isinstance(delegation, dict):
            violations.append("non-owner edit requires an explicit delegation grant")
        else:
            if not delegation.get("active", False):
                violations.append("delegation grant is not active")
            if delegation.get("delegator") != owner:
                violations.append("delegation.delegator must match ticket owner")
            if delegation.get("delegatee") != effective_author:
                violations.append("delegation.delegatee must match effective_author")
            if delegation.get("scope") != ticket_scope:
                violations.append("delegation.scope does not match ticket_scope")
            if int(delegation.get("hop_depth", 99)) > MAX_DELEGATION_HOPS:
                violations.append(
                    f"delegation hop_depth exceeds max non-transitive bound ({MAX_DELEGATION_HOPS})"
                )

    return {"admitted": len(violations) == 0, "violations": violations}


def check_config_compression_conservation(
    line_count: int,
    local_rules: list[str],
    shared_rules: list[str],
    required_rules: list[str],
    max_lines: int = HR_L4_AGENTS_MD_MAX_LINES,
) -> dict[str, Any]:
    """Runtime check matching GovernanceClosureAndSoD.compression_preserves_hygiene_and_invariants."""
    effective = set(local_rules) | set(shared_rules)
    missing = [r for r in required_rules if r not in effective]
    within_lines = line_count <= max_lines
    return {
        "admitted": within_lines and len(missing) == 0,
        "within_line_limit": within_lines,
        "line_count": line_count,
        "max_lines": max_lines,
        "missing_required_rules": missing,
    }


CONTROL_TIER_RANK: dict[str, int] = {
    "business": 0,
    "patrol": 1,
    "admin": 2,
}


def evaluate_control_plane_stratification(
    *, target_tier: str, executor_tier: str, executor_fenced: bool
) -> dict[str, Any]:
    """Axiom 1 (ControlPlaneRecoveryAndOrphanClosure): strictly acyclic recovery tiering."""
    t_key = target_tier.strip().lower()
    e_key = executor_tier.strip().lower()
    violations: list[str] = []
    if t_key not in CONTROL_TIER_RANK:
        violations.append(f"unknown target_tier '{target_tier}'")
    if e_key not in CONTROL_TIER_RANK:
        violations.append(f"unknown executor_tier '{executor_tier}'")
    if not violations and CONTROL_TIER_RANK[e_key] <= CONTROL_TIER_RANK[t_key]:
        violations.append(
            f"self-referential or non-strict recovery tier forbidden: executor({e_key}) <= target({t_key})"
        )
    if executor_fenced:
        violations.append("recovery executor is itself fenced")
    return {"admitted": len(violations) == 0, "violations": violations}


def evaluate_post_unfence_orphan_sweep(
    *, pending_visit_ids: list[str], delivery_failed_not_executed_visit_ids: list[str]
) -> dict[str, Any]:
    """Axiom 2 (ControlPlaneRecoveryAndOrphanClosure): detect & sweep split-brain orphans after D6 unfence."""
    pending = set(pending_visit_ids)
    failed_not_exec = set(delivery_failed_not_executed_visit_ids)
    orphans = sorted(pending & failed_not_exec)
    return {
        "clean": len(orphans) == 0,
        "orphan_visit_ids": orphans,
        "required_action": "CANCEL_AND_REDISPATCH_OR_REENTER" if orphans else "NONE",
    }


def evaluate_atomic_contract_parity(contracts: list[dict[str, Any]]) -> dict[str, Any]:
    """Axiom 3 (ControlPlaneRecoveryAndOrphanClosure): consumerVersion >= producerVersion across runtime/CLI/DB."""
    drifted: list[dict[str, Any]] = []
    for item in contracts:
        name = str(item.get("name", "unknown"))
        prod_v = int(item.get("producer_version", 0))
        cons_v = int(item.get("consumer_version", 0))
        if cons_v < prod_v:
            drifted.append({"name": name, "producer_version": prod_v, "consumer_version": cons_v})
    return {"compatible": len(drifted) == 0, "drifted": drifted}


def evaluate_drain_before_restart(*, active_turns: int, new_dispatch_paused: bool) -> dict[str, Any]:
    """Axiom 4: maintenance-window restart requires paused ingress and zero in-flight turns."""
    violations: list[str] = []
    if not new_dispatch_paused:
        violations.append("new dispatch ingress must be paused before maintenance restart")
    if active_turns > 0:
        violations.append(f"cannot restart with {active_turns} in-flight turn(s); drain first")
    return {"safe_to_restart": len(violations) == 0, "violations": violations}


def evaluate_reviewer_queue_fairness(
    *,
    cron_arrivals: int,
    service_rate: int,
    reserved_review_slots: int,
    reviewer_pool_size: int,
    wait_minutes: int,
    sla_minutes: int = 60,
    fallback_reviewer_available: bool = True,
) -> dict[str, Any]:
    """Module 7 gate: prevents single-point HR verify starvation via reserved slots, sharding, and SLA reassignment."""
    violations: list[str] = []
    if reviewer_pool_size < 1:
        violations.append("reviewer_pool_size must be >= 1")
    if reserved_review_slots < 1:
        violations.append("reserved_review_slots must be >= 1 to prevent cron starvation")
    if reserved_review_slots > service_rate:
        violations.append("reserved_review_slots cannot exceed service_rate")
    effective_per_reviewer = min(reserved_review_slots, max(0, service_rate))
    sharded_throughput = max(0, reviewer_pool_size) * effective_per_reviewer
    must_reassign = (sla_minutes > 0) and (wait_minutes >= sla_minutes) and fallback_reviewer_available
    if (sla_minutes > 0) and (wait_minutes >= sla_minutes) and not fallback_reviewer_available:
        violations.append("verify SLA breached with no fallback reviewer available")
    return {
        "fair": len(violations) == 0,
        "sharded_review_throughput": sharded_throughput,
        "must_reassign": must_reassign,
        "cron_saturated_without_reservation": service_rate <= cron_arrivals,
        "violations": violations,
    }


def evaluate_schema_evolution_guard(
    *,
    removed_fields: int,
    renamed_fields: int,
    shadow_verified: bool,
    backup_present: bool,
    rollback_tested: bool,
    atomic_cutover: bool,
) -> dict[str, Any]:
    """Module 8 gate: Expand-Contract additive-only evolution + verified backup/rollback for shared contracts."""
    violations: list[str] = []
    if removed_fields > 0 or renamed_fields > 0:
        violations.append(
            f"destructive schema drift forbidden (removed={removed_fields}, renamed={renamed_fields}); use Expand-Contract"
        )
    if not shadow_verified:
        violations.append("shadow verification required before cutover")
    if not (backup_present and rollback_tested):
        violations.append("online backup and tested rollback are required before cutover")
    if not atomic_cutover:
        violations.append("atomic cutover required to avoid split-brain consumers")
    return {"admitted": len(violations) == 0, "violations": violations}


def evaluate_knowledge_public_boundary(
    *,
    source_reviewed: bool,
    human_verified: bool,
    quality_score: int,
    min_quality_floor: int,
    duplicate_score: int,
    max_duplicate_threshold: int,
    target_visibility: str = "internalKB",
) -> dict[str, Any]:
    """Module 9 gate: enforces source review, quality/dedup floor, and non-forgeable human_verified for public publish."""
    violations: list[str] = []
    if not source_reviewed:
        violations.append("source_reviewed=True is required before canonical KB or public admission (forwarding != endorsement)")
    if quality_score < min_quality_floor:
        violations.append(f"quality_score ({quality_score}) below min_quality_floor ({min_quality_floor})")
    if duplicate_score > max_duplicate_threshold:
        violations.append(f"duplicate_score ({duplicate_score}) exceeds max_duplicate_threshold ({max_duplicate_threshold})")
    vis = target_visibility.strip().lower()
    if vis in ("public", "publicexternal", "public_external") and not human_verified:
        violations.append("18770 public boundary blocked: human_verified=True is mandatory (409 APPROVAL_REQUIRED)")
    return {"admitted": len(violations) == 0, "violations": violations}


def evaluate_platform_auth_and_publish_precondition(
    *,
    platform: str,
    session_valid: bool,
    human_inbox_ready: bool,
    exposes_raw_secret: bool,
    release_validated: bool,
    human_approval_granted: bool,
) -> dict[str, Any]:
    """Module 10 gate: expired platform login blocks publish and forces human re-auth notification; zero secret disclosure."""
    violations: list[str] = []
    if exposes_raw_secret:
        violations.append(f"{platform}: auth probe must scrub raw cookies/tokens (exposes_raw_secret=True)")
    if not session_valid:
        violations.append(f"{platform}: login session expired or unverified; publish blocked")
    if not release_validated:
        violations.append(f"{platform}: 18770 release is not PACKAGED/validated")
    if not human_approval_granted:
        violations.append(f"{platform}: 18770 human approval not granted (409 APPROVAL_REQUIRED)")
    must_notify_human = (not session_valid) and human_inbox_ready
    return {
        "platform": platform,
        "admitted": len(violations) == 0,
        "must_notify_human_reauth": must_notify_human,
        "violations": violations,
    }


V3_ENGINE_RETURN_FIELDS = frozenset({
    "rootCauseNodeVisitId",
    "reasonCode",
    "reason",
    "relatedSubmissionIds",
})


def audit_workflow_template_cross_layer_witnesses(template: dict[str, Any]) -> dict[str, Any]:
    """Module 11 gate: verifies every transition has a non-empty engine ∩ template witness and no stale cockpit port."""
    violations: list[str] = []
    raw_dump = json.dumps(template, ensure_ascii=False)
    if "18768/api/human-cockpit/inbox" in raw_dump:
        violations.append("stale cockpit endpoint 18768/api/human-cockpit/inbox (must be 18765)")

    for tr in template.get("transitions", []):
        tkey = str(tr.get("transition_key") or "unknown")
        eff = str(tr.get("transition_effect") or tr.get("transition_type") or "").upper()
        schema = tr.get("submission_schema")
        if not isinstance(schema, dict):
            continue
        props = schema.get("properties") or {}
        req = set(schema.get("required") or [])
        undeclared = sorted(req - set(props.keys()))
        if undeclared:
            violations.append(f"{tkey}: required fields {undeclared} missing from properties")
        if eff == "RETURN" and schema.get("additionalProperties") is False:
            missing_v3 = sorted(V3_ENGINE_RETURN_FIELDS - set(props.keys()))
            if missing_v3:
                violations.append(
                    f"{tkey}: unsatisfiable RETURN schema (additionalProperties=false omits engine v3 fields {missing_v3})"
                )

    return {
        "definition_key": template.get("definition_key", "unknown"),
        "passed": len(violations) == 0,
        "violations": violations,
    }


def evaluate_cross_layer_assistance_closure(
    *,
    covers_open: bool,
    covers_owner_pending: bool,
    covers_needs_review: bool,
    live_sink_port: int,
    canonical_sink_port: int = 18765,
    requester_id: str = "",
    responder_id: str = "",
    escalates_to_human_on_sla: bool = True,
    downstream_required_fields: int = 0,
    upstream_provided_fields: int = 0,
    external_refs_verified: bool = True,
) -> dict[str, Any]:
    """Module 11 gate: enforces spec-to-runtime projection parity, non-self assistance, and handoff preflight."""
    violations: list[str] = []
    if not (covers_open and covers_owner_pending and covers_needs_review):
        violations.append("live watchdog projection must cover OPEN, OWNER_PENDING, and NEEDS_REVIEW")
    if live_sink_port != canonical_sink_port:
        violations.append(f"live sink port drift: {live_sink_port} != canonical {canonical_sink_port}")
    if requester_id and requester_id == responder_id and not escalates_to_human_on_sla:
        violations.append(f"self-assistance deadlock: requester == responder ({requester_id}) without human SLA escalation")
    if upstream_provided_fields < downstream_required_fields:
        violations.append(
            f"handoff contract gap: upstream provides {upstream_provided_fields} < downstream requires {downstream_required_fields}"
        )
    if not external_refs_verified:
        violations.append("external definition/domain reference preflight not verified")
    return {"admitted": len(violations) == 0, "violations": violations}


def check_lean_proof_gate(repo_root: Path) -> dict[str, Any]:
    """Verify all 15 required Lean 4 formal proof files exist with zero sorry and zero custom axioms."""
    required_files = [
        repo_root / "formal" / "WorkflowSupervision.lean",
        repo_root / "formal" / "WorkbenchFactoryAndLiveness.lean",
        repo_root / "formal" / "GovernanceClosureAndSoD.lean",
        repo_root / "formal" / "TriggerAndEventLiveness.lean",
        repo_root / "formal" / "ExecutionLivenessAndProgress.lean",
        repo_root / "formal" / "ControlPlaneRecoveryAndOrphanClosure.lean",
        repo_root / "formal" / "QueueFairnessAndReviewerScaling.lean",
        repo_root / "formal" / "MultiWorkbenchContractAndRollback.lean",
        repo_root / "formal" / "KnowledgeQualityAndPublicBoundary.lean",
        repo_root / "formal" / "PlatformAuthAndPublishPrecondition.lean",
        repo_root / "formal" / "CrossLayerContractAndAssistanceClosure.lean",
        repo_root / "formal" / "OwnerPendingTerminationAndTTL.lean",
        repo_root / "formal" / "AutoPublishSafetyAndIdempotency.lean",
        repo_root / "formal" / "ActiveDispatchAndHumanRoutingLiveness.lean",
        repo_root / "formal" / "CrossLayerContractTotalityAndLedgerSafety.lean",
        repo_root / "formal" / "DeliveryAccountabilityAndHonestClosure.lean",
        repo_root / "formal" / "SystemResilienceAndBlastRadius.lean",
    ]
    findings: list[str] = []
    checked: list[str] = []

    sorry_re = re.compile(r"\bsorry\b")
    axiom_re = re.compile(r"^\s*axiom\b", re.MULTILINE)

    for fp in required_files:
        if not fp.is_file():
            findings.append(f"Missing required Lean 4 proof file: {fp.name}")
            continue
        text = fp.read_text(encoding="utf-8")
        no_comments = re.sub(r"/-.*?-/", "", text, flags=re.DOTALL)
        no_comments = re.sub(r"--.*", "", no_comments)
        if sorry_re.search(no_comments):
            findings.append(f"{fp.name} contains unfinished 'sorry'")
        if axiom_re.search(no_comments):
            findings.append(f"{fp.name} declares a custom 'axiom'")
        checked.append(fp.name)

    return {
        "passed": len(findings) == 0 and len(checked) == len(required_files),
        "checked_files": checked,
        "findings": findings,
    }


def submit_role_upgrade(packet: dict[str, Any], dry_run: bool = True) -> dict[str, Any]:
    """Submit or dry-run an `agent-role-upgrade-v1` packet via svc-workflow HTTP API."""
    errors = validate_role_upgrade_packet(packet)
    if errors:
        raise ValueError("Invalid role upgrade packet: " + "; ".join(errors))

    base_url = os.environ.get("SVC_WORKFLOW_BASE_URL", "").rstrip("/")
    if not base_url:
        host = os.environ.get("SVC_WORKFLOW_HOST", "127.0.0.1")
        port = os.environ.get("SVC_WORKFLOW_PORT", "8989")
        base_url = f"http://{host}:{port}"

    endpoint = f"{base_url}/internal/v1/workflow-instances"
    domain_id = str(packet.get("domainId") or os.environ.get("SVC_WORKFLOW_DOMAIN_ID", "")).strip()
    version_id = str(
        packet.get("definitionVersionId") or os.environ.get("SVC_WORKFLOW_DEFINITION_VERSION_ID", "")
    ).strip()
    if not domain_id or not version_id:
        raise RuntimeError(
            "packet must carry domainId and definitionVersionId (the frozen "
            "create-instance contract does not resolve definitionKey server-side)"
        )
    context_payload = dict(packet["input"])
    context_payload.setdefault("targetPrincipalId", "")
    body = {
        "domainId": domain_id,
        "definitionVersionId": version_id,
        "externalReference": packet["idempotency_key"],
        "metadata": {
            "source": "hr_governance_integration",
            "workflowDefinitionKey": packet["workflow_definition_key"],
        },
        "contextPayload": context_payload,
    }

    if dry_run:
        return {
            "mode": "dry_run",
            "endpoint": endpoint,
            "idempotency_key": packet["idempotency_key"],
            "payload": body,
        }

    token = os.environ.get("SVC_WORKFLOW_ACCESS_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "SVC_WORKFLOW_ACCESS_TOKEN environment variable is required for live submission"
        )

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": packet["idempotency_key"],
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return {"mode": "live", "status": resp.status, "response": json.loads(raw)}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"svc-workflow returned HTTP {exc.code}: {err_body[:400]}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="HR Governance & Workbench Factory Helper")
    parser.add_argument(
        "--packet",
        default=str(
            Path(__file__).resolve().parent
            / "hr-change-requests"
            / "cto-workbench-factory-role-upgrade.json"
        ),
        help="Path to agent-role-upgrade-v1 JSON packet",
    )
    parser.add_argument("--check-proofs", action="store_true", help="Run Lean 4 proof gate check")
    parser.add_argument("--submit", action="store_true", help="Submit live to svc-workflow")
    args = parser.parse_args(argv)

    packet_path = Path(args.packet)
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    errors = validate_role_upgrade_packet(packet)
    if errors:
        print(json.dumps({"valid": False, "errors": errors}, ensure_ascii=False, indent=2))
        return 1

    result: dict[str, Any] = {"valid": True}
    if args.check_proofs:
        repo_root = Path(__file__).resolve().parents[2]
        result["proof_gate"] = check_lean_proof_gate(repo_root)

    if args.submit:
        result["submission"] = submit_role_upgrade(packet, dry_run=False)
    else:
        result["submission"] = submit_role_upgrade(packet, dry_run=True)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.check_proofs and not result["proof_gate"]["passed"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
