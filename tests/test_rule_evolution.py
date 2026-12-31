"""Challenge real comparison, driver, evidence binding and negative controls."""
from __future__ import annotations

import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "tools/check_rule_evolution.py"))
IMPL = CHECK["IMPL"]
API = runpy.run_path(str(IMPL))
encode, sha = CHECK["encode"], CHECK["sha"]
PROFILE = json.loads(CHECK["PROFILE"].read_bytes())
TABLE = (CHECK["FIXTURE"] / "table.json").read_bytes()


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.plan = {"schema": "rule-comparison/v1", "subject": "dispatch", "authority": "fixed-1",
                     "baseline": "1"*40, "candidate": "2"*40, "adapter": "3"*40,
                     "cost_unit": "ticks", "cases": []}
        self.old, self.new = [], []
        self.row("pass", False, True)
        self.row("block", False, False)
        self.row("pass", True, True)

    def row(self, label, a, b):
        i = str(len(self.old))
        key = {"id": i, "input_sha256": sha(i.encode()), "effects": []}
        self.plan["cases"].append({**key, "obligation": label, "max_cost": 4})
        for items, allow in ((self.old, a), (self.new, b)):
            items.append({**key, "allow": allow, "cost": 3})

    def data(self):
        plan = encode(self.plan)
        def run(side, items):
            result = {"schema": "rule-observation/v1", "side": side, "plan_sha256": sha(plan),
                      "revision": self.plan[side], "adapter": self.plan["adapter"], "cases": items}
            if "variants" in self.plan:
                result["variant"] = self.plan["variants"][side]
            return encode(result)
        return plan, run("baseline", self.old), run("candidate", self.new)

    def compare(self, data=None, fn=API["compare"]):
        a, b, c = data or self.data()
        return fn(a, b, c, plan_sha256=sha(a), baseline_sha256=sha(b), candidate_sha256=sha(c))

    def cli(self, expected, *args, stale=False):
        with tempfile.TemporaryDirectory() as name:
            command = [sys.executable, "-IB", str(IMPL), *args]
            for key, data in zip(("plan", "baseline", "candidate"), self.data()):
                p = Path(name) / key
                p.write_bytes(data)
                command += ["--"+key, str(p), "--"+key+"-sha256", sha(data)]
            if stale:
                p.write_bytes(data+b" ")
            result = subprocess.run(command, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, expected, result)
            return json.loads(result.stdout)

    def test_corrected_case_and_inherited_failure_are_distinct(self):
        report = self.cli(0, "--require-revision-gain")
        self.assertEqual(report["corrected_decisions"], ["0"])
        self.assertEqual(report["product_acceptance"], "UNKNOWN")
        self.row("pass", False, False)
        self.new.reverse()
        report = self.cli(1)
        self.assertEqual(report["decision_verdict"], "strict")
        self.assertFalse(report["decision_obligations_met"])
        self.assertEqual(report["unserved"], ["3"])
        self.assertFalse(report["contract_met"])

    def test_vacuous_or_unsafe_changes(self):
        for label, a, b in (("pass", True, False), ("block", False, True), ("preserve", False, True)):
            self.setUp()
            self.row(label, a, b)
            self.assertEqual(self.compare()["decision_verdict"], "rejected")
        self.setUp()
        self.new[0]["allow"] = self.new[2]["allow"] = False
        self.assertEqual(self.compare()["decision_verdict"], "rejected")
        self.setUp()
        self.plan["cases"][1]["obligation"] = "preserve"
        self.assertEqual(self.compare()["decision_verdict"], "rejected")

    def test_cost_order_multiplicity_and_preservation(self):
        self.row("preserve", True, True)
        self.plan["cases"][0]["effects"] = ["write", "ack"]
        for bad in (["ack", "write"], ["write", "ack", "ack"], ["write"]):
            self.new[0]["effects"] = bad
            self.assertFalse(self.compare()["contract_met"])
        self.new[0]["effects"] = ["write", "ack"]
        self.assertEqual(self.compare()["corrected_effects"], ["0"])
        self.new[1]["cost"] = 5
        self.assertTrue(self.compare()["decision_obligations_met"])
        self.assertFalse(self.compare()["contract_met"])
        self.new[1]["cost"] = 1
        self.old[3]["effects"] = ["write"]
        self.assertIn("unreviewed change: 3", self.compare()["failures"])
        self.assertEqual(self.compare()["corrected_effects"], ["0"])

    def test_same_entry_and_cross_variant(self):
        self.plan["candidate"] = self.plan["baseline"]
        for entries in (None, {"baseline": "v1", "candidate": "v1"}):
            if entries:
                self.plan["variants"] = entries
            with self.assertRaisesRegex(ValueError, "inconsistent replay"):
                self.compare()
        self.plan["variants"]["candidate"] = "v2"
        self.assertEqual(self.cli(0, "--require-strict")["comparison"], "cross-variant")
        self.cli(1, "--require-revision-gain")
        del self.plan["variants"]
        self.old[0]["allow"] = True
        self.assertEqual(self.cli(0)["decision_verdict"], "equivalent")
        self.cli(1, "--require-strict")
        self.old[0]["effects"] = ["audit"]
        with self.assertRaisesRegex(ValueError, "inconsistent replay"):
            self.compare()

    def test_missing_duplicate_stale_ambiguous_and_untyped(self):
        self.assertEqual(self.cli(2, stale=True)["decision_verdict"], "UNKNOWN")
        for field, value in (("allow", 1), ("allow", None), ("cost", -1), ("cost", True),
                             ("input_sha256", "d"*64), ("effects", "none"), ("id", "1")):
            self.setUp()
            self.new[0][field] = value
            with self.assertRaises(ValueError):
                self.compare()
        self.setUp()
        for items in (self.plan["cases"], self.old, self.new):
            items[2]["input_sha256"] = items[0]["input_sha256"]
        with self.assertRaisesRegex(ValueError, "duplicate case input"):
            self.compare()
        self.setUp()
        a, b, c = self.data()
        for key, value in (("adapter", "4"*40), ("plan_sha256", "e"*64), ("revision", "1"*40),
                           ("side", "baseline"), ("cases", self.new[:-1]), ("variant", "v2")):
            with self.assertRaises(ValueError):
                self.compare((a, b, encode({**json.loads(c), key: value})))
        with self.assertRaisesRegex(ValueError, "duplicate JSON member"):
            self.compare((a, b, b'{"side":"candidate",'+c[1:]))

    def test_original_bytes_detect_truncated_driver_and_swapped_observation(self):
        self.row("pass", False, False)
        code = IMPL.read_text()
        for old, new in (("for row in rows:\n        state", "for row in rows[:3]:\n        state"),
                         ('a["allow"], b["allow"]', 'a["allow"], a["allow"]')):
            self.assertEqual(code.count(old), 1)
            mutated = {"__name__": "mutant"}
            exec(compile(code.replace(old, new), str(IMPL), "exec"), mutated)
            with self.assertRaisesRegex(ValueError, "inconsistent decision projection"):
                self.compare(fn=mutated["compare"])


