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
from unittest.mock import Mock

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
DIGEST = "sha256:" + "4" * 64
PR_REPOSITORY = "fixture/agent-development-governance"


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
            "required_base": self.base,
            "candidate_head": self.head,
            "pr_id": "PR-40",
            "gate_checks_required": ["ci", "review"],
            "gate_checks_candidate": ["review", "ci", "docs"],
            "delivered_artifact_digest": DIGEST,
            "tested_artifact_digest": DIGEST,
            "tested_head": self.head,
            "claimed_chain": [self.head, self.base],
        }
        ev.update(overrides)
        return ev

    def query_pr(self, repo, pr_id):
        self.assertEqual((repo, pr_id), (PR_REPOSITORY, "40"))
        return {"headRefOid": self.head, "state": "OPEN"}

    def evaluate(self, ev, authority=None, **overrides):
        kwargs = {
            "authoritative_remote": self.bare,
            "target_ref": "refs/heads/dev",
            "pr_repository": PR_REPOSITORY,
            "query_pr": self.query_pr,
        }
        kwargs.update(overrides)
        return ad.evaluate(ev, authority or self.bare, **kwargs)

    def run_delivery_cli(self, evidence, **coordinate_overrides):
        ev_path = Path(self.tmp.name) / "ev.json"
        ev_path.write_text(json.dumps(evidence), encoding="utf-8")
        gh_stub = Path(self.tmp.name) / "gh"
        gh_stub.write_text(
            "#!/usr/bin/env python3\n"
            "import argparse\n"
            "import sys\n"
            "assert sys.argv[1:3] == ['pr', 'view'], sys.argv\n"
            "parser = argparse.ArgumentParser()\n"
            "parser.add_argument('number')\n"
            "parser.add_argument('--repo', required=True)\n"
            "parser.add_argument('--json', required=True)\n"
            "args = parser.parse_args(sys.argv[3:])\n"
            f"assert (args.number, args.repo) == ('40', {PR_REPOSITORY!r}), args\n"
            "assert set(args.json.split(',')) >= {'headRefOid', 'state'}, args\n"
            f"print({json.dumps({'headRefOid': self.head, 'state': 'OPEN'})!r})\n",
            encoding="utf-8",
        )
        gh_stub.chmod(0o700)
        coordinates = {"authoritative_remote": self.bare, "target_ref": "refs/heads/dev"}
        coordinates.update(coordinate_overrides)
        args = [sys.executable, os.path.join(_HERE, "..", "tools", "validate_anchored_delivery.py"),
                "--evidence-file", ev_path, "--authority", self.bare,
                "--pr-repository", PR_REPOSITORY]
        for name, value in coordinates.items():
            if value is not None:
                args.extend(("--" + name.replace("_", "-"), value))
        return subprocess.run(
            args,
            env={**os.environ, "PATH": self.tmp.name + os.pathsep + os.environ["PATH"]},
            capture_output=True, text=True)

    def assert_rejected_by(self, verdict, gate, reason_code):
        self.assertFalse(verdict["can_advance"])
        self.assertEqual([g["reason_code"] for g in verdict["gates"]
                          if g["gate"] == gate and not g["ok"]], [reason_code])


class SixGateHappyPath(AnchoredDeliveryGitFixture):
    def test_fork_with_full_match_advances(self):
        v = self.evaluate(self.evidence(observed_remote_head=self.base, pr_head=self.base))
        self.assertTrue(v["can_advance"])
        self.assertEqual(v["verdict"], "CAN_ADVANCE")
        self.assertEqual([g["reason_code"] for g in v["gates"]],
                         ["ANCESTOR_OK", "REMOTE_HEAD_OK", "PR_OK",
                          "GATE_POLICY_OK", "TESTED_HEAD_OK", "DIGEST_OK"])
        self.assertTrue(v["claimed_chain_ignored"])

    def test_cli_end_to_end_accepts(self):
        out = self.run_delivery_cli(self.evidence())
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
        ev = self.evidence(candidate_head=stray, tested_head=stray,
                           claimed_chain=[stray, self.base])
        v = self.evaluate(ev, target_ref="refs/heads/old-snapshot",
                          query_pr=Mock(return_value={"headRefOid": stray, "state": "OPEN"}))
        self.assert_rejected_by(v, "ANCESTOR", "ANCESTOR_MISSING")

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
                                  tested_head=stray,
                                  claimed_chain=[self.head, self.base])
        v2 = self.evaluate(ev_forged, target_ref="refs/heads/forged",
                           query_pr=Mock(return_value={"headRefOid": stray, "state": "OPEN"}))
        self.assert_rejected_by(v2, "ANCESTOR", "ANCESTOR_MISSING")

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
        ev = self.evidence(candidate_head=local_head,
                           observed_remote_head=local_head,
                           tested_head=local_head)
        v = self.evaluate(ev, authority=os.path.join(local_work, ".git"),
                          query_pr=Mock(return_value={"headRefOid": local_head, "state": "OPEN"}))
        self.assertTrue(v["gates"][0]["ok"])
        self.assert_rejected_by(v, "REMOTE_HEAD_BINDING", "REMOTE_HEAD_MISMATCH")

    def test_pushed_new_commit_invalidates_old_receipt(self):
        old_head = self.head
        git(self.work, "checkout", "-q", "dev")
        Path(os.path.join(self.work, "more.txt")).write_text("more")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-m", "new head")
        git(self.work, "push", "--quiet", "origin", "dev")
        new_head = git(self.work, "rev-parse", "dev")
        ev = self.evidence(candidate_head=new_head, tested_head=old_head)
        v = self.evaluate(ev, query_pr=Mock(return_value={"headRefOid": new_head, "state": "OPEN"}))
        self.assert_rejected_by(v, "TESTED_HEAD_BINDING", "TESTED_HEAD_MISMATCH")


