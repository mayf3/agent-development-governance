import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools" / "governance"))
import check_formal_invariants_binding as gate


class TestFormalInvariantsBinding(unittest.TestCase):
    def test_hr_processor_wiring_detects_missing_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "capability-runtime.js"
            p.write_text("const deliver = hrConfig.deliver ?? hrConfig.recover\n", encoding="utf-8")
            self.assertFalse(gate.check_hr_processor_wiring(p)["ok"])

            p.write_text(
                "import { createDefaultHrEscalationDeliver } from './hr-escalation-deliver.js'\n"
                "const deliver = hrConfig.deliver ?? hrConfig.recover ?? createDefaultHrEscalationDeliver({})\n",
                encoding="utf-8",
            )
            self.assertTrue(gate.check_hr_processor_wiring(p)["ok"])

    def test_newsyslog_jsonl_requires_b_flag(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "logs.conf"
            p.write_text("/var/log/events.jsonl user:staff 644 3 20480 * J\n", encoding="utf-8")
            self.assertFalse(gate.check_newsyslog_jsonl_b_flag(p)["ok"])

            p.write_text("/var/log/events.jsonl user:staff 644 3 20480 * JNB\n", encoding="utf-8")
            self.assertTrue(gate.check_newsyslog_jsonl_b_flag(p)["ok"])

    def test_jsonl_banner_detection(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "events.jsonl"
            p.write_text("Dec 23 07:12:46 MacBook newsyslog[1]: logfile turned over\n", encoding="utf-8")
            self.assertFalse(gate.check_jsonl_no_banner_corruption(p)["ok"])

            p.write_text('{"event":"ok"}\n', encoding="utf-8")
            self.assertTrue(gate.check_jsonl_no_banner_corruption(p)["ok"])

    def test_trapped_hr_wake_detection(self):
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            (d / "record-aaa.json").write_text(
                json.dumps({
                    "requestId": "wfhr-1",
                    "state": "ACCEPTED",
                    "acceptedAtMs": 1000,
                    "dispatchedAtMs": None,
                    "lastErrorCode": None,
                }),
                encoding="utf-8",
            )
            res = gate.check_hr_wakes_no_silent_trap(d, max_age_sec=60)
            self.assertFalse(res["ok"])
            self.assertEqual(res["trapped_count"], 1)

            (d / "record-aaa.json").write_text(
                json.dumps({
                    "requestId": "wfhr-1",
                    "state": "DISPATCHED",
                    "acceptedAtMs": 1000,
                    "dispatchedAtMs": 2000,
                    "lastErrorCode": None,
                }),
                encoding="utf-8",
            )
            res2 = gate.check_hr_wakes_no_silent_trap(d, max_age_sec=60)
            self.assertTrue(res2["ok"])


if __name__ == "__main__":
    unittest.main()
