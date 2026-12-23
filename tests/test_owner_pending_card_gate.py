import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))

import check_owner_pending_card_gate as gate


class TestOwnerPendingCardGate(unittest.TestCase):
    def test_owner_agent_conscious_escalation_is_primary(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_action": "ESCALATE_TO_HUMAN",
            "age_minutes": 5,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "HUMAN_REQUIRED")
        self.assertEqual(res["escalation_origin"], "OWNER_AGENT_EXPLICIT")
        self.assertTrue(res["escalated_to_human_card"])
        self.assertTrue(res["should_project_card"])

    def test_no_premature_auto_escalation_before_sla(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_action": "NO_ACTION_YET",
            "age_minutes": 60,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "OWNER_PENDING")
        self.assertEqual(res["escalation_origin"], "NONE")
        self.assertFalse(res["escalated_to_human_card"])
        self.assertFalse(res["should_project_card"])

    def test_owner_resolve_never_interrupts_human(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_action": "RESOLVE_CASE",
            "age_minutes": 300,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "RESOLVED_BY_OWNER")
        self.assertEqual(res["escalation_origin"], "NONE")
        self.assertFalse(res["should_project_card"])

    def test_sla_timeout_backstop_prevents_starvation(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_action": "NO_ACTION_YET",
            "age_minutes": 240,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "HUMAN_REQUIRED")
        self.assertEqual(res["escalation_origin"], "SLA_TIMEOUT_BACKSTOP")
        self.assertTrue(res["should_project_card"])

    def test_idempotency_blocks_duplicate_card_push(self):
        res = gate.evaluate_case({
            "state": "HUMAN_REQUIRED",
            "owner_action": "ESCALATE_TO_HUMAN",
            "age_minutes": 10,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": True,
        })
        self.assertFalse(res["should_project_card"])

    def test_missing_options_blocks_malformed_card(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_action": "ESCALATE_TO_HUMAN",
            "age_minutes": 2,
            "sla_minutes": 240,
            "has_valid_options": False,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "HUMAN_REQUIRED")
        self.assertEqual(res["escalation_origin"], "OWNER_AGENT_EXPLICIT")
        self.assertFalse(res["should_project_card"])


if __name__ == "__main__":
    unittest.main()