class AuthorityBindingTests(AnchoredDeliveryGitFixture):
    def test_python_api_rejects_invalid_remote_or_ref(self):
        for coordinate in ("authoritative_remote", "target_ref"):
            for value in (None, "", " \t", 42, False):
                with self.subTest(coordinate=coordinate, value=value):
                    query = Mock(return_value=self.head)
                    verdict = self.evaluate(
                        self.evidence(observed_remote_head=self.head),
                        query_remote_head=query, **{coordinate: value},
                    )
                    self.assertEqual(verdict["verdict"], "ADVANCE_REJECTED")
                    self.assert_rejected_by(verdict, "REMOTE_HEAD_BINDING", "REMOTE_AUTHORITY_UNAVAILABLE")
                    query.assert_not_called()

    def test_python_api_rejects_omitted_remote_and_ref(self):
        query = Mock(return_value=self.head)
        verdict = ad.evaluate(
            self.evidence(observed_remote_head=self.head), self.bare,
            pr_repository=PR_REPOSITORY, query_pr=self.query_pr, query_remote_head=query,
        )
        self.assertEqual(verdict["verdict"], "ADVANCE_REJECTED")
        self.assert_rejected_by(verdict, "REMOTE_HEAD_BINDING", "REMOTE_AUTHORITY_UNAVAILABLE")
        query.assert_not_called()

    def test_cli_rejects_omitted_authoritative_remote(self):
        out = self.run_delivery_cli(self.evidence(observed_remote_head=self.head), authoritative_remote=None)
        self.assertEqual(out.returncode, 1, out.stderr + out.stdout)
        verdict = json.loads(out.stdout)
        self.assertEqual(verdict["verdict"], "ADVANCE_REJECTED")
        self.assert_rejected_by(verdict, "REMOTE_HEAD_BINDING", "REMOTE_AUTHORITY_UNAVAILABLE")

    def test_cli_rejects_omitted_target_ref(self):
        out = self.run_delivery_cli(self.evidence(observed_remote_head=self.head), target_ref=None)
        self.assertEqual(out.returncode, 1, out.stderr + out.stdout)
        verdict = json.loads(out.stdout)
        self.assertEqual(verdict["verdict"], "ADVANCE_REJECTED")
        self.assert_rejected_by(verdict, "REMOTE_HEAD_BINDING", "REMOTE_AUTHORITY_UNAVAILABLE")

    def test_cli_rejects_blank_remote_or_ref(self):
        for coordinate in ("authoritative_remote", "target_ref"):
            for value in ("", " \t"):
                with self.subTest(coordinate=coordinate, value=value):
                    out = self.run_delivery_cli(
                        self.evidence(observed_remote_head=self.head), **{coordinate: value},
                    )
                    self.assertEqual(out.returncode, 1, out.stderr + out.stdout)
                    verdict = json.loads(out.stdout)
                    self.assertEqual(verdict["verdict"], "ADVANCE_REJECTED")
                    self.assert_rejected_by(verdict, "REMOTE_HEAD_BINDING", "REMOTE_AUTHORITY_UNAVAILABLE")

    def test_missing_remote_ref_rejected(self):
        verdict = self.evaluate(self.evidence(observed_remote_head=self.head),
                                target_ref="refs/heads/missing")
        self.assert_rejected_by(verdict, "REMOTE_HEAD_BINDING", "REMOTE_REF_MISSING")

    def test_remote_ref_suffix_is_not_an_exact_match(self):
        git(self.bare, "update-ref", "refs/heads/nested/refs/heads/missing", self.head)
        verdict = self.evaluate(self.evidence(observed_remote_head=self.head),
                                target_ref="refs/heads/missing")
        self.assert_rejected_by(verdict, "REMOTE_HEAD_BINDING", "REMOTE_REF_MISSING")

    def test_unavailable_remote_rejected(self):
        query = Mock(side_effect=OSError("remote unreachable"))
        verdict = self.evaluate(self.evidence(observed_remote_head=self.head), query_remote_head=query)
        self.assert_rejected_by(verdict, "REMOTE_HEAD_BINDING", "REMOTE_AUTHORITY_UNAVAILABLE")
        query.assert_called_once_with(self.bare, "refs/heads/dev")

    def test_pr_head_mismatch_rejected_despite_matching_evidence(self):
        query = Mock(return_value={"headRefOid": self.base, "state": "OPEN"})
        verdict = self.evaluate(self.evidence(pr_head=self.head), query_pr=query)
        self.assert_rejected_by(verdict, "PR_PRESENCE", "PR_HEAD_MISMATCH")
        query.assert_called_once_with(PR_REPOSITORY, "40")

    def test_closed_pr_rejected(self):
        for state in ("CLOSED", "MERGED"):
            with self.subTest(state=state):
                query = Mock(return_value={"headRefOid": self.head, "state": state})
                verdict = self.evaluate(self.evidence(), query_pr=query)
                self.assert_rejected_by(verdict, "PR_PRESENCE", "PR_STATE_INVALID")

    def test_missing_pr_rejected(self):
        verdict = self.evaluate(self.evidence(), query_pr=Mock(return_value=None))
        self.assert_rejected_by(verdict, "PR_PRESENCE", "PR_MISSING")

    def test_unavailable_pr_authority_rejected(self):
        query = Mock(side_effect=OSError("PR authority unreachable"))
        verdict = self.evaluate(self.evidence(pr_head=self.head), query_pr=query)
        self.assert_rejected_by(verdict, "PR_PRESENCE", "PR_AUTHORITY_UNAVAILABLE")


