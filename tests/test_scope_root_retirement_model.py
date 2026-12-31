"""Compile and audit Module 27 with an installed Lean toolchain. Skips when none is installed."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

FORMAL = Path(__file__).resolve().parents[1] / "formal"
MODULE = "ScopeRootRetirement"
SOURCE = FORMAL / f"{MODULE}.lean"
# Core-only proofs maintained against the oldest and the newest supported toolchains.
SUPPORTED = ("4.19.0", "4.36.0")
THEOREMS = ("mem_census_cons", "census_retire_empty", "census_retire_loses_child")
# Each line evaluates one model decision; the expected values mirror the checker's cases.
EVAL = """
import ScopeRootRetirement
open ScopeRootRetirement
def kids : String → List String
  | "a" => ["x"]
  | "b" => []
  | "c" => ["y", "x"]
  | _ => []
def kidsFull : String → List String
  | "a" => ["x"]
  | "b" => ["y"]
  | "c" => ["y", "x"]
  | _ => []
#eval census kids ["a", "b", "c"]
#eval census kids ["a", "c"]
#eval decide (census kids ["a", "c"] = census kids ["a", "b", "c"])
#eval census kidsFull ["a", "c"]
#eval decide (census kidsFull ["a", "c"] = census kidsFull ["a", "b", "c"])
#eval decide (("b", "y") ∈ census kidsFull ["a", "b", "c"])
#eval decide (("b", "y") ∈ census kidsFull ["a", "c"])
"""
EXPECTED = ['[("a", "x"), ("c", "y"), ("c", "x")]', '[("a", "x"), ("c", "y"), ("c", "x")]', "true",
            '[("a", "x"), ("c", "y"), ("c", "x")]', "false", "true", "false"]


def lean_command():
    """Use an installed supported toolchain without triggering a download."""
    elan = shutil.which("elan")
    if elan:
        installed = subprocess.check_output([elan, "toolchain", "list"], text=True, timeout=15)
        for version in SUPPORTED:
            if any(line.split()[:1] == [f"leanprover/lean4:v{version}"] for line in installed.splitlines()):
                return [elan, "run", f"leanprover/lean4:v{version}", "--", "lean"]
    lean = shutil.which("lean")
    if lean:
        version = subprocess.check_output([lean, "--version"], text=True, timeout=15)
        if any(f"version {v}," in version for v in SUPPORTED):
            return [lean]
    raise unittest.SkipTest(f"requires an installed Lean {SUPPORTED}, no proof checked")


class ScopeRootRetirementModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lean = lean_command()
        tmp = tempfile.TemporaryDirectory(prefix="retirement-model-")
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.env = {**os.environ, "LEAN_PATH": tmp.name}
        shutil.copyfile(SOURCE, cls.root / SOURCE.name)
        cls.invoke("-DwarningAsError=true", "-o", f"{MODULE}.olean", SOURCE.name)

    @classmethod
    def invoke(cls, *args):
        result = subprocess.run([*cls.lean, *args], env=cls.env, cwd=cls.root, timeout=120, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode:
            raise AssertionError(result.stdout)
        return result.stdout

    def test_source_has_no_sorry_or_custom_axiom(self):
        text = re.sub(r"/-.*?-/|(--).*(?:\n|$)", "", SOURCE.read_text(encoding="utf-8"), flags=re.DOTALL)
        self.assertNotRegex(text, r"\bsorry\b")
        self.assertNotRegex(text, r"^\s*axiom\b", re.M)
        self.assertNotRegex(text, r"^import\b", re.M)
        for theorem in THEOREMS:
            self.assertIn(f"theorem {theorem}", text)

    def test_named_theorems_have_only_standard_axioms(self):
        program = f"import {MODULE}\n" + "".join(f"#print axioms {MODULE}.{t}\n" for t in THEOREMS)
        (self.root / "Audit.lean").write_text(program, encoding="utf-8")
        output = self.invoke("Audit.lean")
        for theorem in THEOREMS:
            with self.subTest(theorem=theorem):
                match = re.search(rf"'{MODULE}\.{theorem}' (?:does not depend on any axioms"
                                  r"|depends on axioms:\s*\[([^\]]*)\])", output)
                self.assertIsNotNone(match, output)
                axioms = {x.strip() for x in (match[1] or "").split(",") if x.strip()}
                self.assertLessEqual(axioms, {"propext", "Quot.sound", "Classical.choice"})

    def test_model_decisions_match_the_checker_cases(self):
        (self.root / "Cases.lean").write_text(EVAL, encoding="utf-8")
        output = [line.strip() for line in self.invoke("Cases.lean").splitlines() if line.strip()]
        self.assertEqual(output, EXPECTED)


if __name__ == "__main__":
    unittest.main()
