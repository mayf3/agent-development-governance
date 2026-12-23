#!/usr/bin/env python3
"""Role-Binding Drift Gate for workflow templates.

Detects when a workflow template assigns multiple distinct `metadata.preferred_agent`
roles to `assignee_ref_type == "DOMAIN_OWNER"` (with `fixed_principal_id == null`),
which causes svc-workflow to collapse all those nodes onto a single domain owner
(e.g. agt_hr-agent) and silently break multi-role routing & Separation of Duties (SoD).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_TEMPLATES_DIR = Path(__file__).resolve().parent / "workflow-templates"

# Known domain -> canonical owner agent id
DOMAIN_OWNER_MAP = {
    "hr-governance": "agt_hr-agent",
}


def audit_template(data: dict[str, Any], filename: str) -> list[dict[str, Any]]:
    violations: list[dict[str, Any]] = []
    domain = data.get("recommended_domain") or ""
    canonical_owner = DOMAIN_OWNER_MAP.get(domain)

    domain_owner_prefs: set[str] = set()
    domain_owner_nodes: list[tuple[str, str]] = []

    for node in data.get("nodes", []):
        if node.get("node_type") != "TASK":
            continue
        node_key = node.get("node_key", "<unknown>")
        art = node.get("assignee_ref_type")
        fpid = node.get("fixed_principal_id")
        pref = (node.get("metadata") or {}).get("preferred_agent")

        if art == "FIXED_PRINCIPAL" and not fpid:
            violations.append({
                "file": filename,
                "node": node_key,
                "code": "FIXED_PRINCIPAL_MISSING_ID",
                "detail": f"assignee_ref_type=FIXED_PRINCIPAL but fixed_principal_id is empty (preferred_agent={pref})",
            })

        if art == "DOMAIN_OWNER" and pref:
            domain_owner_prefs.add(pref)
            domain_owner_nodes.append((node_key, pref))
            if canonical_owner and pref != canonical_owner:
                violations.append({
                    "file": filename,
                    "node": node_key,
                    "code": "DOMAIN_OWNER_MISMATCH",
                    "detail": f"domain={domain} owner={canonical_owner} but preferred_agent={pref}; bind FIXED_PRINCIPAL instead",
                })

    if len(domain_owner_prefs) > 1:
        violations.append({
            "file": filename,
            "node": ",".join(k for k, _ in domain_owner_nodes),
            "code": "MULTI_ROLE_COLLAPSED_TO_DOMAIN_OWNER",
            "detail": f"multiple distinct preferred_agents {sorted(domain_owner_prefs)} all bound to DOMAIN_OWNER in domain={domain}",
        })

    return violations


def audit_directory(templates_dir: Path, only_files: list[str] | None = None) -> dict[str, Any]:
    files = sorted(templates_dir.glob("*.json"))
    if only_files:
        wanted = set(only_files)
        files = [f for f in files if f.name in wanted]
    all_violations: list[dict[str, Any]] = []
    for p in files:
        data = json.loads(p.read_text(encoding="utf-8"))
        all_violations.extend(audit_template(data, p.name))
    return {
        "checked_templates": len(files),
        "violation_count": len(all_violations),
        "violations": all_violations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit workflow templates for role-binding drift.")
    parser.add_argument("--templates-dir", type=Path, default=DEFAULT_TEMPLATES_DIR)
    parser.add_argument("--only", nargs="*", help="Optional list of template filenames to check")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    parser.add_argument("--warn-only", action="store_true", help="Exit 0 even when violations exist")
    args = parser.parse_args(argv)

    report = audit_directory(args.templates_dir, only_files=args.only)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"checked_templates={report['checked_templates']} "
            f"violation_count={report['violation_count']}"
        )
        for v in report["violations"]:
            print(f"  [{v['code']}] {v['file']}::{v['node']} — {v['detail']}")

    if report["violation_count"] > 0 and not args.warn_only:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
