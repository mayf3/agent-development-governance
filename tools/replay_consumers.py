#!/usr/bin/env python3
"""Compare committed governance distributions in disposable Git repositories."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STABLE = "0595e7e8a5f5bcd45660ca19fdabe932637af2ec"  # v1.1.0
SAMPLES = ("empty", "proposed")
LOCK = ".agents/governance.lock.json"
LOCAL = ("AGENTS.md", ".agents/local/README.md", "docs/specs/README.md")
MANIFEST = "distribution/manifest.json"
PREPARED = "2026-12-11T00:00:00Z"  # fixed simulation input


class Regression(Exception):
    """An observation contradicted the replay's expected behavior."""


def require(condition, message):
    if not condition:
        raise Regression(message)


def run(cwd, *args, expected=0):
    # A caller's index, work tree or hooks must never receive the simulated commits.
    keep = ("PATH", "SYSTEMROOT", "WINDIR", "TMPDIR", "TEMP", "TMP")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(LC_ALL="C", GIT_NO_REPLACE_OBJECTS="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0")
    p = subprocess.run(args, cwd=cwd, capture_output=True, timeout=30, env=env)
    if p.returncode != expected:
        label = args[1] if args[0] == "git" else Path(args[2]).name
        error = Regression if args[0] != "git" and p.returncode in (0, 1) else ValueError
        raise error(f"{label}: exit {p.returncode}, expected {expected}")
    return p.stdout if expected == 0 else p.stderr


def git(cwd, *args):
    return run(cwd, "git", *args).decode().strip()


def python(root, script, *args, expected=0):
    return run(root, sys.executable, "-IB", script, *args, expected=expected)


def source(temp, sha):
    repo = temp / sha
    git(ROOT, "clone", "-q", "--shared", "--no-checkout", str(ROOT), str(repo))
    git(repo, "checkout", "-q", "--detach", sha)
    require(git(repo, "rev-parse", "HEAD") == sha, "source drift")
    python(repo, "tools/build_manifest.py", "--check")
    return repo


def bind_lock(target, pin, raw, status):
    lock = json.loads((target / LOCK).read_bytes())
    manifest = json.loads(raw)
    require(lock["source_commit"] == pin and lock["version"] == manifest["version"]
            and lock["distribution_manifest_sha256"] == hashlib.sha256(raw).hexdigest()
            and lock["files"] == manifest["files"] and lock["adoption"]["status"] == status,
            "lock does not bind the expected source, inventory and adoption")
    return lock


def prepare(repo, target):
    python(repo, "tools/vendor.py", "--source-commit", repo.name, "--target", str(target),
           "--prepared-at", PREPARED, "--prepared-by", "isolated-replay", "--apply")
    lock = bind_lock(target, repo.name, (repo / MANIFEST).read_bytes(), "proposed")
    python(repo, "tools/verify_vendor.py", "--target", str(target))
    for item in lock["files"]:
        path = item["path"]
        require((target / path).read_bytes() == (repo / path).read_bytes(), "payload differs from source")
    rejection = python(repo, "tools/verify_vendor.py", "--target", str(target),
                       "--require-accepted", expected=1)
    require(b"adoption is not accepted" in rejection, "wrong rejection for proposed lock")
    return lock


def entrypoints(target, local):
    """Report literal references before rollback, without interpreting local policy."""
    index = "docs/specs/README.md"
    text = (target / index).read_text(encoding="utf-8", errors="replace")
    template = target / ".agents/templates/GOVERNANCE_ADOPTION_SPEC_TEMPLATE.md"
    return {
        "index_origin": "preserved" if index in local else "created",
        "workflow_mentions": sorted(set(re.findall(r"\bSPEC_GOVERNANCE_V\d+\.md\b", text))),
        "template_authorities": re.findall(r"^ +authority_id: (\S+)$",
                                           template.read_text(encoding="utf-8"), re.M),
    }


