#!/usr/bin/env python3
"""Reusable Workflow Template Validator & Dry-Run Registration Helper.

Eliminates repetitive human relaying when adding new workflow templates:
1. Validates any `semantic_model_version: 3` workflow template JSON against the
   frozen `svc-workflow` graph contract:
   - Referential integrity & submission_schema presence
   - Every TASK node has EXACTLY ONE `ADVANCE` outgoing transition matching
     `primary_advance_transition_key`
   - TERMINAL nodes have 0 outgoing transitions and `primary_advance_transition_key == None`
   - `TERMINATE` edges target TERMINAL nodes; `RETURN` edges point strictly backwards
2. Enforces Module 11 cross-layer witness satisfiability (zero 422 RETURN traps, zero stale 18768 port) and the 11-module Lean 4 proof gate.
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

VALID_TRANSITION_EFFECTS = {"ADVANCE", "RETURN", "TERMINATE"}


def validate_workflow_template(tpl: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for req in ("definition_key", "display_name", "nodes", "transitions"):
        if not tpl.get(req):
            errors.append(f"Missing required field: {req}")
    if tpl.get("semantic_model_version") != 3:
        errors.append("semantic_model_version must be 3")

    nodes = tpl.get("nodes") or []
    transitions = tpl.get("transitions") or []
    nodes_by_key: dict[str, dict[str, Any]] = {}
    for n in nodes:
        if not isinstance(n, dict) or not n.get("node_key"):
            errors.append("Each node must be an object with a non-empty node_key")
            continue
        k = n["node_key"]
        if k in nodes_by_key:
            errors.append(f"Duplicate node_key: '{k}'")
        nodes_by_key[k] = n

    if not any(n.get("node_type") == "TERMINAL" for n in nodes_by_key.values()):
        errors.append("Template must define at least one TERMINAL node")

    outgoing_by_node: dict[str, list[dict[str, Any]]] = {k: [] for k in nodes_by_key}
    for t in transitions:
        if not isinstance(t, dict):
            errors.append("Each transition must be an object")
            continue
        tkey = t.get("transition_key")
        src = t.get("source_node_key")
        dst = t.get("target_node_key")
        eff = t.get("transition_effect")
        if src not in nodes_by_key:
            errors.append(f"Transition '{tkey}' references unknown source '{src}'")
        else:
            outgoing_by_node[src].append(t)
        if dst not in nodes_by_key:
            errors.append(f"Transition '{tkey}' references unknown target '{dst}'")
        if eff not in VALID_TRANSITION_EFFECTS:
            errors.append(f"Transition '{tkey}' has invalid transition_effect '{eff}'")
        if not t.get("submission_schema"):
            errors.append(f"Transition '{tkey}' missing submission_schema")

        if src in nodes_by_key and dst in nodes_by_key:
            src_node = nodes_by_key[src]
            dst_node = nodes_by_key[dst]
            if eff == "TERMINATE" and dst_node.get("node_type") != "TERMINAL":
                errors.append(
                    f"TERMINATE transition '{tkey}' must target a TERMINAL node, got '{dst}' ({dst_node.get('node_type')})"
                )
            if eff == "RETURN":
                if dst_node.get("node_type") != "TASK":
                    errors.append(f"RETURN transition '{tkey}' must target a TASK node, got '{dst}'")
                elif (
                    isinstance(src_node.get("order_index"), int)
                    and isinstance(dst_node.get("order_index"), int)
                    and dst_node["order_index"] >= src_node["order_index"]
                ):
                    errors.append(
                        f"RETURN transition '{tkey}' must point strictly backwards ({src} -> {dst})"
                    )

    for k, node in nodes_by_key.items():
        ntype = node.get("node_type")
        outs = outgoing_by_node.get(k, [])
        advances = [t for t in outs if t.get("transition_effect") == "ADVANCE"]
        if ntype == "TASK":
            if len(advances) != 1:
                errors.append(
                    f"TASK node '{k}' must have exactly 1 ADVANCE outgoing transition, found {len(advances)}"
                )
            elif node.get("primary_advance_transition_key") != advances[0].get("transition_key"):
                errors.append(
                    f"TASK node '{k}' primary_advance_transition_key '{node.get('primary_advance_transition_key')}' "
                    f"does not match its ADVANCE transition '{advances[0].get('transition_key')}'"
                )
        elif ntype == "TERMINAL":
            if outs:
                errors.append(f"TERMINAL node '{k}' must not have outgoing transitions, found {len(outs)}")
            if node.get("primary_advance_transition_key") is not None:
                errors.append(f"TERMINAL node '{k}' must have primary_advance_transition_key=null")

    # Cross-layer witness satisfiability & stale cockpit port gate (Lean Module 11)
    witness_audit = hgi.audit_workflow_template_cross_layer_witnesses(tpl)
    if not witness_audit["passed"]:
        for v in witness_audit["violations"]:
            errors.append(f"Cross-layer contract violation: {v}")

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
