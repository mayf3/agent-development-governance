import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))

import check_personal_thin_shell_gate as gate


class TestPersonalThinShellGate(unittest.TestCase):
    def test_personal_shell_rejects_local_triage_routing(self):
        res = gate.evaluate_boundary({
            "executor": "PERSONAL_SHELL",
            "op": "WORKFLOW_TRIAGE_OR_ROUTING",
            "card_source": "LOCAL_TRIAGE_TABLE",
        })
        self.assertFalse(res["operation_compliant"])
        self.assertFalse(res["pass"])

    def test_personal_shell_rejects_foreign_sqlite_scan(self):
        res = gate.evaluate_boundary({
            "executor": "PERSONAL_SHELL",
            "op": "FOREIGN_DB_SCAN",
            "card_source": "FOREIGN_SQLITE_BYPASS",
        })
        self.assertFalse(res["operation_compliant"])
        self.assertFalse(res["pass"])

    def test_personal_card_render_requires_unified_svc_workflow_contract(self):
        bad = gate.evaluate_boundary({
            "executor": "PERSONAL_SHELL",
            "op": "CARD_RENDER",
            "card_source": "LOCAL_TRIAGE_TABLE",
        })
        good = gate.evaluate_boundary({
            "executor": "PERSONAL_SHELL",
            "op": "CARD_RENDER",
            "card_source": "SVC_WORKFLOW_DECISION_CONTRACT",
        })
        self.assertFalse(bad["pass"])
        self.assertTrue(good["pass"])

    def test_svc_workflow_engine_owns_triage_and_routing(self):
        res = gate.evaluate_boundary({
            "executor": "SVC_WORKFLOW_ENGINE",
            "op": "WORKFLOW_TRIAGE_OR_ROUTING",
            "card_source": "SVC_WORKFLOW_DECISION_CONTRACT",
        })
        self.assertTrue(res["pass"])

    def test_new_workflow_requires_zero_personal_code_change(self):
        bad = gate.evaluate_boundary({
            "executor": "PERSONAL_SHELL",
            "op": "INGRESS_FORWARD",
            "new_workflow_added": True,
            "personal_code_changed": True,
        })
        good = gate.evaluate_boundary({
            "executor": "PERSONAL_SHELL",
            "op": "INGRESS_FORWARD",
            "new_workflow_added": True,
            "personal_code_changed": False,
        })
        self.assertFalse(bad["zero_personal_code_compliant"])
        self.assertFalse(bad["pass"])
        self.assertTrue(good["pass"])


if __name__ == "__main__":
    unittest.main()
