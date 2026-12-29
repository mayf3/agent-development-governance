import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools" / "governance"))
import simulate_workflow_chaos as sim
import verify_all_platform_invariants as master


class TestWorkflowPlatformTotality(unittest.TestCase):
    def test_chaos_simulation_1000_seeds_zero_violations(self):
        report = sim.run_simulation(num_seeds=1000)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["seeds_tested"], 1000)
        self.assertEqual(report["failed_count"], 0)

    def test_chaos_simulator_catches_every_injected_regression(self):
        fault_flags = [
            "has_hr_processor",
            "string_correlation",
            "outbox_quarantine_dead_letter",
            "terminal_takeover_fence",
            "atomic_sla_timer",
            "newsyslog_b_flag",
            "version_upgrade_channel",
            "graceful_drain",
            "fallback_poll_enabled",
        ]
        for flag in fault_flags:
            cfg = sim.SimConfig()
            setattr(cfg, flag, False)
            report = sim.run_simulation(num_seeds=50, cfg=cfg)
            self.assertFalse(report["ok"], f"simulator failed to catch regression when {flag}=False")
            self.assertGreaterEqual(report["failed_count"], 1)

    def test_public_inventory_uses_the_exact_files(self):
        self.assertEqual(len(master.EXPECTED[master.PUBLIC]), 11)
        self.assertEqual(len(master.EXPECTED[master.LOCAL]), 14)
        self.assertEqual(master.CORE, "aa0301bc380495c68b3c86296868ab4339ef018c")
        self.assertEqual(master.SVC, "8ea624a9d1f12904a3350328f43fbe937b7002b8")
        self.assertEqual([s.path for s in master.SVC_SOURCES], [
            "src/store/postgres/outbox.rs",
            "src/store/postgres/responsibility_worker.rs",
            "src/store/postgres/workflow_instance_repository/execution_escalation.rs",
        ])

    def test_local_checks_fail_closed_without_external_evidence(self):
        report = master.run_master_verification()
        self.assertEqual(report["scope"], master.LOCAL)
        self.assertFalse(report["ok"])
        self.assertFalse(report["behavior_verified"])
        self.assertEqual((report["passed"], report["total"]), (5, 14))
        self.assertEqual(sum(c["status"] == "UNKNOWN" for c in report["checks"]), 9)
        self.assertTrue(master.complete(master.LOCAL, report["checks"]))
        public = [c for c in report["checks"] if c["name"] in master.EXPECTED[master.PUBLIC]]
        self.assertTrue(master.complete(master.PUBLIC, public))
        self.assertFalse(master.report(master.PUBLIC, master.revision(master.ROOT), public)["ok"])
        self.assertFalse(master.complete(master.PUBLIC, public[:-1]))
        self.assertFalse(master.complete(master.PUBLIC, public[:-1] + public[:1]))
        self.assertFalse(master.complete(master.PUBLIC, public[:-1] + report["checks"][-1:]))
        self.assertFalse(master.complete(master.PUBLIC, report["checks"]))

    def test_wrong_governance_revision_cannot_pass(self):
        checks = list(master.governance_checks(master.ROOT, "0" * 40))
        self.assertEqual([c["status"] for c in checks], ["UNKNOWN"] * 5)


if __name__ == "__main__":
    unittest.main()
