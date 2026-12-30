"""Unit tests for Lean 4 Gap 1 (L3 Unified Cockpit) & Gap 2 (L2 Circuit Breaker) & Spec Ledger."""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "workbench-bridge" / "python"))
sys.path.insert(0, str(ROOT / "tools" / "governance"))

from workbench_bridge import SqliteOutbox  # noqa: E402
from circuit_breaker import BreakerThresholds, evaluate_circuit_breaker, write_breaker_state_atomic  # noqa: E402
from human_cockpit_aggregator import collect_human_cockpit_inbox  # noqa: E402


class TestSupervisionGaps(unittest.TestCase):
    def test_spec_gap_ledger_and_lean_file_exist(self):
        ledger_path = ROOT / "formal" / "SPEC_GAP_LEDGER.json"
        lean_path = ROOT / "formal" / "WorkflowSupervision.lean"
        spec_path = ROOT / "docs/rationale/formal-supervision/FORMAL_SUPERVISION_SPEC_V1.md"
        self.assertTrue(ledger_path.is_file())
        self.assertTrue(lean_path.is_file())
        self.assertTrue(spec_path.is_file())
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(ledger["gaps"]), 4)
        code_lines = [
            ln.split("--", 1)[0]
            for ln in lean_path.read_text(encoding="utf-8").splitlines()
            if not ln.lstrip().startswith(("Kernel:", "/-", "-/"))
        ]
        self.assertNotIn("sorry", "\n".join(code_lines))

    def test_l2_circuit_breaker_trips_on_dead_letter_and_forces_shadow_mode(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ob_path = root / "wb_outbox.sqlite3"
            ob = SqliteOutbox(ob_path)
            ob.enqueue(target="http://127.0.0.1:18770/api/releases/build-video", payload={"a": 1}, idempotency_key="k1")
            # Initially healthy (0 dead letters)
            st_ok = evaluate_circuit_breaker(outbox_dbs=[ob_path], consecutive_errors=0)
            self.assertEqual(st_ok["state"], "CLOSED")
            self.assertFalse(st_ok["force_shadow_mode"])

            # Exhaust retries -> DEAD_LETTER -> breaker MUST trip
            for _ in range(3):
                ob.mark_failure("k1", "simulated error", max_attempts=3)
            ob.close()

            st_trip = evaluate_circuit_breaker(
                outbox_dbs=[ob_path],
                consecutive_errors=0,
                thresholds=BreakerThresholds(max_dead_letters=1),
            )
            self.assertEqual(st_trip["state"], "CIRCUIT_OPEN")
            self.assertTrue(st_trip["force_shadow_mode"])
            self.assertTrue(st_trip["escalate_to_human_cockpit"])

            breaker_file = root / "relay-breaker.json"
            write_breaker_state_atomic(breaker_file, st_trip)
            self.assertTrue(breaker_file.is_file())

    def test_l3_human_cockpit_conservation_across_all_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # 1. Mock publish SQLite with 1 unapproved release + 1 BLOCKED_AUTH task
            pub_db = root / "distribution.sqlite3"
            conn = sqlite3.connect(str(pub_db))
            conn.execute("CREATE TABLE releases (release_id TEXT, title TEXT, created_at TEXT)")
            conn.execute("CREATE TABLE approvals (release_id TEXT, revoked_at TEXT)")
            conn.execute("CREATE TABLE tasks (task_id TEXT, release_id TEXT, platform TEXT, status TEXT, updated_at TEXT)")
            conn.execute("INSERT INTO releases VALUES ('vid-001', 'Test Clip', '2026-12-20T19:00:00+0800')")
            conn.execute("INSERT INTO tasks VALUES ('t-1', 'vid-001', 'youtube', 'BLOCKED_AUTH', '2026-12-20T19:01:00+0800')")
            conn.commit()
            conn.close()

            # 2. Mock outbox with 1 DEAD_LETTER
            ob_path = root / "video_outbox.sqlite3"
            ob = SqliteOutbox(ob_path)
            ob.enqueue(target="http://127.0.0.1:18770/api/releases/build-video", payload={"x": 1}, idempotency_key="dlq-1")
            for _ in range(3):
                ob.mark_failure("dlq-1", "down", max_attempts=3)
            ob.close()

            # 3. Mock L2 breaker open
            brk_file = root / "relay-breaker.json"
            st_trip = evaluate_circuit_breaker(outbox_dbs=[ob_path])
            write_breaker_state_atomic(brk_file, st_trip)

            # 4. Aggregate
            inbox = collect_human_cockpit_inbox(
                publish_db=pub_db,
                outbox_sources=[("video-workbench", ob_path, "http://127.0.0.1:8300/")],
                breaker_file=brk_file,
                workflow_human_cases=[{"source": "workflow_human_required", "reason": "budgetExhausted", "title": "Repair exhausted"}],
            )
            self.assertTrue(inbox["conservation_holds"])
            self.assertEqual(inbox["total_items"], 5)
            self.assertEqual(inbox["counts_by_source"]["l2_circuit_breaker"], 1)
            self.assertEqual(inbox["counts_by_source"]["outbox_dead_letter"], 1)
            self.assertEqual(inbox["counts_by_source"]["publish_pending_or_auth"], 2)
            self.assertEqual(inbox["counts_by_source"]["workflow_human_required"], 1)


if __name__ == "__main__":
    unittest.main()
