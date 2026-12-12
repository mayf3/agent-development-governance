"""Exercise the CLI against Git objects and the live path with isolated readbacks."""
import argparse
import contextlib
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import check_integration as check


class IntegrationSnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture@example.org")
        (self.root / "distribution").mkdir()
        (self.root / ".agents").mkdir()
        (self.root / "VERSION").write_text("1\n")
        (self.root / ".agents/doc").write_bytes(b"data")
        manifest = {"$schema": "urn:mayf3:agent-development-governance:distribution-manifest:v0",
                    "schema_version": 1, "distribution": "development-governance-v0",
                    "version": "1", "files": [{"path": ".agents/doc",
                    "sha256": hashlib.sha256(b"data").hexdigest(), "size": 4}]}
        (self.root / "distribution/manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        self.base = self.commit()
        (self.root / "feature").write_text("feature")
        self.head = self.commit(self.base)
        self.merge = self.commit(self.base, self.head)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def commit(self, *parents):
        self.git("add", "-A")
        args = [arg for parent in parents for arg in ("-p", parent)]
        return self.git("commit-tree", self.git("write-tree"), "-m", "fixture", *args)

    def cli(self, integration, expected=1):
        run = subprocess.run([sys.executable, check.__file__, "--candidate", self.head,
                              "--base", self.base, "--integration", integration],
                             cwd=self.root, capture_output=True, text=True, timeout=20)
        self.assertEqual(run.returncode, expected, run.stderr + run.stdout)
        return json.loads(run.stdout)["checks"]

    def test_distinct_commits_with_same_tree_require_ordered_parents_and_real_merge(self):
        checks = self.cli(self.merge, expected=0)
        self.assertEqual(checks["m5"]["status"], "disabled")
        reverse = self.cli(self.commit(self.head, self.base))
        self.assertEqual(reverse["merge"]["status"], "failed")
        (self.root / "extra").write_text("unexpected")
        wrong = self.cli(self.commit(self.base, self.head))
        self.assertEqual(wrong["integration_manifest"]["status"], "passed")
        self.assertNotEqual(wrong["merge"]["tree"], wrong["merge"]["expected_tree"])

    def test_identical_blobs_do_not_determine_executability(self):
        # The candidate alone adds feature. The base independently changes
        # the mode of the listed file. A later base restores the original mode.
        (self.root / "feature").unlink()
        self.git("add", "-A")
        self.git("update-index", "--chmod=+x", ".agents/doc")
        base = self.git("commit-tree", self.git("write-tree"), "-m", "mode", "-p", self.base)
        for drift in (True, False):
            tree = self.git("merge-tree", "--write-tree", base, self.head)
            merge = self.git("commit-tree", tree, "-m", "merged", "-p", base, "-p", self.head)
            args = argparse.Namespace(base=base, candidate=self.head, integration=merge, pr=None)
            with contextlib.chdir(self.root):
                result = check.snapshot(args)
            self.assertTrue(result["snapshot_ok"])
            self.assertTrue(result["same_distribution"])
            self.assertEqual(result["listed_mode_changes"], {
                ".agents/doc": {"candidate": "100644", "integration": "100755"}
            } if drift else {})
            self.assertEqual(result["checks"]["merge_ref"]["status"], "disabled")
            base = self.git("commit-tree", self.git("rev-parse", self.base + "^{tree}"),
                            "-m", "restore", "-p", base)

    def test_added_removed_and_mixed_modes(self):
        self.assertEqual(check.mode_changes({"same": "100644", "old": "100755"},
                                           {"same": "100644", "new": "100644"}), {
            "old": {"candidate": "100755", "integration": None},
            "new": {"candidate": None, "integration": "100644"},
        })
        self.assertIsNone(check.mode_changes(None, {"x": "100644"}))

    def test_lost_executable_bit_even_if_manifest_still_matches(self):
        self.git("update-index", "--chmod=+x", ".agents/doc")
        script = self.git("commit-tree", self.git("write-tree"), "-m", "script", "-p", self.head)
        # Advance candidate without touching the mode. The other parent drops it.
        self.git("update-index", "--chmod=-x", ".agents/doc")
        base = self.git("commit-tree", self.git("write-tree"), "-m", "loss", "-p", script)
        head = self.git("commit-tree", self.git("rev-parse", script + "^{tree}"),
                        "-m", "reviewed", "-p", script)
        merge = self.git("commit-tree", self.git("merge-tree", "--write-tree", base, head),
                         "-m", "merged", "-p", base, "-p", head)
        args = argparse.Namespace(base=base, candidate=head, integration=merge, pr=None)
        with contextlib.chdir(self.root):
            result = check.snapshot(args)
        self.assertTrue(result["snapshot_ok"])
        self.assertTrue(result["same_distribution"])
        self.assertEqual(result["listed_mode_changes"], {
            ".agents/doc": {"candidate": "100755", "integration": "100644"}
        })

    def test_missing_evidence_cannot_mean_no_mode_changes(self):
        args = argparse.Namespace(base=self.base, candidate=self.head, integration="0" * 40, pr=None)
        with contextlib.chdir(self.root):
            report = check.snapshot(args)
        self.assertFalse(report["snapshot_ok"])
        self.assertIsNone(report["same_distribution"])
        self.assertIsNone(report["listed_mode_changes"])

    def test_stale_manifest_and_missing_blob_cannot_certify_merge(self):
        doc = self.root / ".agents/doc"
        doc.write_bytes(b"edit")
        for change in ("edit", "missing"):
            if change == "missing":
                doc.unlink()
            self.head = self.commit(self.base)
            checks = self.cli(self.commit(self.base, self.head))
            self.assertEqual(checks["merge"]["status"], "passed")
            for name in ("candidate_manifest", "integration_manifest"):
                self.assertEqual(checks[name]["status"], "failed")

    def test_current_pair_required_even_when_candidate_m5_passes(self):
        # Main changed its distribution after the fork. H and M are both valid
        # but only H can be M5's tested_head and source of its tested digest.
        feature = self.root / "feature"
        feature.unlink()
        (self.root / "VERSION").write_text("2\n")
        manifest = self.root / "distribution/manifest.json"
        manifest.write_text(manifest.read_text().replace('"version": "1"', '"version": "2"'))
        tip = self.commit(self.base)
        feature.write_text("feature")
        merge = self.commit(tip, self.head)
        args = argparse.Namespace(base=tip, required_base=self.base, candidate=self.head,
                                  integration=merge, pr="17", branch="refs/heads/dev")
        refs = {args.branch: self.head, "refs/heads/main": tip, "refs/pull/17/merge": merge}
        pr = {"headRefOid": self.head, "state": "OPEN"}
        with contextlib.chdir(self.root), patch.object(check.m5, "lookup_pull_request", return_value=pr), \
                patch.object(check.m5, "lookup_remote_head", side_effect=lambda url, ref: refs[ref]):
            for key, stale in (("refs/heads/main", self.head), ("refs/pull/17/merge", None)):
                with patch.dict(refs, {key: stale}):
                    report = check.snapshot(args)
                    self.assertTrue(report["checks"]["m5"]["can_advance"])
                    self.assertFalse(report["snapshot_ok"])
            recovered = check.snapshot(args)
            self.assertTrue(recovered["snapshot_ok"], recovered)
            self.assertFalse(recovered["same_distribution"])
            self.assertEqual(recovered["checks"]["m5"]["tested_head"], self.head)
            with patch.object(check.m5, "lookup_remote_head", side_effect=subprocess.TimeoutExpired("git", 1)):
                report = check.snapshot(args)
                self.assertFalse(report["snapshot_ok"])
                self.assertEqual(report["checks"]["main_ref"]["status"], "timeout")
