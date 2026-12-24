"""Unit tests for System C: Domain-Indexed Shared-Fault Incident Aggregation & Cockpit Anti-Flood.

Mirrors UnifiedWorkflowChainModel.lean Part F theorems:
  - shared_fault_cockpit_cards_le_one
  - resolve_shared_fault_resets_cleanly
  - cross_domain_fault_isolation
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))

from human_cockpit_aggregator import (  # noqa: E402
    FAULT_DOMAINS,
    CockpitRegistry,
    classify_fault_domain,
    collect_human_cockpit_inbox,
)


class TestSharedFaultAggregation(unittest.TestCase):
    def test_fifty_concurrent_faults_in_same_domain_emit_at_most_one_card(self):
        cases = [
            {
                "source": "workflow_human_required",
                "fault_domain": "authsvcPrivilege",
                "item_key": f"wf-onboard-{i:03d}",
                "reason": "authsvc_restart_required",
                "title": f"Onboarding {i} blocked on authsvc",
                "detail": "authsvc privilege provisioner unavailable",
            }
            for i in range(50)
        ]

        inbox = collect_human_cockpit_inbox(
            workflow_human_cases=cases,
            shared_fault_trip_threshold=3,
        )

        self.assertTrue(inbox["conservation_holds"])
        self.assertEqual(inbox["raw_item_count"], 50)
        self.assertEqual(inbox["total_items"], 1)
        self.assertEqual(inbox["counts_by_source"]["shared_fault_incident"], 1)
        self.assertEqual(inbox["counts_by_source"]["workflow_human_required"], 0)

        card = inbox["items"][0]
        self.assertEqual(card["fault_domain"], "authsvcPrivilege")
        self.assertEqual(card["affected_count"], 50)
        self.assertEqual(len(card["affected_item_keys"]), 50)
        self.assertTrue(card["circuit_tripped"])
        self.assertEqual(card["severity"], "critical")

    def test_cross_domain_fault_isolation_and_clean_reset(self):
        reg = CockpitRegistry(trip_threshold=2)
        for i in range(5):
            reg.report_shared_fault("authsvcPrivilege", item_key=f"auth-{i}")
        for i in range(3):
            reg.report_shared_fault("llmUpstream", item_key=f"llm-{i}")
        reg.report_shared_fault("dbConnectionPool", item_key="db-0")

        cards = reg.active_cards()
        self.assertEqual(len(cards), 3)
        by_domain = {c["fault_domain"]: c for c in cards}
        self.assertTrue(by_domain["authsvcPrivilege"]["circuit_tripped"])
        self.assertTrue(by_domain["llmUpstream"]["circuit_tripped"])
        self.assertFalse(by_domain["dbConnectionPool"]["circuit_tripped"])

        # Resolve authsvcPrivilege -> resets cleanly, leaves other domains untouched
        reg.resolve_shared_fault("authsvcPrivilege")
        auth_bucket = reg.bucket("authsvcPrivilege")
        self.assertEqual(auth_bucket.affected_count, 0)
        self.assertFalse(auth_bucket.cockpit_card_active)
        self.assertFalse(auth_bucket.circuit_tripped)

        cards_after = reg.active_cards()
        self.assertEqual(len(cards_after), 2)
        domains_after = {c["fault_domain"] for c in cards_after}
        self.assertEqual(domains_after, {"llmUpstream", "dbConnectionPool"})
        self.assertEqual(reg.bucket("llmUpstream").affected_count, 3)
        self.assertTrue(reg.bucket("llmUpstream").circuit_tripped)
        self.assertEqual(reg.bucket("dbConnectionPool").affected_count, 1)

    def test_all_four_domains_capped_at_one_card_each_plus_local_items_preserved(self):
        cases = []
        for domain in FAULT_DOMAINS:
            for i in range(10):
                cases.append({
                    "source": "workflow_human_required",
                    "fault_domain": domain,
                    "item_key": f"{domain}-{i}",
                    "title": f"{domain} failure #{i}",
                })
        # Add 2 normal item-local human decisions (no shared fault domain)
        cases.append({
            "source": "workflow_human_required",
            "item_key": "local-review-1",
            "reason": "budgetExhausted",
            "title": "Design review needed for PV-02",
        })
        cases.append({
            "source": "workflow_human_required",
            "item_key": "local-review-2",
            "reason": "humanAuthorityRequired",
            "title": "Approve release budget",
        })

        inbox = collect_human_cockpit_inbox(workflow_human_cases=cases)
        self.assertTrue(inbox["conservation_holds"])
        self.assertEqual(inbox["raw_item_count"], 42)
        self.assertEqual(inbox["total_items"], 6)  # 4 shared-fault cards + 2 local items
        self.assertEqual(inbox["counts_by_source"]["shared_fault_incident"], 4)
        self.assertEqual(inbox["counts_by_source"]["workflow_human_required"], 2)

    def test_signature_classification_and_resolved_domain_filtering(self):
        self.assertEqual(
            classify_fault_domain({"detail": "error: llm_429 upstream_rate_limit"}),
            "llmUpstream",
        )
        self.assertEqual(
            classify_fault_domain({"detail": "pg_pool_timeout: too_many_connections"}),
            "dbConnectionPool",
        )
        self.assertEqual(
            classify_fault_domain({"detail": "feishu_gateway timeout"}),
            "feishuGateway",
        )
        self.assertIsNone(
            classify_fault_domain({"reason": "approvalRequired409", "title": "Pending publish"})
        )

        inbox = collect_human_cockpit_inbox(
            workflow_human_cases=[
                {"source": "workflow_human_required", "item_key": "a1", "detail": "authsvc down"},
                {"source": "workflow_human_required", "item_key": "f1", "detail": "feishu_gateway 502"},
            ],
            resolved_fault_domains={"authsvcPrivilege"},
        )
        self.assertTrue(inbox["conservation_holds"])
        self.assertEqual(inbox["total_items"], 1)
        self.assertEqual(inbox["items"][0]["fault_domain"], "feishuGateway")


if __name__ == "__main__":
    unittest.main()
