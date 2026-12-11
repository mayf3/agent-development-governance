#!/usr/bin/env python3
"""M5-C anchored-delivery provenance verifier (GOAL-M5-04A).

Independent anti-false-green gate for delivery evidence, implementing the
six-conjunct CanAdvance of mayf3/primitives@8e608dc6
(`AgentWorkflow.M5AnchoredDelivery.lean`, merged in primitives#40):

  1. ANCESTOR            authoritative git DAG ancestry computed via
                         `git merge-base --is-ancestor`; evidence-supplied
                         chains are recorded for audit but NEVER trusted
                         (blocks ce_forged_chain_rejected and the
                         97cab340 old-snapshot false-green class).
  2. REMOTE_HEAD_BINDING observed_remote_head == candidate_head
                         (blocks unpushed_local_commit_cannot_advance).
  3. PR_PRESENCE         a pull-request id must exist.
  4. GATE_POLICY_ADMISSION set-containment of required checks in the
                         candidate's declared checks — deliberately NOT a
                         version-number comparison (blocks
                         ce_version_number_is_not_admission).
  5. TESTED_HEAD_BINDING tested_head == candidate_head; a pushed new commit
                         invalidates old test receipts.
  6. DIGEST_BINDING      artifact_digest == test_receipt_digest.

Merged ≠ deployed: a `delivery_state` record with pr_merged=true and
deployed=false yields evidence_type MERGED_NOT_DEPLOYED — merge status is
never promoted to DEPLOYED or PRODUCT_ACCEPTED.

Usage:
  python3 tools/validate_anchored_delivery.py \
      --evidence evidence.json --authority /path/to/git-dir-or-worktree \
      [--output verdict.json]
  python3 tools/validate_anchored_delivery.py --deployment-state state.json

Exit codes: 0 = canAdvance true (or deployment record consistent);
1 = rejected; 2 = input error.

Model-level only: no claim of runtime verification; correspondence with
real deployment tooling is a separate consumer obligation.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

POLICY_RELATION = "set_containment"
EVIDENCE_MERGED = "GIT_MERGED"
EVIDENCE_DEPLOYED = "DEPLOYED"
EVIDENCE_PRODUCT_ACCEPTED = "PRODUCT_ACCEPTED"


def _load_json(path: str | None, inline: str | None, what: str) -> dict:
    if inline:
        try:
            data = json.loads(inline)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"2: invalid {what} JSON: {exc}") from exc
    elif path:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except OSError as exc:
            raise SystemExit(f"2: cannot read {what}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise SystemExit(f"2: invalid {what} JSON: {exc}") from exc
    else:
        raise SystemExit(f"2: missing {what}")
    if not isinstance(data, dict):
        raise SystemExit(f"2: {what} must be a JSON object")
    return data


def _require(evidence: dict, key: str) -> Any:
    if key not in evidence:
        raise SystemExit(f"2: evidence missing field: {key}")
    return evidence[key]


def _git(args: list[str], authority: str) -> dict:
    """Run git against the authoritative repository (read-only)."""
    cmd = ["git", "--git-dir", authority, *args]
    return {
        "ok": subprocess.run(cmd, capture_output=True, text=True).returncode == 0,
        "stdout": "",
        "stderr": "",
    }


def check_ancestor(authority: str, base: str, head: str) -> dict:
    """Gate 1: authoritative DAG ancestry; claimed chains are ignored."""
    missing = _git(["cat-file", "-t", base], authority)
    missing_head = _git(["cat-file", "-t", head], authority)
    if not (missing["ok"] and missing_head["ok"]):
        return {"gate": "ANCESTOR", "ok": False,
                "reason_code": "OBJECT_MISSING_FROM_AUTHORITY"}
    probe = _git(["merge-base", "--is-ancestor", base, head], authority)
    if probe["ok"]:
        return {"gate": "ANCESTOR", "ok": True, "reason_code": "ANCESTOR_OK"}
    return {"gate": "ANCESTOR", "ok": False, "reason_code": "ANCESTOR_MISSING"}


def check_remote_head_binding(evidence: dict) -> dict:
    """Gate 2: observed remote head must equal the candidate head."""
    remote = _require(evidence, "observed_remote_head")
    head = _require(evidence, "candidate_head")
    ok = remote == head
    return {"gate": "REMOTE_HEAD_BINDING", "ok": ok,
            "reason_code": "REMOTE_HEAD_OK" if ok else "REMOTE_HEAD_MISMATCH"}


def check_pr_presence(evidence: dict) -> dict:
    """Gate 3: a pull-request id must be present and non-empty."""
    pr = _require(evidence, "pr_id")
    ok = isinstance(pr, str) and bool(pr.strip())
    return {"gate": "PR_PRESENCE", "ok": ok,
            "reason_code": "PR_OK" if ok else "PR_MISSING"}


def check_gate_policy_admission(evidence: dict) -> dict:
    """Gate 4: required checks must be a subset of candidate checks.

    Deliberately a set-containment relation; evidence may carry policy
    version numbers for audit but they NEVER participate (a higher version
    with weaker checks is rejected — mirrors
    ce_version_number_is_not_admission).
    """
    required = _require(evidence, "gate_checks_required")
    candidate = _require(evidence, "gate_checks_candidate")
    if not isinstance(required, list) or not isinstance(candidate, list):
        return {"gate": "GATE_POLICY_ADMISSION", "ok": False,
                "reason_code": "POLICY_MALFORMED"}
    ok = all(c in candidate for c in required)
    weaker_but_higher = (
        isinstance(evidence.get("policy_version_candidate"), (int, float))
        and isinstance(evidence.get("policy_version_required"), (int, float))
        and evidence["policy_version_candidate"] > evidence["policy_version_required"]
        and not ok)
    detail: dict[str, Any] = {"relation": POLICY_RELATION,
                              "required": required, "candidate": candidate}
    if not ok:
        missing = [c for c in required if c not in candidate]
        detail["missing"] = missing
        if weaker_but_higher:
            detail["note"] = "higher policy version with weaker checks rejected"
    return {"gate": "GATE_POLICY_ADMISSION", "ok": ok,
            "reason_code": "GATE_POLICY_OK" if ok else "GATE_POLICY_NOT_ADMITTED",
            "detail": detail}


def check_tested_head_binding(evidence: dict) -> dict:
    """Gate 5: the tested head must equal the candidate head."""
    tested = _require(evidence, "tested_head")
    head = _require(evidence, "candidate_head")
    ok = tested == head
    return {"gate": "TESTED_HEAD_BINDING", "ok": ok,
            "reason_code": "TESTED_HEAD_OK" if ok else "TESTED_HEAD_MISMATCH"}


def check_digest_binding(evidence: dict) -> dict:
    """Gate 6: the artifact digest must equal the test receipt digest."""
    artifact = _require(evidence, "artifact_digest")
    receipt = _require(evidence, "test_receipt_digest")
    ok = artifact == receipt
    return {"gate": "DIGEST_BINDING", "ok": ok,
            "reason_code": "DIGEST_OK" if ok else "DIGEST_MISMATCH"}


def evaluate(evidence: dict, authority: str) -> dict:
    """Run all six gates; return the full machine-readable verdict."""
    base = str(_require(evidence, "required_base"))
    head = str(_require(evidence, "candidate_head"))
    gates = [
        check_ancestor(authority, base, head),
        check_remote_head_binding(evidence),
        check_pr_presence(evidence),
        check_gate_policy_admission(evidence),
        check_tested_head_binding(evidence),
        check_digest_binding(evidence),
    ]
    can_advance = all(g["ok"] for g in gates)
    return {
        "can_advance": can_advance,
        "verdict": "CAN_ADVANCE" if can_advance else "ADVANCE_REJECTED",
        "gates": gates,
        "claimed_chain_ignored": True,
        "policy_relation": POLICY_RELATION,
        "evidence_echo": {"required_base": base, "candidate_head": head,
                          "pr_id": evidence.get("pr_id", "")},
    }


def evaluate_deployment(state: dict) -> dict:
    """Merged ≠ deployed: classify the record without inventing acceptance."""
    merged = bool(state.get("pr_merged"))
    deployed = bool(state.get("deployed"))
    digest = state.get("deployed_digest")
    if merged and not deployed:
        evidence_type = EVIDENCE_MERGED
        note = "merge recorded; deployment and product acceptance NOT implied"
    elif merged and deployed:
        evidence_type = EVIDENCE_DEPLOYED
        note = "deployment recorded; product acceptance requires its own receipt"
    else:
        evidence_type = "NONE"
        note = "neither merged nor deployed"
    return {"evidence_type": evidence_type, "note": note,
            "deployed_digest": digest,
            "product_accepted": None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--evidence-file", help="delivery evidence JSON path")
    parser.add_argument("--evidence", help="delivery evidence JSON inline")
    parser.add_argument("--authority",
                        help="authoritative git dir (bare) or worktree path")
    parser.add_argument("--output", help="optional verdict JSON output path")
    parser.add_argument("--deployment-state-file",
                        help="merged/deployed record JSON path")
    parser.add_argument("--deployment-state",
                        help="merged/deployed record JSON inline")
    args = parser.parse_args(argv)

    if args.deployment_state_file or args.deployment_state:
        state = _load_json(args.deployment_state_file, args.deployment_state,
                           "deployment state")
        verdict = evaluate_deployment(state)
    elif args.evidence_file or args.evidence:
        if not args.authority:
            raise SystemExit("2: --authority is required for delivery gates")
        evidence = _load_json(args.evidence_file, args.evidence, "evidence")
        verdict = evaluate(evidence, args.authority)
    else:
        raise SystemExit("2: provide --evidence/--evidence-file or "
                         "--deployment-state/--deployment-state-file")

    text = json.dumps(verdict, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    print(text, end="")
    ok = verdict.get("can_advance", verdict.get("evidence_type") is not None)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
