#!/usr/bin/env python3
"""Verify source observations independently of private and host evidence.

CI: --public --governance-head <tested commit> reads 11 public sources.
Local: --agent-core-root DIR --svc-workflow-root DIR --personal-agent-root DIR
       --newsyslog-conf FILE checks all 14 observations. Supply the installed
       configuration. No log contents are read. Neither scope proves runtime
       behavior or compiles the existing proof sources.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
from typing import NamedTuple
import urllib.request


ROOT = Path(__file__).resolve().parents[2]
CORE = "aa0301bc380495c68b3c86296868ab4339ef018c"
SVC = "8ea624a9d1f12904a3350328f43fbe937b7002b8"


class Source(NamedTuple):
    name: str
    path: str
    digest: str
    pattern: str
    theorem: str


CORE_SOURCES = (
    Source("agent_core_hr_processor_bound",
           "packages/production-runtime/src/workflow/capability-runtime.js",
           "ad4d7186cc2f4ada8fb5e0d7fd211702c10459080905a6d9268019902599ac6e",
           r"createDefaultHrEscalationDeliver",
           "EventDrivenLiveness.well_wired_ingress_never_traps_in_accepted"),
    Source("agent_core_hr_string_correlation",
           "packages/production-runtime/src/workflow/hr-escalation-deliver.js",
           "8a2e54c78603c30b9b602a776133d563583fe008b7480ab0d8bb01360ac5b1ca",
           r"correlation:\s*`hr-escalation:\$\{payload\.requestId\}`",
           "WorkflowPlatformTotality.string_correlation_is_valid"),
    Source("agent_core_readback_capped_backoff",
           "packages/workflow-execution/src/recovery/readback.js",
           "e5c1249048c087f12b6d8e61b0ab44ef01101f280f6d407500a8251a19509f66",
           r"Math\.min\(", "WorkflowPlatformTotality.backoff_never_exceeds_cap"),
)
SVC_SOURCES = (
    Source("svc_workflow_outbox_hol_isolation", "src/store/postgres/outbox.rs",
           "bd02118fecb3b72f7d93a7cead741c6343a4dfd9b4942c1cbd6ee36bb5543fb1",
           r"dead_lettered_at\s+IS\s+NULL",
           "WorkflowPlatformTotality.dead_letter_never_blocks_later_entries"),
    Source("svc_workflow_terminal_takeover_fence", "src/store/postgres/responsibility_worker.rs",
           "726b378e98d9f28847d2f1b948e8784115d3c512d06c206dac1e1396ef9cb2b9",
           r"TERMINAL", "WorkflowPlatformTotality.settled_is_absorbing_under_takeover"),
    Source("svc_workflow_atomic_sla_timer",
           "src/store/postgres/workflow_instance_repository/execution_escalation.rs",
           "2f0bc38c3e9117fea6189a831db687e0af1507edd5a38e296da91fdcad6069ac",
           r"HrEscalationSla", "WorkflowPlatformTotality.every_well_formed_non_terminal_strictly_advances"),
)
MODULES = ("SystemResilienceAndBlastRadius", "EventDrivenLivenessAndFormatPreservation",
           "WorkflowPlatformTotalityAndLifecycle", "ContentPrimitivesAndFeedbackClosure")
CHANNEL = "tools/governance/hr-change-requests/hr-workflow-version-upgrade-channel.json"
PUBLIC = "PUBLIC_SOURCE"
LOCAL = "LOCAL_FULL"
EXPECTED = {
    PUBLIC: frozenset({
        "agent_core_hr_processor_bound", "agent_core_hr_string_correlation",
        "agent_core_readback_capped_backoff", "svc_workflow_outbox_hol_isolation",
        "svc_workflow_terminal_takeover_fence", "svc_workflow_atomic_sla_timer",
        "governance_version_upgrade_channel_cr", "lean_SystemResilienceAndBlastRadius",
        "lean_EventDrivenLivenessAndFormatPreservation", "lean_WorkflowPlatformTotalityAndLifecycle",
        "lean_ContentPrimitivesAndFeedbackClosure",
    })
}
EXPECTED[LOCAL] = EXPECTED[PUBLIC] | {
    "personal_agent_cockpit_external_worker_esc", "personal_agent_cockpit_conservation",
    "ops_newsyslog_jsonl_b_flag",
}


def git(root: Path, *args: str) -> bytes:
    if root is None:
        raise ValueError("source unavailable")
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), *args], stderr=subprocess.DEVNULL,
        env={"PATH": os.environ["PATH"], "GIT_NO_LAZY_FETCH": "1"}, timeout=15)


def revision(root: Path) -> str:
    try:
        top = git(root, "rev-parse", "--show-toplevel").decode().strip()
        if Path(top).resolve() == root.resolve():
            return git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return ""


def blob(root: Path, sha: str, path: str) -> bytes:
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("invalid revision")
    return git(root, "cat-file", "blob", f"{sha}:{path}")


def observe(name, theorem, check):
    try:
        status = "PASS" if check() is True else "FAIL"
    except (OSError, ValueError, http.client.HTTPException, subprocess.SubprocessError):
        status = "UNKNOWN"
    return {"name": name, "theorem": theorem, "status": status, "ok": status == "PASS"}


def match_source(source: Source, data: bytes) -> bool:
    return (hashlib.sha256(data).hexdigest() == source.digest
            and re.search(source.pattern, data.decode("utf-8"), re.MULTILINE | re.DOTALL) is not None)


def public_bytes(repo, sha, path):
    url = f"https://raw.githubusercontent.com/mayf3/{repo}/{sha}/{path}"
    with urllib.request.urlopen(url, timeout=15) as response:
        if response.status != 200 or response.url != url:
            raise ValueError("unexpected public source")
        return response.read(1 << 20)


def source_checks(read):
    for repo, sha, sources in (("dsh-agent-core", CORE, CORE_SOURCES), ("svc-workflow", SVC, SVC_SOURCES)):
        for item in sources:
            yield observe(item.name, item.theorem,
                          lambda: match_source(item, read(repo, sha, item.path)))


def clean_text(data: bytes) -> bool:
    text = re.sub(r"/-.*?-/", "", data.decode("utf-8"), flags=re.DOTALL)
    text = re.sub(r"--[^\n]*", "", text)
    return bool(text.strip()) and not re.search(r"\bsorry\b|^\s*axiom\b", text, flags=re.MULTILINE)


def governance_checks(root, expected_head):
    def read(path):
        if revision(root) != expected_head:
            raise ValueError("governance revision drift")
        return blob(root, expected_head, path)

    def channel():
        data = read(CHANNEL).decode("utf-8")
        return isinstance(json.loads(data), dict) and "version_upgrade" in data

    yield observe("governance_version_upgrade_channel_cr",
                  "WorkflowPlatformTotality.published_upgrade_monotone_succeeds", channel)
    for module in MODULES:
        yield observe(f"lean_{module}", module, lambda: clean_text(read(f"formal/{module}.lean")))


def complete(scope, checks):
    expected = EXPECTED[scope]
    return len(checks) == len(expected) and {row["name"] for row in checks} == expected


def report(scope, head, checks):
    expected = EXPECTED[scope]
    passed = sum(row["status"] == "PASS" and row["ok"] is True for row in checks)
    return {"scope": scope, "ok": complete(scope, checks) and passed == len(expected), "behavior_verified": False,
            "sources": {"governance": head, "core": CORE, "svc": SVC},
            "passed": passed, "total": len(expected), "checks": checks}


def run_public_verification(governance_head):
    checks = [*governance_checks(ROOT, governance_head), *source_checks(public_bytes)]
    return report(PUBLIC, governance_head, checks)


def run_master_verification(adg_root=ROOT, agent_core_root=None, svc_workflow_root=None,
                            personal_agent_root=None, newsyslog_conf=None):
    """Read the pinned public Git objects locally, plus private HEAD and explicit configuration."""
    roots = {"dsh-agent-core": agent_core_root, "svc-workflow": svc_workflow_root}
    head = revision(adg_root)
    checks = [*governance_checks(adg_root, head),
              *source_checks(lambda repo, sha, path: blob(roots[repo], sha, path))]

    private_head = revision(personal_agent_root)

    def cockpit(marker):
        source = blob(personal_agent_root, private_head, "personal_agent/human_cockpit.py")
        return marker in source.decode("utf-8")

    def rotation():
        if newsyslog_conf is None:
            raise ValueError("configuration unavailable")
        found = False
        for line in newsyslog_conf.read_text(encoding="utf-8").splitlines():
            parts = line.partition("#")[0].split()
            if not parts or Path(parts[0]).name != "events.jsonl":
                continue
            found = True
            column = 6 if len(parts) > 1 and ":" in parts[1] else 5
            if len(parts) <= column or not re.fullmatch(r"[A-Za-z]*B[A-Za-z]*", parts[column]):
                return False
        return found

    for name, marker in (("external_worker_esc", "external_worker_visits"), ("conservation", "conservation_holds")):
        checks.append(observe("personal_agent_cockpit_" + name, "WorkflowPlatformTotality.cockpit_conservation_additive",
                              lambda: cockpit(marker)))
    checks.append(observe("ops_newsyslog_jsonl_b_flag",
                          "EventDrivenLiveness.valid_jsonl_rotation_preserves_format", rotation))
    return report(LOCAL, head, checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true", help="only the eleven pinned public observations")
    parser.add_argument("--governance-head")
    for key in ("agent-core-root", "svc-workflow-root", "personal-agent-root", "newsyslog-conf"):
        parser.add_argument("--" + key, type=Path)
    args = parser.parse_args()
    local = (args.agent_core_root, args.svc_workflow_root, args.personal_agent_root, args.newsyslog_conf)
    if args.public:
        if any(local) or not re.fullmatch("[0-9a-f]{40}", args.governance_head or ""):
            parser.error("public checks require only the exact governance commit")
        result = run_public_verification(args.governance_head)
    else:
        if args.governance_head is not None:
            parser.error("--governance-head is only valid for public checks")
        result = run_master_verification(ROOT, *local)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
