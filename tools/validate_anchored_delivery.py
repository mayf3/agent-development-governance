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
  2. REMOTE_HEAD_BINDING query the exact remote branch ref and bind its head
                         to the candidate (blocks unpushed local commits).
  3. PR_PRESENCE         query the open pull request and bind its head to
                         both the candidate and the tested commit.
  4. GATE_POLICY_ADMISSION set-containment of required checks in the
                         candidate's declared checks — deliberately NOT a
                         version-number comparison (blocks
                         ce_version_number_is_not_admission).
  5. TESTED_HEAD_BINDING tested_head == candidate_head; a pushed new commit
                         invalidates old test receipts.
  6. DIGEST_BINDING      nonempty delivered and tested artifact digests match.

Merged ≠ deployed: a `delivery_state` record with git_merged=true and
deployed=false yields evidence_type GIT_MERGED. Product acceptance requires
its own explicit Boolean evidence.

Usage:
  python3 tools/validate_anchored_delivery.py \
      --evidence-file evidence.json --authority /path/to/git-dir-or-worktree \
      --authoritative-remote https://github.com/OWNER/REPO.git \
      --target-ref refs/heads/BRANCH --pr-repository OWNER/REPO \
      [--output verdict.json]
  python3 tools/validate_anchored_delivery.py --deployment-state-file state.json

The caller supplies the trusted Git and PR coordinates separately from the
evidence. Evidence-supplied remote and PR head values are ignored.

Exit codes: 0 = canAdvance true (or deployment record consistent);
1 = rejected; 2 = input error.

Model-level only: no claim of runtime verification; correspondence with
real deployment tooling is a separate consumer obligation.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

POLICY_RELATION = "set_containment"
EVIDENCE_MERGED = "GIT_MERGED"
EVIDENCE_DEPLOYED = "DEPLOYED"
AUTHORITY_TIMEOUT_SECONDS = 15
OBJECT_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")

RemoteHeadQuery = Callable[[str, str], str | None]
PullRequestQuery = Callable[[str, str], dict[str, Any] | None]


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


def _is_object_id(value: object) -> bool:
    return isinstance(value, str) and OBJECT_ID.fullmatch(value) is not None


def _git(args: list[str], authority: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", authority, *args],
        capture_output=True, text=True, timeout=AUTHORITY_TIMEOUT_SECONDS,
    )


def check_ancestor(authority: str, base: str, head: str) -> dict:
    """Gate 1: authoritative DAG ancestry; claimed chains are ignored."""
    try:
        for commit in (base, head):
            if not _is_object_id(commit):
                return {"gate": "ANCESTOR", "ok": False,
                        "reason_code": "OBJECT_MISSING_FROM_AUTHORITY"}
            obj = _git(["cat-file", "-t", commit], authority)
            if obj.returncode != 0 or obj.stdout.strip() != "commit":
                return {"gate": "ANCESTOR", "ok": False,
                        "reason_code": "OBJECT_MISSING_FROM_AUTHORITY"}
        probe = _git(["merge-base", "--is-ancestor", base, head], authority)
    except (OSError, subprocess.TimeoutExpired):
        return {"gate": "ANCESTOR", "ok": False,
                "reason_code": "GIT_AUTHORITY_UNAVAILABLE"}
    if probe.returncode == 0:
        return {"gate": "ANCESTOR", "ok": True, "reason_code": "ANCESTOR_OK"}
    return {"gate": "ANCESTOR", "ok": False, "reason_code": "ANCESTOR_MISSING"}


def lookup_remote_head(authoritative_remote: str, target_ref: str) -> str | None:
    """Read a fully qualified branch ref. None means the ref does not exist."""
    result = subprocess.run(
        ["git", "ls-remote", "--exit-code", "--refs", "--",
         authoritative_remote, target_ref],
        capture_output=True, text=True, timeout=AUTHORITY_TIMEOUT_SECONDS,
    )
    if result.returncode == 2:
        return None
    if result.returncode != 0:
        raise OSError("git ls-remote could not query the authority")
    heads = []
    for line in result.stdout.splitlines():
        sha, separator, ref = line.partition("\t")
        if not separator or not _is_object_id(sha):
            raise OSError("git ls-remote returned a malformed ref")
        if ref == target_ref:
            heads.append(sha)
    if not heads:
        # ls-remote patterns also match ref-name suffixes.
        return None
    if len(heads) != 1:
        raise OSError("git ls-remote returned duplicate exact refs")
    return heads[0]


