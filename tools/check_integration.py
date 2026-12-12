#!/usr/bin/env python3
"""Diagnose a two-parent Git snapshot and its listed distribution bytes.

Offline checks say nothing about the live PR. Live observations are separate
reads, not an atomic merge window. No mode authorizes a merge or release.
Run in the repository with the commits and merge history available locally.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess

if __package__:
    from . import build_manifest as manifest, validate_anchored_delivery as m5
else:
    import build_manifest as manifest
    import validate_anchored_delivery as m5

REPO = "mayf3/agent-development-governance"
REMOTE = f"https://github.com/{REPO}.git"
CHECK = "snapshot-listed-blobs"


def git(*args):
    return subprocess.run(["git", "--no-replace-objects", *args], check=True,
                          capture_output=True, timeout=m5.AUTHORITY_TIMEOUT_SECONDS).stdout


def observe(probe, *args):
    try:
        return {"status": "passed", **probe(*args)}
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except (OSError, subprocess.CalledProcessError) as exc:
        return {"status": "unknown", "reason": str(exc)}
    except ValueError as exc:
        return {"status": "failed", "reason": str(exc)}


def distribution(commit):
    """Rebuild listed entries from regular blobs, never execute candidate code."""
    if git("cat-file", "-t", commit).strip() != b"commit":
        raise ValueError("expected a commit")
    blobs = {}
    for entry in git("ls-tree", "-rz", "--full-tree", commit).split(b"\0"):
        if entry.startswith((b"100644 blob ", b"100755 blob ")):
            meta, name = entry.split(b"\t", 1)
            mode, _, oid = meta.decode().split()
            blobs[name.decode(errors="surrogateescape")] = (oid, mode)

    def read(path):
        if path not in blobs:
            raise ValueError(f"missing regular blob: {path}")
        return git("cat-file", "blob", blobs[path][0])

    raw = read("distribution/manifest.json")
    data = json.loads(raw)
    version = read("VERSION").decode().strip()
    if (not isinstance(data, dict) or not version
            or not isinstance(data.get("files"), list) or not data["files"]):
        raise ValueError("invalid distribution manifest or VERSION")
    entries = {}
    for entry in data["files"]:
        path = entry.get("path") if isinstance(entry, dict) else None
        if not isinstance(path, str) or not path.startswith(".agents/") or path in entries:
            raise ValueError("invalid or duplicate distribution path")
        blob = read(path)
        entries[path] = {"path": path, "sha256": manifest.sha256_bytes(blob), "size": len(blob)}
    rebuilt = manifest.serialize({
        "$schema": "urn:mayf3:agent-development-governance:distribution-manifest:v0",
        "schema_version": 1, "distribution": manifest.DISTRIBUTION,
        "version": version, "files": list(entries.values()),
    })
    if rebuilt != raw:
        raise ValueError("listed blobs do not reproduce the manifest")
    return {"version": version, "files": len(entries), "sha256": manifest.sha256_bytes(raw),
            "rebuilt_sha256": manifest.sha256_bytes(rebuilt),
            "listed_modes": {path: blobs[path][1] for path in entries}}


def mode_changes(candidate, integration):
    """Compare verified inventories only. A missing side of a listed path is explicit."""
    if candidate is None or integration is None:
        return None
    return {path: {"candidate": candidate.get(path), "integration": integration.get(path)}
            for path in sorted(candidate.keys() | integration.keys())
            if candidate.get(path) != integration.get(path)}


def merge(base, candidate, integration):
    tree, *parents = git("show", "-s", "--format=%T %P", integration).decode().split()
    result = {"parents": parents, "tree": tree}
    if parents != [base, candidate]:
        return {**result, "status": "failed", "reason": "ordered parents differ"}
    try:
        expected = git("merge-tree", "--write-tree", base, candidate).decode().strip()
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 1:
            return {**result, "status": "failed", "reason": "merge conflict"}
        raise
    return {**result, "expected_tree": expected,
            "status": "passed" if expected == tree else "failed"}


def current(ref, expected):
    actual = m5.lookup_remote_head(REMOTE, ref)
    return {"ref": ref, "observed": actual, "status": "passed" if actual == expected else "failed"}


def anchored(args, subject):
    # M5 describes H alone. A different integration digest is reported separately.
    evidence = dict(required_base=args.required_base, candidate_head=args.candidate,
                    tested_head=args.candidate, pr_id=args.pr,
                    gate_checks_required=[CHECK], gate_checks_candidate=[CHECK],
                    delivered_artifact_digest=subject["sha256"],
                    tested_artifact_digest=subject["rebuilt_sha256"])
    # The evaluator groups transport errors together. Keep timeout attribution.
    timeouts = []

    def timed(label, query):
        def read(*params):
            try:
                return query(*params)
            except subprocess.TimeoutExpired:
                timeouts.append(label)
                raise
        return read

    verdict = m5.evaluate(evidence, ".", pr_repository=REPO,
                          authoritative_remote=REMOTE, target_ref=args.branch,
                          query_remote_head=timed("remote", m5.lookup_remote_head),
                          query_pr=timed("pr", m5.lookup_pull_request))
    status = "passed" if verdict["can_advance"] else "failed"
    if any(g["reason_code"].endswith("_UNAVAILABLE") for g in verdict["gates"]):
        status = "unknown"
    return {"status": "timeout" if timeouts else status, "timeouts": timeouts,
            "tested_head": args.candidate, **verdict}


def snapshot(args):
    live = bool(args.pr)
    h = observe(distribution, args.candidate)
    m = observe(distribution, args.integration)
    # Byte equality is the existing manifest contract. Mode drift is separate
    # evidence, never permission to run a script or a new approval requirement.
    changes = mode_changes(h.pop("listed_modes", None), m.pop("listed_modes", None))
    checks = {"candidate_manifest": h, "integration_manifest": m,
              "merge": observe(merge, args.base, args.candidate, args.integration)}
    if live:
        checks["m5"] = (observe(anchored, args, h) if h["status"] == "passed" else
                        {"status": "skipped", "reason": "candidate manifest unavailable"})
        checks["main_ref"] = observe(current, "refs/heads/main", args.base)
        checks["merge_ref"] = observe(current, f"refs/pull/{args.pr}/merge", args.integration)
    ok = all(c["status"] == "passed" for c in checks.values())
    if not live:
        for name in ("m5", "main_ref", "merge_ref"):
            checks[name] = {"status": "disabled"}
    return {"mode": "live" if live else "offline", "scope": "two-parent merge and listed blobs only",
            "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "coordinates": vars(args), "snapshot_ok": ok, "checks": checks,
            "listed_mode_changes": changes,
            "same_distribution": h["sha256"] == m["sha256"] if "sha256" in h and "sha256" in m else None}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({"snapshot_ok": False, "error": message}))
        raise SystemExit(2)


def main():
    parser = Parser(description=__doc__)
    for name in ("base", "candidate", "integration"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--pr")
    parser.add_argument("--branch", help="fully qualified branch ref for live M5 readback")
    parser.add_argument("--required-base", help="M5 required ancestor, defaults to --base")
    args = parser.parse_args()
    if args.pr is None:
        if args.branch is not None or args.required_base is not None:
            parser.error("--branch and --required-base require --pr")
    elif (not re.fullmatch("[1-9][0-9]*", args.pr) or not args.branch
          or not args.branch.startswith("refs/heads/")):
        parser.error("live mode requires a numeric PR and --branch refs/heads/...")
    elif args.required_base is None:
        args.required_base = args.base
    if not all(m5.OBJECT_ID.fullmatch(x) for x in
               (args.base, args.candidate, args.integration, args.required_base) if x is not None):
        parser.error("use full commit IDs")
    report = snapshot(args)
    print(json.dumps(report, indent=2))
    return 0 if report["snapshot_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
