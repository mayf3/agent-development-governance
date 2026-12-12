"""Controls for the preview's independent oracle and comparison labels."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import replay_consumers as replay


class ReplayTests(unittest.TestCase):
    def test_valid_local_lock_cannot_substitute_another_inventory(self):
        raw = (replay.ROOT / replay.MANIFEST).read_bytes()
        manifest = json.loads(raw)
        lock = dict(version=manifest["version"], source_commit="a" * 40,
                    files=manifest["files"], adoption={"status": "proposed"},
                    distribution_manifest_sha256=hashlib.sha256(raw).hexdigest())
        with tempfile.TemporaryDirectory() as work:
            target = Path(work)
            path = target / replay.LOCK
            path.parent.mkdir()
            path.write_text(json.dumps(lock))
            replay.bind_lock(target, "a" * 40, raw, "proposed")
            lock["files"].pop()
            path.write_text(json.dumps(lock))
            with self.assertRaises(replay.Regression):
                replay.bind_lock(target, "a" * 40, raw, "proposed")

    def test_regression_timeout_and_existing_mode_loss_remain_distinct(self):
        clean = dict(input_tree="same", files=25, mode_changes=[], tool_permissions={})
        lost = dict(clean, mode_changes=["mode change 100755 => 100644 tool"])
        sources = {"baseline": "old", "candidate": "new"}
        for results, expected in (
            ([clean, replay.Regression("rejected")], "candidate_regression"),
            ([clean, subprocess.TimeoutExpired("vendor", 30)], "inconclusive"),
            ([lost, lost], "existing_mode_loss"),
            ([clean, lost], "mode_delta_for_review"),
            ([lost, clean], "mode_loss_fixed"),
        ):
            with self.subTest(expected), tempfile.TemporaryDirectory() as work, \
                    patch.object(replay, "trial", side_effect=results):
                result = replay.compare(Path(work), sources, "empty")
                self.assertEqual(result["classification"], expected)
                if results[1] == lost:
                    self.assertEqual(result["status"], "failed")
                if expected == "mode_loss_fixed":
                    self.assertNotIn("error", result)

    def test_permission_change_invisible_to_git_is_a_failed_comparison(self):
        row = dict(input_tree="same", files=25, mode_changes=[],
                   tool_permissions={"tool.py": {"before": "0644", "after": "0600"}})
        with tempfile.TemporaryDirectory() as work, patch.object(replay, "trial", return_value=row):
            result = replay.compare(Path(work), {"baseline": "old", "candidate": "new"},
                                    "empty")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["classification"], "permission_drift")

    def test_replay_child_receives_only_process_essentials_and_local_git(self):
        with patch.dict(os.environ, REPLAY_PARENT_ONLY="sentinel"):
            output = replay.run(replay.ROOT, sys.executable, "-c",
                                "import os; print('REPLAY_PARENT_ONLY' in os.environ, "
                                "os.getenv('GIT_ALLOW_PROTOCOL'), os.getenv('GIT_TERMINAL_PROMPT'))")
        self.assertEqual(output.strip(), b"False file 0")

    def test_failed_shared_setup_is_not_a_candidate_regression(self):
        sources = {"baseline": "old", "candidate": "new"}
        with tempfile.TemporaryDirectory() as work, \
                patch.object(replay, "setup", side_effect=[{}, replay.Regression("stable setup")]), \
                patch.object(replay, "trial", return_value={}) as trial:
            row = replay.compare(Path(work), sources, "proposed")
        trial.assert_called_once()
        self.assertEqual(row["candidate"]["stage"], "setup")
        self.assertEqual((row["status"], row["classification"]), ("incomplete", "inconclusive"))

    @unittest.skipUnless(os.name == "posix", "POSIX mode observation")
    def test_proposed_sample_exercises_executable_replacement(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work)
            script = target / ".agents/tools/verify_governance.py"
            script.parent.mkdir(parents=True)
            script.write_bytes(b"fixture")
            script.chmod(0o600)
            with patch.object(replay, "prepare") as prepare:
                replay.setup({"baseline": "stable"}, "proposed", target)
                prepare.assert_called_once_with("stable", target)
            self.assertEqual(script.stat().st_mode & 0o777, 0o755)
            self.assertEqual(script.read_bytes(), b"fixture")

    def test_empty_or_duplicate_plan_cannot_be_reported_as_completed(self):
        for cases in ((), replay.SAMPLES[:1] * 2):
            with self.subTest(cases), patch.object(replay, "SAMPLES", cases), \
                    patch.object(replay, "source"):
                report = {"baseline": replay.STABLE, "samples": []}
                result = replay.observe(replay.replay, report)
                self.assertEqual(result["status"], "failed")
                self.assertEqual(report["coverage"]["completed_arms"], 0)

    def test_comparison_summary_alone_cannot_establish_coverage(self):
        completed = {"status": "completed"}
        for missing in ({}, {"candidate": {"status": "skipped"}}, {"candidate": {"status": "timeout"}}):
            rows = [{"baseline": completed, "candidate": completed}, {"baseline": completed, **missing}]
            with self.subTest(missing), patch.object(replay, "source"), \
                    patch.object(replay, "compare", side_effect=rows):
                report = {"baseline": replay.STABLE, "samples": []}
                result = replay.observe(replay.replay, report)
                self.assertEqual(result["status"], "incomplete")
                self.assertEqual(report["coverage"], {"planned_arms": 4, "completed_arms": 3})