def check_remote_head_binding(
    candidate_head: str, authoritative_remote: str | None, target_ref: str | None,
    query_remote_head: RemoteHeadQuery,
) -> dict:
    """Gate 2: independently observed remote head must equal candidate head."""
    gate = {"gate": "REMOTE_HEAD_BINDING", "ok": False}
    if (not isinstance(authoritative_remote, str) or not authoritative_remote.strip()
            or not isinstance(target_ref, str) or not target_ref.startswith("refs/heads/")
            or not target_ref.removeprefix("refs/heads/")
            or any(char in target_ref for char in "*?[")):
        return {**gate, "reason_code": "REMOTE_AUTHORITY_UNAVAILABLE"}
    try:
        remote_head = query_remote_head(authoritative_remote, target_ref)
    except (OSError, subprocess.TimeoutExpired):
        return {**gate, "reason_code": "REMOTE_AUTHORITY_UNAVAILABLE"}
    if remote_head is None:
        return {**gate, "reason_code": "REMOTE_REF_MISSING"}
    if not _is_object_id(remote_head):
        return {**gate, "reason_code": "REMOTE_AUTHORITY_UNAVAILABLE"}
    ok = remote_head == candidate_head
    return {**gate, "ok": ok,
            "reason_code": "REMOTE_HEAD_OK" if ok else "REMOTE_HEAD_MISMATCH",
            "detail": {"target_ref": target_ref, "observed_remote_head": remote_head}}


