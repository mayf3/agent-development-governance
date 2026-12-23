import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))

import check_e2e_liveness_gate as gate


class TestE2ELivenessGate(unittest.TestCase):
    def test_valid_liveness_caps_pass(self):
        res = gate.check_liveness_config({
            "max_rework": 3,
            "max_owner_bounces": 2,
            "owner_pending_sla_minutes": 240,
        })
        self.assertTrue(res["pass"])
        self.assertEqual(res["violations"], [])

    def test_missing_rework_cap_fails(self):
        res = gate.check_liveness_config({
            "max_rework": None,
            "max_owner_bounces": 2,
            "owner_pending_sla_minutes": 240,
        })
        self.assertFalse(res["pass"])
        self.assertEqual(len(res["violations"]), 1)

    def test_missing_owner_bounce_cap_fails(self):
        res = gate.check_liveness_config({
            "max_rework": 3,
            "max_owner_bounces": 0,
            "owner_pending_sla_minutes": 240,
        })
        self.assertFalse(res["pass"])

    def test_lyapunov_measure_strictly_decreases_on_rework_and_bounce(self):
        b_verify = gate.remaining_machine_budget(
            phase="VERIFY", rework_left=2, owner_bounces_left=2, sla_ticks_left=4
        )
        b_rework = gate.remaining_machine_budget(
            phase="BUILD", rework_left=1, owner_bounces_left=2, sla_ticks_left=4
        )
        b_owner = gate.remaining_machine_budget(
            phase="OWNER_PENDING", rework_left=1, owner_bounces_left=1, sla_ticks_left=4
        )
        b_resumed = gate.remaining_machine_budget(
            phase="BUILD", rework_left=1, owner_bounces_left=1, sla_ticks_left=4
        )
        self.assertLess(b_rework, b_verify)
        self.assertLess(b_owner, b_rework)
        self.assertLess(b_resumed, b_owner)


if __name__ == "__main__":
    unittest.main()
