#!/usr/bin/env python3
"""Validate a workflow-conformance-m4/v1 declaration (M4 admission rules).

Encodes the three hard rules surfaced by incident d91c8692 plus the M4
evidence-chain binding requirements:

- EVIDENCE_EDGE_NULL_SCHEMA : an edge that produces business evidence must
  declare a non-null submission_schema (empty advance was admitted at 200).
- MISSING_RETURN_EDGE       : every review/acceptance node must declare an
  explicit RETURN edge back to its producer (stale work must be returnable).
- HINT_BIAS                 : executor hints on evidence-producing nodes must
  not inject "execute now, skip evidence" bias.
- Lean binding              : primitives main SHA (40-hex), non-empty theorem
  list, axiom audit without sorryAx, and an explicit honest-boundary clause
  (the Lean model validates the abstract state machine only; runtime code
  extraction is not proven).
- Stale binding (--expected-primitives-sha / --expected-implementation-sha):
  a declaration bound to an older revision auto-invalidates.

Pure standard library. Output: JSON {valid, verdict, errors, checked_rules};
exit 0 valid, 1 invalid, 2 unreadable input.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA_CONST = "workflow-conformance-m4/v1"
SHA256_RE = re.compile(r"^[0-9a-f]{40}$")
BIAS_PATTERNS = (
    re.compile(r"直接\s*workflow_execute"),
    re.compile(r"必须直接.{0,12}实试推进"),
    re.compile(r"直接空执行"),
)
HONEST_MARKERS = ("抽象", "abstract")


def _load(path: Path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), raw


def validate(data, expected_primitives_sha=None, expected_implementation_sha=None):
    errors = []

    def fail(code, detail):
        errors.append({"code": code, "detail": detail})

    if not isinstance(data, dict) or data.get("schema") != SCHEMA_CONST:
        fail("SCHEMA_CONST", f"schema must be {SCHEMA_CONST!r}")
        return {"valid": False, "verdict": "FAIL", "errors": errors,
                "checked_rules": []}
    for field in ("workflow_key", "definition_version"):
        if not isinstance(data.get(field), str) or not data[field]:
            fail("REQUIRED_FIELD", f"{field} must be a non-empty string")

    lean = data.get("lean_binding") or {}
    if not isinstance(lean, dict):
        lean = {}
    sha = lean.get("primitives_main_sha")
    if not isinstance(sha, str) or not SHA256_RE.match(sha):
        fail("INVALID_PRIMITIVES_SHA", "lean_binding.primitives_main_sha must be a 40-hex sha")
    theorems = lean.get("theorems")
    if not isinstance(theorems, list) or not theorems:
        fail("LEAN_THEOREMS_EMPTY", "lean_binding.theorems must list at least one bound theorem")
    audit = lean.get("axiom_audit") or ""
    declares_sorry = re.search(r"sorryAx", audit) and not re.search(
        r"sorryAx[^;\n]*\b(absent|free|无|未使用)\b", audit)
    if not audit or declares_sorry:
        fail("AXIOM_AUDIT_INVALID", "axiom_audit must be present and free of sorryAx")
    honest = lean.get("honest_boundary") or ""
    if len(honest) < 40 or not any(m in honest for m in HONEST_MARKERS):
        fail("MISSING_HONEST_BOUNDARY",
             "honest_boundary must state that Lean validates the abstract model only")

    if expected_primitives_sha is not None and sha != expected_primitives_sha:
        fail("STALE_LEAN_BINDING",
             f"declaration binds {sha!r} but current primitives main is {expected_primitives_sha!r}")
    if expected_implementation_sha is not None:
        impl = data.get("implementation_revision")
        if impl != expected_implementation_sha:
            fail("STALE_IMPLEMENTATION_BINDING",
                 f"declaration binds {impl!r} but current implementation is {expected_implementation_sha!r}")

    edges = data.get("edges") or []
    nodes = data.get("nodes") or []
    node_keys = set()
    review_nodes = set()
    evidence_nodes = set()
    for n in nodes:
        key = n.get("node_key")
        if not isinstance(key, str) or not key:
            fail("REQUIRED_FIELD", "every node needs a non-empty node_key")
            continue
        node_keys.add(key)
        if n.get("review_or_acceptance"):
            review_nodes.add(key)
        for h in n.get("executor_hints") or []:
            if any(p.search(h) for p in BIAS_PATTERNS):
                fail("HINT_BIAS", f"node {key} executor hint injects direct-empty-execute bias: {h!r}")

    seen_keys = set()
    return_edges_by_source = set()
    for e in edges:
        key = e.get("transition_key")
        if not isinstance(key, str) or not key:
            fail("REQUIRED_FIELD", "every edge needs a non-empty transition_key")
            continue
        if key in seen_keys:
            fail("DUPLICATE_EDGE", f"transition_key {key!r} declared twice")
        seen_keys.add(key)
        effect = e.get("effect")
        if effect not in ("ADVANCE", "RETURN", "TERMINAL"):
            fail("INVALID_EFFECT", f"edge {key!r} has effect {effect!r}")
        src = e.get("source_node")
        tgt = e.get("target_node")
        for ref in (src, tgt):
            if ref is not None and node_keys and ref not in node_keys:
                fail("UNKNOWN_NODE", f"edge {key!r} references unknown node {ref!r}")
        if effect == "RETURN" and src:
            return_edges_by_source.add(src)
        produces = e.get("produces_evidence")
        if produces is True:
            schema = e.get("submission_schema")
            if not isinstance(schema, dict) or not schema:
                fail("EVIDENCE_EDGE_NULL_SCHEMA",
                     f"evidence-producing edge {key!r} must declare a non-empty submission_schema")
        elif produces is None:
            fail("REQUIRED_FIELD", f"edge {key!r} must declare produces_evidence explicitly")

    for rn in sorted(review_nodes):
        if rn not in return_edges_by_source:
            fail("MISSING_RETURN_EDGE",
                 f"review/acceptance node {rn!r} has no declared RETURN edge back to its producer")

    rules = ["EVIDENCE_EDGE_NULL_SCHEMA", "MISSING_RETURN_EDGE", "HINT_BIAS",
             "LEAN_BINDING", "STALE_BINDING", "SCHEMA"]
    return {"valid": not errors, "verdict": "PASS" if not errors else "FAIL",
            "errors": errors, "checked_rules": rules}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--declaration", required=True, type=Path)
    parser.add_argument("--expected-primitives-sha", default=None)
    parser.add_argument("--expected-implementation-sha", default=None)
    args = parser.parse_args(argv)
    try:
        data, _raw = _load(args.declaration)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "verdict": "UNKNOWN",
                          "errors": [{"code": "UNREADABLE", "detail": str(exc)}]}, indent=2))
        return 2
    res = validate(data, args.expected_primitives_sha, args.expected_implementation_sha)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