def lookup_pull_request(repository: str, pr_id: str) -> dict | None:
    """Read the numbered GitHub PR. None means GitHub reported no such PR."""
    result = subprocess.run(
        ["gh", "pr", "view", "--repo", repository,
         "--json", "headRefOid,state", "--", pr_id],
        capture_output=True, text=True, timeout=AUTHORITY_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        if f"Could not resolve to a PullRequest with the number of {pr_id}." in result.stderr:
            return None
        raise OSError("gh pr view could not query the authority")
    try:
        pr = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise OSError("gh pr view returned invalid JSON") from exc
    if not isinstance(pr, dict):
        raise OSError("gh pr view returned a non-object response")
    return pr


def check_pr_binding(evidence: dict, repository: str, query_pr: PullRequestQuery) -> dict:
    """Gate 3: bind the open PR's independently observed head to tested delivery."""
    gate = {"gate": "PR_PRESENCE", "ok": False}
    pr_id = evidence.get("pr_id")
    if not isinstance(pr_id, str):
        return {**gate, "reason_code": "PR_MISSING"}
    pr_id = pr_id.strip().removeprefix("PR-")
    if not re.fullmatch(r"[1-9][0-9]*", pr_id):
        return {**gate, "reason_code": "PR_MISSING"}
    if not repository:
        return {**gate, "reason_code": "PR_AUTHORITY_UNAVAILABLE"}
    try:
        pr = query_pr(repository, pr_id)
    except (OSError, subprocess.TimeoutExpired):
        return {**gate, "reason_code": "PR_AUTHORITY_UNAVAILABLE"}
    if pr is None:
        return {**gate, "reason_code": "PR_MISSING"}
    if not isinstance(pr, dict) or not isinstance(pr.get("state"), str):
        return {**gate, "reason_code": "PR_AUTHORITY_UNAVAILABLE"}
    if pr["state"] != "OPEN":
        return {**gate, "reason_code": "PR_STATE_INVALID", "detail": {"pr_state": pr["state"]}}
    pr_head = pr.get("headRefOid")
    if not _is_object_id(pr_head):
        return {**gate, "reason_code": "PR_AUTHORITY_UNAVAILABLE"}
    ok = pr_head == evidence.get("candidate_head") == evidence.get("tested_head")
    return {**gate, "ok": ok, "reason_code": "PR_OK" if ok else "PR_HEAD_MISMATCH",
            "detail": {"pr_head": pr_head, "pr_state": pr["state"]}}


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
    """Gate 6: both artifact digests must be present and match exactly."""
    delivered = evidence.get("delivered_artifact_digest")
    tested = evidence.get("tested_artifact_digest")
    for digest in (delivered, tested):
        if digest is not None and not isinstance(digest, str):
            return {"gate": "DIGEST_BINDING", "ok": False,
                    "reason_code": "INVALID_EVIDENCE_TYPE"}
    if not (isinstance(delivered, str) and delivered.strip()
            and isinstance(tested, str) and tested.strip()):
        return {"gate": "DIGEST_BINDING", "ok": False, "reason_code": "DIGEST_MISSING"}
    ok = delivered == tested
    return {"gate": "DIGEST_BINDING", "ok": ok,
            "reason_code": "DIGEST_OK" if ok else "DIGEST_MISMATCH"}


def evaluate(
    evidence: dict, authority: str, *, pr_repository: str,
    authoritative_remote: str | None = None, target_ref: str | None = None,
    query_remote_head: RemoteHeadQuery = lookup_remote_head,
    query_pr: PullRequestQuery = lookup_pull_request,
) -> dict:
    """Run the six gates using caller-configured authorities outside the evidence.

    Query callbacks return None for a confirmed missing ref or PR, and raise
    OSError if authority is unavailable. The PR callback receives a numeric
    string and returns the same JSON fields as gh pr view.
    """
    base = str(_require(evidence, "required_base"))
    head = str(_require(evidence, "candidate_head"))
    gates = [
        check_ancestor(authority, base, head),
        check_remote_head_binding(head, authoritative_remote, target_ref, query_remote_head),
        check_pr_binding(evidence, pr_repository, query_pr),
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
    for field in ("git_merged", "pr_merged", "deployed", "product_accepted"):
        if field in state and not isinstance(state[field], bool):
            return {"valid": False, "reason_code": "INVALID_EVIDENCE_TYPE",
                    "field": field, "evidence_type": "NONE", "product_accepted": None}
    if ("git_merged" in state and "pr_merged" in state
            and state["git_merged"] != state["pr_merged"]):
        return {"valid": False, "reason_code": "DEPLOYMENT_STATE_CONFLICT",
                "evidence_type": "NONE", "product_accepted": None}
    merged = state.get("git_merged", state.get("pr_merged", False))
    deployed = state.get("deployed", False)
    digest = state.get("deployed_digest")
    if merged and not deployed:
        evidence_type = EVIDENCE_MERGED
        note = "merge recorded; deployment and product acceptance NOT implied"
    elif merged and deployed:
        evidence_type = EVIDENCE_DEPLOYED
        note = "deployment recorded; product acceptance requires its own receipt"
    else:
        evidence_type = "NONE"
        note = "no merged delivery recorded"
    return {"valid": True, "evidence_type": evidence_type, "note": note,
            "deployed_digest": digest,
            "product_accepted": True if state.get("product_accepted") is True else None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--evidence-file", help="delivery evidence JSON path")
    parser.add_argument("--evidence", help="delivery evidence JSON inline")
    parser.add_argument("--authority",
                        help="authoritative git dir (bare) or worktree path")
    parser.add_argument("--authoritative-remote", help="trusted Git repository URL or path")
    parser.add_argument("--target-ref", help="trusted fully qualified branch ref")
    parser.add_argument("--pr-repository", help="trusted GitHub PR repository (OWNER/REPO)")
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
        if not (args.authority and args.pr_repository):
            parser.error("delivery gates require --authority and --pr-repository")
        evidence = _load_json(args.evidence_file, args.evidence, "evidence")
        verdict = evaluate(
            evidence, args.authority, authoritative_remote=args.authoritative_remote,
            target_ref=args.target_ref, pr_repository=args.pr_repository,
        )
    else:
        raise SystemExit("2: provide --evidence/--evidence-file or "
                         "--deployment-state/--deployment-state-file")

    text = json.dumps(verdict, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    print(text, end="")
    ok = verdict.get("can_advance", verdict.get("valid", False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
