#!/usr/bin/env python3
"""Tests for the M5-C anchored-delivery provenance verifier.

Builds real isolated git fixtures (bare remote + work clone) per test and
exercises the six CanAdvance gates end-to-end through the module entry
point and the CLI, mirroring mayf3/primitives@8e608dc6
AgentWorkflow.M5AnchoredDelivery.lean.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "validate_anchored_delivery",
    os.path.join(_HERE, "..", "tools", "validate_anchored_delivery.py"))
ad = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ad)

GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
}


def git(cwd: str, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV,
                         capture_output=True, text=True)
    if out.returncode:
        raise AssertionError(f"git {args} failed: {out.stderr}")
    return out.stdout.strip()


class AnchoredDeliveryGitFixture(unittest.TestCase):
    """Base commit on main + feature head pushed to a bare remote."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        self.bare = os.path.join(root, "remote.git")
        git(root, "init", "--bare", "--initial-branch=main", self.bare)
        self.work = os.path.join(root, "work")
        git(root, "clone", "--quiet", self.bare, self.work)
        git(self.work, "config", "user.email", "t@example.com")
        git(self.work, "config", "user.name", "t")
        Path(os.path.join(self.work, "base.txt")).write_text("base")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-m", "base")
        git(self.work, "push", "--quiet", "origin", "main")
        self.base = git(self.work, "rev-parse", "main")
        git(self.work, "checkout", "-q", "-b", "dev")
        Path(os.path.join(self.work, "feat.txt")).write_text("feat")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-m", "feat head")
        git(self.work, "push", "--quiet", "origin", "dev")
        self.head = git(self.work, "rev-parse", "dev")

    def evidence(self, **overrides):
        ev = {
            "repo": "agent-development-governance",
            "required_base": self.base,
            "candidate_head": self.head,
            "observed_remote_head": self.head,
            "pr_id": "PR-40",
            "gate_checks_required": ["ci", "review"],
            "gate_checks_candidate": ["review", "ci", "docs"],
            "artifact_digest": "42",
            "test_receipt_digest": "42",
            "tested_head": self.head,
            "claimed_chain": [self.head, self.base],
        }
        ev.update(overrides)
        return ev

    def evaluate(self, ev):
        return ad.evaluate(ev, self.bare)


