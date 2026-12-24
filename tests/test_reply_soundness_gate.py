import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))

import check_reply_soundness_gate as gate


class TestReplySoundnessGate(unittest.TestCase):
    def test_20261224_readonly_incident_rejected_and_sanitized(self):
        # Exact reproduction of the 2026-12-24 22:37 router_task read_only failure:
        # User reported latest APK installed and asked next step (DIRECTIVE),
        # assistant promised future validation, claimed SYSTEM ball, and cited stale v1.0.24.
        incident = {
            "capability": "READ_ONLY",
            "intent": "DIRECTIVE",
            "write_witness_id": None,
            "ball_owner": "SYSTEM",
            "ball_witness_id": None,
            "claims_future_action": True,
            "has_escalation": False,
            "latest_verified_ts": 202612242237,
            "cited_fact_ts": 202612201000,
        }
        res = gate.evaluate_reply_soundness(incident)
        self.assertFalse(res["pass"])
        self.assertIn("UNBACKED_FUTURE_ACTION_PROMISE", res["violations"])
        self.assertIn("UNWITNESSED_SYSTEM_BALL_OWNERSHIP", res["violations"])
        self.assertIn("DIRECTIVE_WITHOUT_WITNESS_MUST_ESCALATE", res["violations"])
        self.assertIn("STALE_FACT_CITATION", res["violations"])

        fixed = gate.enforce_safe_reply(incident)
        res_fixed = gate.evaluate_reply_soundness(fixed)
        self.assertTrue(res_fixed["pass"], res_fixed)
        self.assertEqual(fixed["ball_owner"], "USER")
        self.assertFalse(fixed["claims_future_action"])
        self.assertTrue(fixed["has_escalation"])
        self.assertIsNone(fixed["cited_fact_ts"])

    def test_readonly_query_without_escalation_passes(self):
        res = gate.evaluate_reply_soundness({
            "capability": "READ_ONLY",
            "intent": "QUERY",
            "write_witness_id": None,
            "ball_owner": "USER",
            "claims_future_action": False,
            "has_escalation": False,
            "latest_verified_ts": 100,
            "cited_fact_ts": 100,
        })
        self.assertTrue(res["pass"], res)

    def test_readonly_directive_with_escalation_passes(self):
        res = gate.evaluate_reply_soundness({
            "capability": "READ_ONLY",
            "intent": "DIRECTIVE",
            "write_witness_id": None,
            "ball_owner": "USER",
            "claims_future_action": False,
            "has_escalation": True,
            "latest_verified_ts": 200,
            "cited_fact_ts": None,
        })
        self.assertTrue(res["pass"], res)

    def test_readonly_forged_witness_rejected(self):
        res = gate.evaluate_reply_soundness({
            "capability": "READ_ONLY",
            "intent": "DIRECTIVE",
            "write_witness_id": "wf-fake-1",
            "ball_owner": "SYSTEM",
            "ball_witness_id": "wf-fake-1",
            "claims_future_action": True,
            "has_escalation": False,
        })
        self.assertFalse(res["pass"])
        self.assertIn("READ_ONLY_CANNOT_HOLD_WRITE_WITNESS", res["violations"])

    def test_dispatch_with_real_witness_passes(self):
        res = gate.evaluate_reply_soundness({
            "capability": "DISPATCH",
            "intent": "DIRECTIVE",
            "write_witness_id": "wf-inst-42",
            "ball_owner": "SYSTEM",
            "ball_witness_id": "wf-inst-42",
            "claims_future_action": True,
            "has_escalation": False,
            "latest_verified_ts": 500,
            "cited_fact_ts": 500,
        })
        self.assertTrue(res["pass"], res)

    def test_dispatch_with_mismatched_ball_witness_rejected(self):
        res = gate.evaluate_reply_soundness({
            "capability": "DISPATCH",
            "intent": "DIRECTIVE",
            "write_witness_id": "wf-inst-42",
            "ball_owner": "SYSTEM",
            "ball_witness_id": "wf-inst-99",
            "claims_future_action": True,
            "has_escalation": False,
        })
        self.assertFalse(res["pass"])
        self.assertIn("UNWITNESSED_SYSTEM_BALL_OWNERSHIP", res["violations"])

    def test_stale_fact_rejected_even_on_dispatch(self):
        res = gate.evaluate_reply_soundness({
            "capability": "DISPATCH",
            "intent": "DIRECTIVE",
            "write_witness_id": "wf-inst-42",
            "ball_owner": "SYSTEM",
            "ball_witness_id": "wf-inst-42",
            "claims_future_action": True,
            "latest_verified_ts": 500,
            "cited_fact_ts": 499,
        })
        self.assertFalse(res["pass"])
        self.assertIn("STALE_FACT_CITATION", res["violations"])


if __name__ == "__main__":
    unittest.main()
