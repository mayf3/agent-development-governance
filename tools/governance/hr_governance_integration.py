#!/usr/bin/env python3
"""HR Governance & Workbench Factory Integration Helper.

Provides:
1. Strict validation of `agent-role-upgrade-v1` change request packets, including
   HR L4's AGENTS.md hygiene cap (<= 150 lines total, compact reference snippet).
2. Read-only HR L4 circuit-breaker inspection helper (against wf-observer).
3. Lean 4 proof gate verification for `hr-workflow-definition-improvement-v2`.
4. Safe, zero-secret CLI to dry-run or submit an `agent-role-upgrade-v1` packet
   using environment-supplied SVC_WORKFLOW_BASE_URL and SVC_WORKFLOW_ACCESS_TOKEN.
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
            # Count lines of the snippet after the first blank line (or total lines)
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


def check_lean_proof_gate(repo_root: Path) -> dict[str, Any]:
    """Verify required Lean 4 formal proof files exist with zero sorry and zero custom axioms."""
    required_files = [
        repo_root / "formal" / "WorkflowSupervision.lean",
        repo_root / "formal" / "WorkbenchFactoryAndLiveness.lean",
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
        # Strip block comments (/- ... -/) and line comments (-- ...) before checking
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
    version_id = str(packet.get("definitionVersionId") or os.environ.get("SVC_WORKFLOW_DEFINITION_VERSION_ID", "")).strip()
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
        "metadata": {"source": "hr_governance_integration", "workflowDefinitionKey": packet["workflow_definition_key"]},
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