class DigestBindingTests(AnchoredDeliveryGitFixture):
    def test_missing_digest_rejected(self):
        for field in ("delivered_artifact_digest", "tested_artifact_digest"):
            with self.subTest(field=field):
                evidence = self.evidence()
                del evidence[field]
                self.assert_rejected_by(self.evaluate(evidence), "DIGEST_BINDING", "DIGEST_MISSING")

    def test_equal_empty_digests_rejected(self):
        for value in (None, "", " "):
            with self.subTest(value=value):
                verdict = self.evaluate(self.evidence(delivered_artifact_digest=value,
                                                      tested_artifact_digest=value))
                self.assert_rejected_by(verdict, "DIGEST_BINDING", "DIGEST_MISSING")

    def test_equal_nonstring_digests_rejected(self):
        verdict = self.evaluate(self.evidence(delivered_artifact_digest=42, tested_artifact_digest=42))
        self.assert_rejected_by(verdict, "DIGEST_BINDING", "INVALID_EVIDENCE_TYPE")

    def test_distinct_digests_rejected(self):
        verdict = self.evaluate(self.evidence(tested_artifact_digest="sha256:" + "8" * 64))
        self.assert_rejected_by(verdict, "DIGEST_BINDING", "DIGEST_MISMATCH")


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
        v = ad.evaluate_deployment({"git_merged": True, "deployed": False})
        self.assertTrue(v["valid"])
        self.assertEqual(v["evidence_type"], "GIT_MERGED")
        self.assertIsNone(v["product_accepted"])

    def test_deployed_record_type(self):
        v = ad.evaluate_deployment({"git_merged": True, "deployed": True,
                                    "deployed_digest": DIGEST})
        self.assertTrue(v["valid"])
        self.assertEqual(v["evidence_type"], "DEPLOYED")
        self.assertEqual(v["deployed_digest"], DIGEST)
        self.assertIsNone(v["product_accepted"])

    def test_legacy_merge_field_supported(self):
        v = ad.evaluate_deployment({"pr_merged": True})
        self.assertTrue(v["valid"])
        self.assertEqual(v["evidence_type"], "GIT_MERGED")

    def test_explicit_product_acceptance_reported(self):
        for accepted, expected in ((True, True), (False, None)):
            with self.subTest(accepted=accepted):
                v = ad.evaluate_deployment({"git_merged": True, "deployed": True,
                                            "product_accepted": accepted})
                self.assertTrue(v["valid"])
                self.assertIs(v["product_accepted"], expected)

    def test_nonboolean_deployment_evidence_rejected(self):
        for flag in ("git_merged", "pr_merged", "deployed", "product_accepted"):
            for value in ("false", 1, None):
                with self.subTest(flag=flag, value=value):
                    v = ad.evaluate_deployment({flag: value})
                    self.assertFalse(v["valid"])
                    self.assertEqual(v["reason_code"], "INVALID_EVIDENCE_TYPE")
                    self.assertEqual(v["evidence_type"], "NONE")
                    self.assertIsNone(v["product_accepted"])


if __name__ == "__main__":
    unittest.main()
