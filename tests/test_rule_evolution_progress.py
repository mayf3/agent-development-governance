"""Isolated model checks. Run with python3 -IB tests/test_rule_evolution_progress.py -v."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


FORMAL = Path(__file__).resolve().parents[1] / "formal"
VERSION = "4.37.1"
MODULE = "RuleEvolutionProgress"
THEOREMS = (
    "composed_can_cycle",
    "step_decreases",
    "budgeted_exit",
    "replay_bound",
    "pending_is_short",
    "handoff_witness",
)


def lean_command():
    """Use an installed pinned toolchain without triggering a download."""
    elan = shutil.which("elan")
    toolchain = "leanprover/lean4:v" + VERSION
    if elan:
        installed = subprocess.check_output([elan, "toolchain", "list"], text=True, timeout=15)
        if any(line.split()[:1] == [toolchain] for line in installed.splitlines()):
            return [elan, "run", toolchain, "lean"]
    lean = shutil.which("lean")
    if lean and (not elan or not os.path.samefile(lean, elan)):
        version = subprocess.check_output([lean, "--version"], text=True, timeout=15)
        if f"version {VERSION}," in version:
            return [lean]
    raise unittest.SkipTest(f"requires installed Lean {VERSION}, no proof checked")


# One service window has two ticks. Starting at rank 1 with one takeover
# credit, the six-row witness uses every tick of the proved upper bound.
FIXTURE = """import RuleEvolutionProgress
open RuleEvolutionProgress
def cfg : Contract := ⟨11, 20, 2⟩
def initial : Point := ⟨.escalated true, 1, 0, none⟩
def full : List (Action × Point) := [
  (.interrupt, ⟨.escalated true, 1, 1, none⟩),
  (.takeover, ⟨.ownerPending true, 0, 0, none⟩),
  (.wait, ⟨.ownerPending true, 0, 1, none⟩),
  (.advance, ⟨.escalated true, 0, 0, none⟩),
  (.wait, ⟨.escalated true, 0, 1, none⟩),
  (.advance, ⟨.settled, 0, 0, none⟩)]
def receipt (ticket sender target : Nat) (ack : Bool) : Action × Point :=
  (.handoff ticket sender target ack, {initial with receiver := some target})
def run := check cfg initial
"""


class RuleEvolutionProgressTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lean = lean_command()
        tmp = tempfile.TemporaryDirectory(prefix="rule-progress-")
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.env = {**os.environ, "LEAN_PATH": str(cls.root)}
        version = cls.invoke("--version")
        if f"version {VERSION}," not in version:
            raise AssertionError(version)
        for name in ("WorkflowPlatformTotalityAndLifecycle", MODULE):
            source = name + ".lean"
            shutil.copyfile(FORMAL / source, cls.root / source)
            cls.invoke("-o", name + ".olean", source)

    @classmethod
    def invoke(cls, *args):
        result = subprocess.run(
            [*cls.lean, "-DwarningAsError=true", *args],
            env=cls.env, cwd=cls.root, timeout=60, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        if result.returncode:
            raise AssertionError(result.stdout)
        return result.stdout

    def test_named_theorems_have_only_standard_axioms(self):
        # Import the compiled declarations, then ask Lean for transitive dependencies.
        program = f"import {MODULE}\n" + "".join(
            f"#print axioms {MODULE}.{name}\n" for name in THEOREMS
        )
        (self.root / "Audit.lean").write_text(program, encoding="utf-8")
        output = self.invoke("Audit.lean")
        for name in THEOREMS:
            with self.subTest(theorem=name):
                match = re.search(
                    rf"'{MODULE}\.{name}' (?:does not depend on any axioms"
                    r"|depends on axioms:\s*\[([^\]]*)\])", output,
                )
                self.assertIsNotNone(match, output)
                axioms = {x.strip() for x in (match[1] or "").split(",") if x.strip()}
                self.assertLessEqual(axioms, {"propext", "Quot.sound", "Classical.choice"})

    def test_observed_ticks_and_custody(self):
        # Check outcomes of the imported function itself, with no Python reimplementation.
        cases = {
            "tight_bound": ("run full", "settled"),
            "open_at_five": ("run (full.take 5)", "pending"),
            "empty_prefix": ("run []", "pending"),
            "cancelled": ("check cfg ⟨.cancelled, 0, 0, none⟩ []", "cancelled"),
            "handoff": ("run [receipt 11 20 30 true]", "handedOff"),
            "wrong_ticket": ("run [receipt 12 20 30 true]", "invalid"),
            "wrong_sender": ("run [receipt 11 21 30 true]", "invalid"),
            "no_ack": ("run [receipt 11 20 30 false]", "invalid"),
            "self_transfer": ("run [receipt 11 20 20 true]", "invalid"),
            "post_transfer": ("run ([receipt 11 20 30 true] ++ full)", "invalid"),
            "post_settlement": ("run (full ++ [receipt 11 20 30 true])", "invalid"),
            "free_takeover": ("run [(.takeover, ⟨.ownerPending true, 1, 0, none⟩)]", "invalid"),
            "budget_refill": ("run [(.advance, ⟨.settled, 2, 0, none⟩)]", "invalid"),
            "restart_reset": ("run [(.interrupt, initial)]", "invalid"),
            "missed_window": (
                "run (full.take 1 ++ [(.wait, ⟨.escalated true, 1, 2, none⟩)])", "invalid"),
            "fake_completion": ("run [(.wait, ⟨.settled, 1, 1, none⟩)]", "invalid"),
            "missing_timer": ("check cfg ⟨.ownerPending false, 1, 0, none⟩ []", "invalid"),
            "no_window": ("check {cfg with window := 0} initial []", "invalid"),
            "preloaded_transfer": ("check cfg {initial with receiver := some 30} []", "invalid"),
        }
        program = FIXTURE + "".join(f"#eval {expr}\n" for expr, _ in cases.values())
        (self.root / "Controls.lean").write_text(program, encoding="utf-8")
        lines = self.invoke("Controls.lean").splitlines()
        self.assertEqual(len(lines), len(cases), lines)
        for (name, (_, expected)), actual in zip(cases.items(), lines):
            with self.subTest(case=name):
                self.assertEqual(actual, f"{MODULE}.Verdict.{expected}")


if __name__ == "__main__":
    unittest.main()
