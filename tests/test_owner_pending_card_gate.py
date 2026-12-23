import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))

import check_owner_pending_card_gate as gate


class TestOwnerPendingCardGate(unittest.TestCase):
    def test_owner_cannot_resolve_escalates_immediately(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_can_resolve": False,
            "requires_human_authority": False,
            "age_minutes": 0,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "HUMAN_REQUIRED")
        self.assertTrue(res["escalated_to_human_card"])
        self.assertTrue(res["should_project_card"])

    def test_requires_human_authority_escalates_immediately(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_can_resolve": True,
            "requires_human_authority": True,
            "age_minutes": 5,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "HUMAN_REQUIRED")
        self.assertTrue(res["should_project_card"])

    def test_owner_resolvable_within_sla_stays_silent(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_can_resolve": True,
            "requires_human_authority": False,
            "age_minutes": 60,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "OWNER_PENDING")
        self.assertFalse(res["escalated_to_human_card"])
        self.assertFalse(res["should_project_card"])

    def test_sla_breach_forces_escalation(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_can_resolve": True,
            "requires_human_authority": False,
            "age_minutes": 240,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "HUMAN_REQUIRED")
        self.assertTrue(res["should_project_card"])

    def test_idempotency_blocks_duplicate_card_push(self):
        res = gate.evaluate_case({
            "state": "HUMAN_REQUIRED",
            "owner_can_resolve": False,
            "requires_human_authority": True,
            "age_minutes": 300,
            "sla_minutes": 240,
            "has_valid_options": True,
            "source_revision": 1,
            "card_projected": True,
        })
        self.assertFalse(res["should_project_card"])

    def test_missing_options_blocks_malformed_card(self):
        res = gate.evaluate_case({
            "state": "OWNER_PENDING",
            "owner_can_resolve": False,
            "requires_human_authority": True,
            "age_minutes": 0,
            "sla_minutes": 240,
            "has_valid_options": False,
            "source_revision": 1,
            "card_projected": False,
        })
        self.assertEqual(res["next_state"], "HUMAN_REQUIRED")
        self.assertFalse(res["should_project_card"])


if __name__ == "__main__":
    unittest.main()
