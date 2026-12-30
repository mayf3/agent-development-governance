"""Compile and audit Module 26 with an installed Lean toolchain. Skips when none is installed."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

FORMAL = Path(__file__).resolve().parents[1] / "formal"
MODULE = "RepositoryScopeAndPlacement"
SOURCE = FORMAL / f"{MODULE}.lean"
# Core-only proofs maintained against the oldest and the newest supported toolchains.
SUPPORTED = ("4.19.0", "4.37.1", "4.36.0")
THEOREMS = (
    "within_mono", "scoped_admit", "scoped_remove", "scoped_amend", "scoped_step", "scoped_run",
    "run_charter_eq", "content_within_initial_charter", "undeclared_unit_rejected",
    "undeclared_never_admitted", "amend_then_admit", "denylist_sound_iff_covers_complement",
    "denylist_admits_unenumerated_concern", "no_two_cycle", "path_lowers", "no_cycle",
    "pure_invariant", "special_not_invariant", "root_docs_are_entrypoints", "nodup_mem_length_le",
    "root_docs_bounded", "debt_never_grows", "no_new_debt", "ratchet_step_iff_no_added_debt",
)
# Each line evaluates one model decision; the expected values mirror the checker's cases.
EVAL = """
import RepositoryScopeAndPlacement
open RepositoryScopeAndPlacement
def C : Charter String := fun c => c == "dispatch"
#eval within C ⟨"core", ["dispatch"]⟩
#eval within C ⟨"core", ["dispatch", "retry"]⟩
#eval within C ⟨"new", ["business"]⟩
#eval within C ⟨"new", []⟩
#eval within (amend { charter := C, units := [] } "business").charter ⟨"new", ["business"]⟩
#eval passesDenylist (fun c => c == "port") ⟨"new", ["business"]⟩
#eval (decideSpecial "game" ⟨3, ["game"]⟩, decideSpecial "game" ⟨3, ["podcast"]⟩, decidePure ⟨3, ["game"]⟩)
#eval (RootDocs [⟨.entrypoint, ".", "README.md"⟩, ⟨.decision, "docs/decisions", "d.md"⟩, ⟨.change, ".", "BRIEF.md"⟩]).map Doc.name
#eval ((⟨.decision, "docs", "d.md"⟩ : Doc).parent == home .decision, (⟨.entrypoint, ".", "README.md"⟩ : Doc).parent == home .entrypoint)
#eval (decide ((⟨.entrypoint, ".", "README.md"⟩ : Doc).name ∈ entrypointNames), decide ((⟨.change, ".", "BRIEF.md"⟩ : Doc).name ∈ entrypointNames))
#eval addedDebt ["a", "b"] ["b", "c", "a"]
#eval addedDebt ["a", "b"] ["a", "b"]
"""
EXPECTED = ["true", "false", "false", "true", "true", "true", "(1, 6, 6)",
            '["README.md", "BRIEF.md"]', "(false, true)", "(true, false)", '["c"]', "[]"]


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


class RepositoryScopeModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lean = lean_command()
        tmp = tempfile.TemporaryDirectory(prefix="scope-model-")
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
