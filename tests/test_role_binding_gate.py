import json
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))

import check_role_binding_gate as gate


class TestRoleBindingGate(unittest.TestCase):
    def test_cto_workbench_build_order_v2_passes_gate(self):
        tpl_path = ROOT / "tools" / "governance" / "workflow-templates" / "cto_workbench_build_order_v2.json"
        data = json.loads(tpl_path.read_text(encoding="utf-8"))
        violations = gate.audit_template(data, tpl_path.name)
        self.assertEqual(violations, [], f"Unexpected violations: {violations}")

    def test_detects_hr_domain_owner_drift(self):
        bad = {
            "recommended_domain": "hr-governance",
            "nodes": [
                {
                    "node_key": "intake",
                    "node_type": "TASK",
                    "assignee_ref_type": "DOMAIN_OWNER",
                    "fixed_principal_id": None,
                    "metadata": {"preferred_agent": "agt_hr-agent"},
                },
                {
                    "node_key": "build",
                    "node_type": "TASK",
                    "assignee_ref_type": "DOMAIN_OWNER",
                    "fixed_principal_id": None,
                    "metadata": {"preferred_agent": "agt_cto-agent"},
                },
            ],
        }
        violations = gate.audit_template(bad, "bad.json")
        codes = {v["code"] for v in violations}
        self.assertIn("DOMAIN_OWNER_MISMATCH", codes)
        self.assertIn("MULTI_ROLE_COLLAPSED_TO_DOMAIN_OWNER", codes)

    def test_detects_missing_fixed_principal_id(self):
        bad = {
            "recommended_domain": "hr-governance",
            "nodes": [
                {
                    "node_key": "build",
                    "node_type": "TASK",
                    "assignee_ref_type": "FIXED_PRINCIPAL",
                    "fixed_principal_id": None,
                    "metadata": {"preferred_agent": "agt_cto-agent"},
                }
            ],
        }
        violations = gate.audit_template(bad, "bad2.json")
        self.assertEqual([v["code"] for v in violations], ["FIXED_PRINCIPAL_MISSING_ID"])


if __name__ == "__main__":
    unittest.main()
