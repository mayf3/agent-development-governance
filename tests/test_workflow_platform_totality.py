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

    def test_master_cross_repo_invariants_all_pass(self):
        report = master.run_master_verification()
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["passed"], report["total"])


if __name__ == "__main__":
    unittest.main()