class ModelTest(unittest.TestCase):
    def test_current_jsonl_reader_against_frozen_lean_export(self):
        # Independent of Git history or a Lean installation on shallow CI.
        # Refresh both digests only from a reviewed replay of both snapshots.
        here = CHECK["FIXTURE"]
        self.assertEqual(sha((here/"Jsonl.lean").read_bytes()),
                         "9890530df0076c2dfddf7a181df494ee5d1243c4d2ad1f5ac51c1064fccd485f")
        replay = runpy.run_path(str(here/"replay.py"))
        check = runpy.run_path(str(here/"jsonl_reader.py"))["check_jsonl_no_banner_corruption"]
        rows = []
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/"events.jsonl"
            for key, data, valid in replay["corpus"]():
                path.write_bytes(data)
                observed = check(path)
                self.assertIs(observed["ok"], valid)
                self.assertEqual(observed["status"], "PASS" if valid else ("FAIL" if data else "UNKNOWN"))
                old = key == "-" or key[0] == key[-1] == "1"
                rows.append(f"{key}\t{int(old)}\t{int(observed['ok'])}\n")
        self.assertEqual(len(rows), 511)
        self.assertEqual(sha("".join(rows).encode()),
                         "220f9a6ff9fbe618f6433ebde26b22299be2895f412f3a890ce440b0fd7c0e6d")

    def test_committed_lean_projection(self):
        self.assertEqual(len(PROFILE["claims"]), 11)
        self.assertEqual(CHECK["check_table"](TABLE, PROFILE, API),
                         {"initial": 1, "transitions": 512, "outputs": 32, "lists_length_0_to_4": 69905})
        self.assertEqual(CHECK["check_projection"](json.loads(TABLE), API["compare"]),
                         sum(12**k for k in range(1, 5)))

    def test_drifted_table_step_finish_driver(self):
        check = CHECK["check_table"]
        with self.assertRaisesRegex(ValueError, "stale model table"):
            check(TABLE+b" ", PROFILE, API)
        for name, fake, msg in (
                ("advance", lambda s, r: s, "transition"), ("finish", lambda s: ("strict", True), "finish"),
                ("classify", lambda rows: API["classify"](rows[:3]), "fold")):
            with self.assertRaisesRegex(ValueError, msg):
                check(TABLE, PROFILE, {**API, name: fake})

    def test_frozen_claim_and_negative_controls_required(self):
        # Synthetic structural tests only. Actual kernel evidence is verified separately.
        claims = PROFILE["claims"]
        checks = []
        for key, claim in claims.items():
            for suffix in ("", ".wrong-type", ".wrong-polarity"):
                outcome = "EXPECTED_REJECTION" if suffix else "PROOF_ESTABLISHED"
                checks.append({"claimId": key+suffix, "gateVerdict": "PASS",
                               "evidenceClass": "NEGATIVE_CONTROL" if suffix else "KERNEL_PROOF",
                               "subjectOutcome": outcome, "expectedOutcome": outcome,
                               "details": {"diagnostic": "type mismatch"} if suffix else {
                                   "theorem": claim["theorem"], "claimSha256": sha(claim["proposition"].encode()),
                                   "axioms": [], "bindingChecked": True, "axiomAuditPassed": True}})
        def bind():
            data = encode({"schemaVersion": "verification-evidence/v1",
                           "producer": {"repo": "mayf3/primitives", "revision": PROFILE["model_revision"]},
                           "checks": checks})
            return CHECK["bind_kernel"](data, sha(data), PROFILE)
        bind()
        last = checks.pop()
        with self.assertRaisesRegex(ValueError, "substitution control"):
            bind()
        checks.append(last)
        checks[0]["details"]["claimSha256"] = sha(b"True")
        with self.assertRaisesRegex(ValueError, "wrong theorem"):
            bind()


if __name__ == "__main__":
    unittest.main()
