import hashlib
import json
import subprocess
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools" / "governance"))
import check_formal_invariants_binding as gate
import startup_preflight_check as preflight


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


class TestObservationScope(unittest.TestCase):
    IMPORT = "import { createDefaultHrEscalationDeliver } from './hr-escalation-deliver.js'"
    CALL = "hrConfig.deliver ?? hrConfig.recover ?? createDefaultHrEscalationDeliver({})"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.src = self.root / "capability-runtime.js"
        self.conf = self.root / "newsyslog.conf"
        self.events = self.root / "events.jsonl"
        self.src.write_text(self.IMPORT + "\nconst deliver = " + self.CALL, encoding="utf-8")
        self.conf.write_text("/log/events.jsonl 640 3 20480 * JNB\n", encoding="utf-8")
        self.events.write_bytes(b'{}\n{}\n{}\n')

    def test_same_endpoints_and_length_do_not_certify_interior(self):
        good = gate.check_jsonl_no_banner_corruption(self.events)
        self.assertTrue(good["ok"])
        self.assertEqual(good["checked_lines"], 3)
        for n in range(3):
            lines = [b"{}"] * 3
            lines[n] = b"XX"
            self.events.write_bytes(b"\n".join(lines) + b"\n")
            report = gate.check_jsonl_no_banner_corruption(self.events)
            self.assertFalse(report["ok"])
            self.assertEqual(report["status"], "FAIL")
            self.assertEqual(report["failed_line"], n + 1)
            self.assertNotIn("XX", str(report))

    def test_jsonl_utf8_lf_framing_and_raw_digest(self):
        # Embedded Unicode line separators belong inside a string, not to the framing.
        raw = '"a\u2028b"\r\n[0]\ntrue\nnull\n{"x":"文件"}'.encode()
        self.events.write_bytes(raw)
        report = gate.check_jsonl_no_banner_corruption(self.events)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["checked_lines"], 5)
        self.assertEqual(report["sha256"], hashlib.sha256(raw).hexdigest())

    def test_jsonl_rejects_non_json_including_decoder_extensions(self):
        for invalid in (b"", b" \t", b'{"x":"\xff"}', b'{"x":NaN}', b"Infinity",
                        b"-Infinity", b"{} {}", b"{}\r{}", b"\xef\xbb\xbf{}"):
            with self.subTest(invalid=invalid):
                self.events.write_bytes(b"{}\n" + invalid + b"\n{}")
                report = gate.check_jsonl_no_banner_corruption(self.events)
                self.assertEqual(report["status"], "FAIL")
                self.assertEqual(report["failed_line"], 2)
                self.assertNotIn("sha256", report)

    def test_unobserved_input_is_not_positive(self):
        for path in (self.root / "absent", self.root, self.events):
            if path == self.events:
                path.write_bytes(b"")
            report = gate.check_jsonl_no_banner_corruption(path)
            self.assertFalse(report["ok"])
            self.assertEqual(report["status"], "UNKNOWN")

    def test_changed_path_cannot_retain_coverage(self):
        with patch.object(pathlib.Path, "stat", return_value=self.src.stat()):
            report = gate.check_jsonl_no_banner_corruption(self.events)
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertNotIn("sha256", report)

    def test_comment_string_or_call_without_import_is_not_a_wiring_hint(self):
        for source in ("// " + self.IMPORT + "\n" + self.CALL,
                       "/* " + self.IMPORT + "\n" + self.CALL + " */",
                       self.IMPORT + "\n// " + self.CALL,
                       self.IMPORT + "\nconst text = '" + self.CALL + "'",
                       self.IMPORT + '\nconst text = "' + self.CALL + '"',
                       self.IMPORT + "\nconst text = `" + self.CALL + "`",
                       self.IMPORT + "\n/* " + self.CALL + " */", self.CALL):
            with self.subTest(source=source):
                self.src.write_text(source, encoding="utf-8")
                result = gate.check_hr_processor_wiring(self.src)
                self.assertFalse(result["ok"])
                self.assertFalse(result["behavior_verified"])

    def test_source_hint_does_not_claim_branch_execution(self):
        self.src.write_text(self.IMPORT + "\nif (false) { " + self.CALL + " }", encoding="utf-8")
        report = gate.run_all_checks(capability_runtime=self.src)
        self.assertTrue(report["ok"])
        self.assertFalse(report["behavior_verified"])
        self.assertEqual(report["checks"][0]["evidence_kind"], "SOURCE_HINT")
        self.assertFalse(report["checks"][0]["behavior_verified"])

    def test_configuration_needs_a_real_flag_column_and_a_target(self):
        for raw in (b"", b"# /log/e.jsonl 640 3 20480 * B", b"/other.log 640 3 20480 * B",
                    b"/log/e.jsonl 640 3 20480 * J # B", b"/log/e.jsonl 640 3 20480 * J /B",
                    b"/log/e.jsonl 640 3 20480 * B\n/bad.jsonl 640 3 20480 * J",
                    b"/log/e.jsonl 640 3 20480 * B\n\xff"):
            with self.subTest(raw=raw):
                self.conf.write_bytes(raw)
                self.assertFalse(gate.check_newsyslog_jsonl_b_flag(self.conf)["ok"])
        self.conf.write_bytes(b"/log/e.jsonl user:staff 644 3 20480 * JNB /run/pid 1 # extra")
        self.assertTrue(gate.check_newsyslog_jsonl_b_flag(self.conf)["ok"])

    def test_nonempty_selected_scope_and_requested_wake_scan(self):
        for kwargs in ({}, {"check_live_wakes": True},
                       {"events_jsonl": self.events, "check_live_wakes": True, "wakes_dir": self.root},
                       {"events_jsonl": self.events, "check_live_wakes": True,
                        "wakes_dir": self.root / "absent"}):
            with self.subTest(kwargs=kwargs):
                report = gate.run_all_checks(**kwargs)
                self.assertFalse(report["ok"])
                self.assertEqual(report["status"], "UNKNOWN")

    @patch.object(gate.time, "time", return_value=1000)
    def test_wake_projection_rejects_ambiguous_or_stale_records(self, _clock):
        path = self.root / "record-one.json"
        record = {"state": "ACCEPTED", "acceptedAtMs": 940000,
                  "dispatchedAtMs": None, "lastErrorCode": None}
        path.write_text(json.dumps(record))
        self.assertTrue(gate.check_hr_wakes_no_silent_trap(self.root, 60)["ok"])
        for bad in ([], {}, dict(record, state="OTHER"), dict(record, acceptedAtMs=True),
                    dict(record, acceptedAtMs=939999), dict(record, acceptedAtMs=1000001),
                    dict(record, dispatchedAtMs=950000), dict(record, lastErrorCode="retry")):
            path.write_text(json.dumps(bad))
            self.assertFalse(gate.check_hr_wakes_no_silent_trap(self.root, 60)["ok"])
        path.write_text('{"state":"OTHER",' + json.dumps(record)[1:])
        self.assertFalse(gate.check_hr_wakes_no_silent_trap(self.root, 60)["ok"])

    def test_cli_and_startup_reject_empty_or_inconsistent_success_reports(self):
        command = [sys.executable, "-B", gate.__file__, "--capability-runtime", str(self.src),
                   "--newsyslog-conf", str(self.conf), "--events-jsonl", str(self.events),
                   "--wakes-dir", str(self.root)]
        passed = subprocess.run(command, text=True, capture_output=True, check=True)
        good = json.loads(passed.stdout)
        self.assertFalse(good["behavior_verified"])
        with patch.object(preflight.subprocess, "run", return_value=passed):
            ok, msg = preflight.check_formal_binding()
            self.assertTrue(ok)
            self.assertIn("unverified", msg)
        rejected = subprocess.run(command + ["--check-live-wakes"], text=True, capture_output=True)
        self.assertEqual(rejected.returncode, 1)
        self.assertEqual(json.loads(rejected.stdout)["status"], "UNKNOWN")
        self.events.write_bytes(b"{}\nBROKEN\n{}")
        failed = subprocess.run(command, text=True, capture_output=True)
        self.assertEqual(failed.returncode, 1)
        self.assertEqual(json.loads(failed.stdout)["status"], "FAIL")
        empty = dict(good, checks=[*good["checks"][:2], dict(good["checks"][2], checked_lines=0)])
        for malformed in ("", "{}", "[]", json.dumps(empty), json.dumps(dict(good, checks=[])),
                          json.dumps(dict(good, ok=False)), json.dumps(dict(good, behavior_verified=True)),
                          json.dumps(dict(good, checks=[good["checks"][0]] * 3)), failed.stdout):
            fake = subprocess.CompletedProcess(command, 0, stdout=malformed)
            with patch.object(preflight.subprocess, "run", return_value=fake):
                self.assertFalse(preflight.check_formal_binding()[0])


if __name__ == "__main__":
    unittest.main()