class SixGateHappyPath(AnchoredDeliveryGitFixture):
    def test_fork_with_full_match_advances(self):
        v = self.evaluate(self.evidence())
        self.assertTrue(v["can_advance"])
        self.assertEqual(v["verdict"], "CAN_ADVANCE")
        self.assertEqual([g["reason_code"] for g in v["gates"]],
                         ["ANCESTOR_OK", "REMOTE_HEAD_OK", "PR_OK",
                          "GATE_POLICY_OK", "TESTED_HEAD_OK", "DIGEST_OK"])
        self.assertTrue(v["claimed_chain_ignored"])

    def test_cli_end_to_end_accepts(self):
        ev = self.evidence()
        ev_path = os.path.join(self.tmp.name, "ev.json")
        with open(ev_path, "w", encoding="utf-8") as fh:
            json.dump(ev, fh)
        out = subprocess.run(
            [sys.executable, os.path.join(_HERE, "..", "tools",
                                          "validate_anchored_delivery.py"),
             "--evidence-file", ev_path, "--authority", self.bare],
            capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        verdict = json.loads(out.stdout)
        self.assertEqual(verdict["verdict"], "CAN_ADVANCE")


class AntiFalseGreenRejections(AnchoredDeliveryGitFixture):
    def _push_unrelated_head(self, branch: str) -> str:
        """Push a head that exists in the authority but is NOT a descendant
        of the frozen base (an unrelated root history)."""
        work = os.path.join(self.tmp.name, "stray-" + branch)
        git(self.tmp.name, "init", "--initial-branch=" + branch, work)
        git(work, "config", "user.email", "t@example.com")
        git(work, "config", "user.name", "t")
        Path(os.path.join(work, "old.txt")).write_text("old snapshot")
        git(work, "add", "-A")
        git(work, "commit", "-m", "old snapshot head")
        git(work, "remote", "add", "origin", self.bare)
        git(work, "push", "--quiet", "origin", branch)
        return git(work, "rev-parse", branch)

    def test_old_snapshot_without_frozen_base_rejected(self):
        stray = self._push_unrelated_head("old-snapshot")
        ev = self.evidence(candidate_head=stray, observed_remote_head=stray,
                           tested_head=stray,
                           claimed_chain=[stray, self.base])
        v = self.evaluate(ev)
        self.assertFalse(v["can_advance"])
        self.assertEqual(v["gates"][0]["reason_code"], "ANCESTOR_MISSING")

    def test_forged_claimed_chain_ignored(self):
        # positive control: real ancestry advances even though we promise the
        # verifier will ignore claimed chains
        ev = self.evidence(claimed_chain=[self.head, self.base])
        v = self.evaluate(ev)
        self.assertTrue(v["can_advance"])
        self.assertTrue(v["claimed_chain_ignored"])
        # forged chain: candidate exists in the authority but claims a chain
        # back to the frozen base; the DAG refutes it
        stray = self._push_unrelated_head("forged")
        ev_forged = self.evidence(candidate_head=stray,
                                  observed_remote_head=stray,
                                  tested_head=stray,
                                  claimed_chain=[self.head, self.base])
        v2 = self.evaluate(ev_forged)
        self.assertFalse(v2["can_advance"])
        self.assertEqual(v2["gates"][0]["reason_code"], "ANCESTOR_MISSING")

    def test_unpushed_local_commit_rejected(self):
        local_work = os.path.join(self.tmp.name, "local")
        git(self.tmp.name, "clone", "--quiet", self.bare, local_work)
        git(local_work, "config", "user.email", "t@example.com")
        git(local_work, "config", "user.name", "t")
        git(local_work, "checkout", "-q", "-b", "dev")
        Path(os.path.join(local_work, "feat.txt")).write_text("feat")
        git(local_work, "add", "-A")
        git(local_work, "commit", "-m", "local only")
        local_head = git(local_work, "rev-parse", "dev")
        remote_main = git(local_work, "rev-parse", "origin/main")
        ev = self.evidence(candidate_head=local_head,
                           observed_remote_head=remote_main,
                           tested_head=local_head)
        v = self.evaluate(ev)
        self.assertFalse(v["can_advance"])
        reasons = {g["gate"]: g["reason_code"] for g in v["gates"]}
        self.assertEqual(reasons["REMOTE_HEAD_BINDING"], "REMOTE_HEAD_MISMATCH")

    def test_pushed_new_commit_invalidates_old_receipt(self):
        old_head = self.head
        git(self.work, "checkout", "-q", "dev")
        Path(os.path.join(self.work, "more.txt")).write_text("more")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-m", "new head")
        new_head = git(self.work, "rev-parse", "dev")
        ev = self.evidence(candidate_head=new_head, observed_remote_head=new_head,
                           tested_head=old_head)
        v = self.evaluate(ev)
        self.assertFalse(v["can_advance"])
        reasons = {g["gate"]: g["reason_code"] for g in v["gates"]}
        self.assertEqual(reasons["TESTED_HEAD_BINDING"], "TESTED_HEAD_MISMATCH")


class GatePolicyAdmissionTests(AnchoredDeliveryGitFixture):
    def test_weaker_checks_rejected_despite_higher_version(self):
        ev = self.evidence(
            gate_checks_required=["ci", "security"],
            gate_checks_candidate=["ci"],
            policy_version_required=2, policy_version_candidate=9)
        v = self.evaluate(ev)
        self.assertFalse(v["can_advance"])
        gate = next(g for g in v["gates"]
                    if g["gate"] == "GATE_POLICY_ADMISSION")
        self.assertEqual(gate["reason_code"], "GATE_POLICY_NOT_ADMITTED")
        self.assertEqual(gate["detail"]["relation"], "set_containment")

    def test_stronger_checks_admitted(self):
        ev = self.evidence(
            gate_checks_required=["ci", "review"],
            gate_checks_candidate=["review", "ci", "docs"],
            policy_version_required=2, policy_version_candidate=3)
        v = self.evaluate(ev)
        self.assertTrue(v["can_advance"])


class MergedNotDeployedTests(unittest.TestCase):
    def test_merged_alone_is_not_deployed(self):
        v = ad.evaluate_deployment({"pr_merged": True, "deployed": False})
        self.assertEqual(v["evidence_type"], "GIT_MERGED")
        self.assertIsNone(v["product_accepted"])

    def test_deployed_record_type(self):
        v = ad.evaluate_deployment({"pr_merged": True, "deployed": True,
                                    "deployed_digest": "42"})
        self.assertEqual(v["evidence_type"], "DEPLOYED")
        self.assertEqual(v["deployed_digest"], "42")


if __name__ == "__main__":
    unittest.main()
