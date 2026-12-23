import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "governance"))
import check_token_budget_gate as gate


class TokenBudgetGateTests(unittest.TestCase):
    def test_default_policy_invariants_valid(self):
        self.assertEqual(gate.evaluate_policy_invariants(gate.DEFAULT_POLICY), [])

    def test_priority_reserve_blocks_cron_before_core_starvation(self):
        ok, reason = gate.check_admission(
            gate.DEFAULT_POLICY,
            run_tokens=0,
            agent_day_tokens=0,
            global_day_tokens=49_500_000,
            cron_day_tokens=49_500_000,
            est_tokens=1_000_000,
            agent_id="agt_needs-radar-agent",
            is_cron=True,
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "cron_quota_exceeded_preserving_core_reserve")

        # Interactive/core workflow call is still admitted inside the 30M core reserve!
        ok_core, reason_core = gate.check_admission(
            gate.DEFAULT_POLICY,
            run_tokens=0,
            agent_day_tokens=1_000_000,
            global_day_tokens=49_500_000,
            cron_day_tokens=49_500_000,
            est_tokens=1_000_000,
            agent_id="agt_cto-agent",
            is_cron=False,
        )
        self.assertTrue(ok_core)
        self.assertEqual(reason_core, "ok")

    def test_per_run_and_agent_day_circuit_breakers(self):
        ok_run, reason_run = gate.check_admission(
            gate.DEFAULT_POLICY,
            run_tokens=1_900_000,
            agent_day_tokens=1_900_000,
            global_day_tokens=1_900_000,
            cron_day_tokens=0,
            est_tokens=200_000,
            agent_id="agt_blog-agent",
            is_cron=False,
        )
        self.assertFalse(ok_run)
        self.assertEqual(reason_run, "run_budget_exceeded")

        ok_ag, reason_ag = gate.check_admission(
            gate.DEFAULT_POLICY,
            run_tokens=100_000,
            agent_day_tokens=4_950_000,
            global_day_tokens=10_000_000,
            cron_day_tokens=0,
            est_tokens=100_000,
            agent_id="agt_blog-agent",
            is_cron=False,
        )
        self.assertFalse(ok_ag)
        self.assertEqual(reason_ag, "agent_daily_budget_exceeded")


if __name__ == "__main__":
    unittest.main()