def trial(repo, target):
    git(target, "init", "-q")
    for key, value in (("user.name", "Replay"), ("user.email", "replay@example.invalid"),
                       ("commit.gpgsign", "false"), ("core.filemode", "true"),
                       ("core.hooksPath", os.devnull)):
        git(target, "config", key, value)
    verify = ["tools/verify_vendor.py", "--target", str(target)]
    existing = (target / LOCK).exists()
    if existing:
        python(repo, *verify)
    local = {p: (target / p).read_bytes() for p in LOCAL if (target / p).is_file()}
    git(target, "add", "-f", ".")
    git(target, "commit", "-qm", "input", "--allow-empty")
    before = git(target, "rev-parse", "HEAD^{tree}")
    # Git tracks the executable flag but not all ordinary POSIX permissions.
    tools = {p: p.stat().st_mode & 0o777 for p in (target / ".agents/tools").glob("*.py")
             if os.name == "posix" and p.is_file()}
    lock = prepare(repo, target)
    permissions = {p.name: {"before": format(mode, "04o"), "after": format(p.stat().st_mode & 0o777, "04o")}
                   for p, mode in sorted(tools.items())}
    for path in LOCAL:
        require((target / path).is_file(), "missing local template")
        if path in local:
            require((target / path).read_bytes() == local[path], "local file changed")
    git(target, "add", "-f", ".")
    references = entrypoints(target, local)
    modes = git(target, "diff", "--cached", "--summary", "--", ".agents/tools")
    # A repeated preparation at a fixed timestamp can have an empty delta.
    updated = git(target, "write-tree")
    if updated != before:
        git(target, "commit", "-qm", "proposed update")
        git(target, "revert", "--no-edit", "HEAD")
    restored = git(target, "rev-parse", "HEAD^{tree}")
    require(restored == before
            and not git(target, "status", "--porcelain", "--untracked-files=all"),
            "rollback failed to restore the complete input")
    if existing:
        python(repo, *verify)
    return {"input_tree": before, "files": len(lock["files"]), "local_retained": sorted(local),
            "proposed_rejected_as_accepted": True, "updated_tree": updated, "restored_tree": restored,
            "rollback": "reverted" if updated != before else "no_change",
            "manifest_sha256": lock["distribution_manifest_sha256"], "entrypoints": references,
            "tool_permissions": permissions,
            "mode_changes": [line.strip() for line in modes.splitlines() if "mode change" in line]}


def observe(fn, *args):
    try:
        return {"status": "completed", **fn(*args)}
    except Regression as exc:
        return {"status": "failed", "error": str(exc)}
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except (OSError, ImportError, KeyError, ValueError) as exc:
        return {"status": "unknown", "error": str(exc)}


def setup(sources, sample, target):
    if sample == "proposed":
        prepare(sources["baseline"], target)
        if os.name == "posix":
            # Model a user choosing direct execution after installation.
            script = target / ".agents/tools/verify_governance.py"
            script.chmod(0o755)
    else:
        require(sample == "empty", "unknown replay input")
    return {}


def compare(temp, sources, sample):
    def run_side(repo):
        with tempfile.TemporaryDirectory(dir=temp) as work:
            target = Path(work)
            prepared = observe(setup, sources, sample, target)
            if prepared["status"] != "completed":
                return dict(prepared, stage="setup")
            return dict(observe(trial, repo, target), stage="trial")

    result = {side: observe(run_side, repo) for side, repo in sources.items()}
    old, new = result["baseline"], result["candidate"]
    if old["status"] != "completed" or new["status"] != "completed":
        regression = (old["status"] == "completed" and new["status"] == "failed"
                      and new.get("stage") == "trial")
        result["classification"] = "candidate_regression" if regression else "inconclusive"
        result["status"] = "failed" if regression else "incomplete"
        return result
    if old["input_tree"] != new["input_tree"]:
        return dict(result, status="failed", error="comparison inputs differ")
    result["inventory_delta"] = new["files"] - old["files"]
    if old["mode_changes"] and not new["mode_changes"]:
        result["classification"] = "mode_loss_fixed"
    elif new["mode_changes"] != old["mode_changes"]:
        result["classification"] = "mode_delta_for_review"
    elif old["mode_changes"]:
        result["classification"] = "existing_mode_loss"
    else:
        result["classification"] = "preserved"
    if new["mode_changes"] or any(
            pair["before"] != pair["after"] for pair in new["tool_permissions"].values()):
        result.update(status="failed", error="candidate changed existing script permissions")
        if not new["mode_changes"]:
            result["classification"] = "permission_drift"
    return result


def replay(report):
    cases = SAMPLES
    sides = ("baseline", "candidate")
    coverage = report["coverage"] = {"planned_arms": len(cases) * len(sides), "completed_arms": 0}
    require(cases and len(set(cases)) == len(cases), "empty or duplicate replay plan")
    report.update(git=git(ROOT, "--version"), candidate=git(ROOT, "rev-parse", "HEAD"))
    with tempfile.TemporaryDirectory() as work:
        temp = Path(work)
        sources = {side: source(temp, report[side]) for side in sides}
        for sample in cases:
            row = observe(compare, temp, sources, sample)
            report["samples"].append(dict(row, sample=sample))
            coverage["completed_arms"] += sum(row.get(side, {}).get("status") == "completed"
                                              for side in sides)
        outcomes = [r["status"] for r in report["samples"]]
        if coverage["completed_arms"] != coverage["planned_arms"]:
            outcomes.append("incomplete")
        if all(state == "completed" for state in outcomes):
            return {}
        return {"status": "failed" if "failed" in outcomes else "incomplete"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    report = {"started": dt.datetime.now(dt.timezone.utc).isoformat(), "python": platform.python_version(),
              "baseline": STABLE, "prepared_at_input": PREPARED, "samples": []}
    report.update(observe(replay, report))
    print(json.dumps(report, indent=2))
    return int(report["status"] != "completed")


if __name__ == "__main__":
    sys.exit(main())
