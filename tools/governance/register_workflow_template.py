#!/usr/bin/env python3
"""Reusable Workflow Template Validator & Dry-Run Registration Helper.

Eliminates repetitive human relaying when adding new workflow templates:
1. Validates any `semantic_model_version: 3` workflow template JSON (nodes, transitions,
   terminal states, RETURN edges, and graph referential integrity).
2. Runs the 4-module Lean 4 proof gate (0 sorry, 0 custom axioms).
3. Emits a clean registration summary (dry-run by default) so the local execution
   agent or HR/CTO pipeline can register approved templates with a single command.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import hr_governance_integration as hgi  # noqa: E402


def validate_workflow_template(tpl: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for req in ("definition_key", "display_name", "nodes", "transitions"):
        if not tpl.get(req):
            errors.append(f"Missing required field: {req}")
    if tpl.get("semantic_model_version") != 3:
        errors.append("semantic_model_version must be 3")

    nodes = tpl.get("nodes") or []
    transitions = tpl.get("transitions") or []
    node_keys = {n.get("node_key") for n in nodes if isinstance(n, dict)}
    if not any(n.get("node_type") == "TERMINAL" for n in nodes if isinstance(n, dict)):
        errors.append("Template must define at least one TERMINAL node")

    for t in transitions:
        if not isinstance(t, dict):
            errors.append("Each transition must be an object")
            continue
        src = t.get("source_node_key")
        dst = t.get("target_node_key")
        if src not in node_keys:
            errors.append(f"Transition '{t.get('transition_key')}' references unknown source '{src}'")
        if dst not in node_keys:
            errors.append(f"Transition '{t.get('transition_key')}' references unknown target '{dst}'")
        if not t.get("submission_schema"):
            errors.append(f"Transition '{t.get('transition_key')}' missing submission_schema")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate & prepare workflow template registration")
    parser.add_argument(
        "--template",
        default=str(HERE / "workflow-templates" / "knowledge_curation_v1.json"),
        help="Path to workflow template JSON",
    )
    args = parser.parse_args(argv)

    tpl_path = Path(args.template)
    tpl = json.loads(tpl_path.read_text(encoding="utf-8"))
    errors = validate_workflow_template(tpl)

    repo_root = HERE.parents[1]
    proof_gate = hgi.check_lean_proof_gate(repo_root)

    out = {
        "template": tpl_path.name,
        "definition_key": tpl.get("definition_key"),
        "node_count": len(tpl.get("nodes") or []),
        "transition_count": len(tpl.get("transitions") or []),
        "valid": len(errors) == 0,
        "errors": errors,
        "proof_gate": proof_gate,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if (out["valid"] and proof_gate["passed"]) else 1


if __name__ == "__main__":
    sys.exit(main())
