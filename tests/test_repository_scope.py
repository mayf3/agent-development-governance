"""Exercise the distributed scope CLI against isolated consumer trees."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".agents/tools/check_repository_scope.py"
CONFIG = ".agents/local/repository-scope.json"
OK = "OK roots=2 units=7 legacy=0 new=0 stale=0 resolved=0"


def charter(**changes):
    config = dict(
        schema_version=1, project="A dispatch kernel",
        responsibilities=[dict(id="dispatch", statement="generic dispatch"),
                          dict(id="entrypoints", statement="root entry files"),
                          dict(id="platform", statement="shared packages")],
        non_goals=["workbench steps"],
        scope_roots=[dict(path=".", kind="units"), dict(path="docs", kind="docs")],
        entrypoint_owner="entrypoints",
        units=[dict(path="src", owner="dispatch"), dict(path=".agents", owner="dispatch"),
               dict(path="README.md", owner="entrypoints"), dict(path="docs", owner="dispatch"),
               dict(path="docs/specs", owner="authority"), dict(path="docs/changes", owner="change"),
               dict(path="packages", owner="platform")],
        legacy=[])
    return {**config, **changes}


def owned(owner, *paths):
    return [dict(path=path, owner=owner) for path in paths]


def without_platform():
    return [r for r in charter()["responsibilities"] if r["id"] != "platform"]


FILES = ("src/a.py", "README.md", "docs/README.md", "docs/specs/x.md", "docs/changes/y.md",
         "packages/p/b.js")


class RepositoryScopeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "repo"
        for name in FILES:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("dispatch(config)\n", encoding="utf-8")
        self.policy = self.repo / CONFIG
        self.policy.parent.mkdir(parents=True)
        self.save()

    def save(self, config=charter(), where=None):
        (where or self.policy).write_text(json.dumps(config), encoding="utf-8")

    def touch(self, name, text="x\n"):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, code, *args, repo=None):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), ".", *map(str, args)],
                                cwd=repo or self.repo, capture_output=True, text=True, timeout=10)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        self.assertNotIn("Traceback", output)
        return output

    def clone(self, name):
        copy = self.repo.parent / name
        shutil.copytree(self.repo, copy)
        return copy

    def test_absent_skips_unless_required_and_invalid_never_skips(self):
        base = self.clone("base")
        self.policy.unlink()
        self.assertIn("SKIP", self.check(0))
        self.assertIn("the scope declaration is required", self.check(2, "--require-scope"))
        self.assertIn("the scope declaration is required", self.check(2, "--base", base))
        for invalid in ("", "[]", "{}", '{"schema_version":1,"schema_version":2}'):
            self.policy.write_text(invalid, encoding="utf-8")
            self.assertIn(CONFIG, self.check(2))
        self.save()
        bare = self.clone("bare")
        (bare / CONFIG).unlink()
        self.assertIn("expected an adopted scope", self.check(2, "--base", bare))

    def test_subdirectory_run_is_refused(self):
        (self.repo / ".git").mkdir()
        self.assertIn("run from the repository root", self.check(2, repo=self.repo / "src"))

    def test_clean_tree_passes_and_ignores_listed_names(self):
        self.assertIn(OK, self.check(0))
        self.assertIn("usage:", self.check(0, "--help"))
        self.touch(".DS_Store")
        self.assertIn(".DS_Store: NEW UNASSIGNED", self.check(1))
        self.save(charter(ignore=[".DS_Store"]))
        output = self.check(0)
        self.assertIn(OK, output)
        self.assertIn(".DS_Store: IGNORED", output)

    def test_new_child_needs_an_owner_even_inside_the_declaration_directory(self):
        self.touch("NOTES.md")
        output = self.check(1)
        self.assertIn("NOTES.md: NEW UNASSIGNED", output)
        self.assertIn("new=1", output)
        (self.repo / "tools").mkdir()
        self.assertIn("tools: NEW UNASSIGNED", self.check(1))
        self.save(charter(units=charter()["units"] + owned("dispatch", "tools"),
                          legacy=[dict(path="NOTES.md", reason="old note")]))
        self.assertIn("OK roots=2 units=8 legacy=1 new=0", self.check(0))

    def test_root_files_belong_to_the_entrypoint_owner(self):
        self.touch("INSTALL.md")
        self.save(charter(units=charter()["units"] + owned("dispatch", "INSTALL.md")))
        self.assertIn("INSTALL.md: NEW MISPLACED_ROOT_FILE", self.check(1))
        self.save(charter(units=charter()["units"] + owned("entrypoints", "INSTALL.md")))
        self.assertIn("OK roots=2 units=8", self.check(0))
        self.save(charter(units=owned("dispatch", "src", ".agents", "docs", "README.md")
                          + charter()["units"][4:] + owned("entrypoints", "INSTALL.md")))
        self.assertIn("README.md: NEW MISPLACED_ROOT_FILE", self.check(1))
        for changes in (dict(entrypoint_owner="nope"), {"entrypoint_owner": None}):
            with self.subTest(changes=changes):
                self.save(charter(**changes))
                self.assertIn(CONFIG, self.check(2))

    def test_content_inside_an_assigned_unit_is_not_census(self):
        self.touch("src/nested/deep/z.py")
        self.assertIn(OK, self.check(0))

    def test_docs_root_accepts_homes_and_index_only(self):
        self.touch("docs/DECISION-1.md")
        self.assertIn("docs/DECISION-1.md: NEW MISPLACED_DOC", self.check(1))
        (self.repo / "docs" / "random").mkdir()
        self.assertIn("docs/random: NEW MISPLACED_HOME", self.check(1))
        self.save(charter(units=charter()["units"] + owned("reference", "docs/random"),
                          legacy=[dict(path="docs/DECISION-1.md", reason="old decision")]))
        self.assertIn("OK roots=2 units=8 legacy=1 new=0", self.check(0))
        (self.repo / "docs" / "runbooks").mkdir()
        self.save(charter(units=charter()["units"] + owned("reference", "docs/random")
                          + owned("change", "docs/runbooks")))
        self.assertIn("a document kind has exactly one home", self.check(2))
        self.touch("docs/notes.md")
        self.save(charter(units=charter()["units"] + owned("reference", "docs/notes.md")))
        self.assertIn("a documentation home must be a directory", self.check(2))
        for changes in (dict(units=charter()["units"] + owned("reference", "docs/README.md")),
                        dict(legacy=[dict(path="docs/README.md", reason="index")])):
            with self.subTest(changes=changes):
                self.save(charter(**changes))
                self.assertIn("the documentation index", self.check(2))

    def test_a_legacy_directory_is_one_entry(self):
        self.touch("old/x.md")
        self.touch("old/nested/deep/y.md")
        self.save(charter(legacy=[dict(path="old", reason="old module")]))
        self.assertIn("OK roots=2 units=7 legacy=1 new=0 stale=0 resolved=0", self.check(0, "--require-scope"))
        self.touch("old/inside.md")
        self.assertIn("OK roots=2 units=7 legacy=1", self.check(0, "--require-scope"))  # inside is not censused
        self.touch("docs/old-guides/a.md")
        self.save(charter(legacy=[dict(path="old", reason="old module"), dict(path="docs/old-guides", reason="second home")]))
        self.assertIn("OK roots=2 units=7 legacy=2 new=0 stale=0 resolved=0", self.check(0, "--require-scope"))
        shutil.rmtree(self.repo / "old")
        self.assertIn("old: RESOLVED legacy entry", self.check(1, "--require-scope"))
        # A legacy directory may still be opened up as a checked location, item by item.
        shutil.rmtree(self.repo / "docs/old-guides")
        roots = charter()["scope_roots"] + [dict(path="docs/old-guides", kind="units")]
        self.touch("docs/old-guides/a.md")
        self.save(charter(scope_roots=roots, legacy=[dict(path="docs/old-guides", reason="second home")]))
        self.assertIn("docs/old-guides/a.md: NEW UNASSIGNED", self.check(1))
        self.save(charter(scope_roots=roots, legacy=[dict(path="docs/old-guides", reason="second home"),
                                                     dict(path="docs/old-guides/a.md", reason="old guide")]))
        self.assertIn("OK roots=3 units=7 legacy=2", self.check(0))
        shutil.rmtree(self.repo / "docs/old-guides")
        self.assertIn("scope root is missing: docs/old-guides", self.check(2))

    def test_reminders_do_not_fail(self):
        shutil.rmtree(self.repo / "packages")
        units = [u for u in charter()["units"] if u["path"] != "README.md"]
        self.save(charter(units=units + owned("guide", "docs/gone"),
                          legacy=[dict(path="README.md", reason="old entry"), dict(path="docs/old.md", reason="old")]))
        output = self.check(0)
        self.assertIn("packages: STALE declared unit is missing", output)
        self.assertIn("docs/gone: STALE declared unit is missing", output)
        self.assertIn("docs/old.md: RESOLVED legacy entry", output)
        self.assertIn("entrypoints: UNASSIGNED_RESPONSIBILITY has no unit", output)
        self.assertNotIn("platform: UNASSIGNED_RESPONSIBILITY", output)  # still declared, only stale
        self.assertIn("roots=2 units=7 legacy=2 new=0 stale=2 resolved=1", output)

    def test_stale_and_resolved_entries_must_leave_the_declaration(self):
        self.touch("NOTES.md")
        self.save(charter(legacy=[dict(path="NOTES.md", reason="old note")]))
        base = self.clone("base")
        (self.repo / "NOTES.md").unlink()
        shutil.rmtree(self.repo / "packages")
        self.assertIn("NOTES.md: RESOLVED legacy entry", self.check(0))  # drafting mode reminds only
        for args in (("--require-scope",), ("--base", base)):
            output = self.check(1, *args)
            self.assertIn("NOTES.md: RESOLVED legacy entry", output)
            self.assertIn("packages: STALE declared unit is missing", output)
        self.save(charter(units=[u for u in charter()["units"] if u["path"] != "packages"]))
        self.assertIn("OK roots=2 units=6 legacy=0 new=0 stale=0 resolved=0", self.check(0, "--require-scope", "--base", base))

    def test_base_rejects_added_debt_and_weakened_coverage(self):
        base = self.clone("base")
        self.touch("docs/DECISION-9.md")
        self.save(charter(legacy=[dict(path="docs/DECISION-9.md", reason="sneaky")]))
        self.assertIn("docs/DECISION-9.md: ADDED LEGACY", self.check(1, "--base", base))
        shutil.rmtree(self.repo / "packages")
        slim = charter()["units"][:4]  # children of the repository root only
        for changes, message in (
                (dict(scope_roots=[dict(path=".", kind="units")], units=slim), "cannot retire scope root docs"),
                (dict(scope_roots=[dict(path=".", kind="units"), dict(path="docs", kind="units")],
                      units=slim + owned("dispatch", "docs/specs", "docs/changes")), "cannot retype scope root docs"),
                (dict(ignore=[".DS_Store"]), "cannot expand ignore")):
            with self.subTest(message=message):
                self.save(charter(**changes))
                self.assertIn(message, self.check(2, "--base", base))
        self.assertIn("--base must be a separate", self.check(2, "--base", self.repo))

    def test_base_lets_an_emptied_scope_root_retire(self):
        base = self.clone("base")
        # Once the directory is gone, retiring the root removes nothing from the census.
        shutil.rmtree(self.repo / "docs")
        retired = dict(scope_roots=[dict(path=".", kind="units")],
                       units=[u for u in charter()["units"] if not u["path"].startswith("docs")])
        self.save(charter(**retired))
        output = self.check(0, "--require-scope", "--base", base)
        self.assertIn("docs: ROOT RETIRED, its directory is gone", output)
        self.assertIn("OK roots=1 units=4 legacy=0 new=0 stale=0 resolved=0", output)
        # A unit declared under the retired root is no longer a direct child of any scope root.
        self.save(charter(**{**retired, "units": retired["units"] + [dict(path="docs/specs", owner="authority")]}))
        self.assertIn("each unit must be a unique direct child of a scope root", self.check(2, "--require-scope", "--base", base))
        # A file where the directory was is an ordinary root file: owned by the entrypoint responsibility.
        self.touch("docs")
        self.save(charter(**retired))
        self.assertIn("docs: NEW UNASSIGNED", self.check(1, "--require-scope", "--base", base))
        self.save(charter(**{**retired, "units": retired["units"] + [dict(path="docs", owner="entrypoints")]}))
        self.assertIn("OK roots=1 units=5 legacy=0 new=0 stale=0 resolved=0", self.check(0, "--require-scope", "--base", base))
        # With the directory still present, dropping the root would let its children escape.
        (self.repo / "docs").unlink()
        shutil.copytree(base / "docs", self.repo / "docs")
        self.assertIn("cannot retire scope root docs in a ratchet check: its directory still exists",
                      self.check(2, "--base", base))
        # An empty directory that exists on disk is still present.
        shutil.rmtree(self.repo / "docs/specs")
        shutil.rmtree(self.repo / "docs/changes")
        (self.repo / "docs/README.md").unlink()
        self.assertIn("cannot retire scope root docs", self.check(2, "--base", base))

    def test_base_reports_tightening(self):
        base = self.clone("base")
        # A unit is re-judged as debt.
        self.save(charter(units=[u for u in charter()["units"] if u["path"] != "src"],
                          legacy=[dict(path="src", reason="now debt")]))
        output = self.check(0, "--base", base)
        self.assertIn("src: DEMOTED from dispatch to legacy", output)
        # Content inside a unit that is not a checked location is in scope through that unit.
        self.save(charter(scope_roots=charter()["scope_roots"] + [dict(path="src", kind="units")],
                          legacy=[dict(path="src/a.py", reason="now debt")]))
        self.assertIn("src/a.py: DEMOTED from inside src to legacy", self.check(0, "--base", base))
        # At a checked location every child is judged on its own: a new file there is added debt.
        self.touch("NOTES.md")
        self.save(charter(legacy=[dict(path="NOTES.md", reason="sneaky")]))
        self.assertIn("NOTES.md: ADDED LEGACY", self.check(1, "--base", base))
        (self.repo / "NOTES.md").unlink()
        # A responsibility may go when nothing is left under it.
        shutil.rmtree(self.repo / "packages")
        self.save(charter(responsibilities=without_platform(), units=[u for u in charter()["units"]
                          if u["path"] not in ("packages", "src")], legacy=[dict(path="src", reason="now debt")]))
        output = self.check(0, "--base", base)
        self.assertIn("platform: REMOVED RESPONSIBILITY", output)

    def test_base_judges_an_opened_legacy_directory_by_the_base_tree(self):
        self.touch("pkgdir/a.py")
        self.save(charter(legacy=[dict(path="pkgdir", reason="old package")]))
        base = self.clone("opened")
        roots = charter()["scope_roots"] + [dict(path="pkgdir", kind="units")]
        # A legacy directory may not grow, opened or not, declared or not.
        self.touch("pkgdir/b.py")
        self.assertIn("pkgdir/b.py: LEGACY GREW inside pkgdir", self.check(1, "--base", base))
        self.save(charter(scope_roots=roots, units=charter()["units"] + owned("dispatch", "pkgdir/b.py"),
                          legacy=[dict(path="pkgdir", reason="old package")]))
        self.assertIn("pkgdir/b.py: LEGACY GREW inside pkgdir", self.check(1, "--base", base))
        (self.repo / "pkgdir/b.py").unlink()
        # Item by item, the children stay debt: a split of the old entry, not added legacy.
        self.save(charter(scope_roots=roots, legacy=[dict(path="pkgdir", reason="old package"),
                                                     dict(path="pkgdir/a.py", reason="old module")]))
        self.assertIn("pkgdir/a.py: SPLIT from legacy pkgdir", self.check(0, "--base", base))
        # A child declared under a responsibility that already existed is laundering.
        self.save(charter(scope_roots=roots, units=charter()["units"] + owned("dispatch", "pkgdir/a.py"),
                          legacy=[dict(path="pkgdir", reason="old package")]))
        self.assertIn("pkgdir/a.py: RECLASSIFIED under an existing responsibility", self.check(1, "--base", base))
        # Under a responsibility added in the same change it is an amendment the reviewer reads.
        self.save(charter(scope_roots=roots,
                          responsibilities=charter()["responsibilities"] + [dict(id="install", statement="installer")],
                          units=charter()["units"] + owned("install", "pkgdir/a.py"),
                          legacy=[dict(path="pkgdir", reason="old package")]))
        self.assertIn("pkgdir/a.py: RECLASSIFIED under the added responsibility install", self.check(0, "--base", base))
        shutil.rmtree(self.repo / "pkgdir")

    def test_base_sees_a_legacy_file_turned_into_a_directory_and_a_directory_symlink(self):
        self.touch("old.sh")
        self.save(charter(legacy=[dict(path="old.sh", reason="old script")]))
        base = self.clone("replaced")
        (self.repo / "old.sh").unlink()
        self.touch("old.sh/inside.py")
        self.assertIn("old.sh: LEGACY FILE REPLACED BY A DIRECTORY", self.check(1, "--base", base))
        (self.repo / "old.sh/inside.py").unlink()
        (self.repo / "old.sh").rmdir()
        self.touch("old.sh")
        self.assertIn("OK roots=2", self.check(0, "--base", base))  # restored
        # A symbolic link to a directory inside a legacy directory is growth too.
        shutil.rmtree(self.repo / "packages")
        self.touch("packages/p/b.js")
        self.save(charter(units=[u for u in charter()["units"] if u["path"] != "packages"],
                          legacy=[dict(path="old.sh", reason="old script"), dict(path="packages", reason="old package")]))
        base = self.clone("linked")
        (self.repo / "packages/link").symlink_to(self.repo / "src")
        self.assertIn("packages/link: LEGACY GREW inside packages", self.check(1, "--base", base))

    def test_base_requires_presence_for_a_demotion(self):
        shutil.rmtree(self.repo / "packages")
        units = [u for u in charter()["units"] if u["path"] != "packages"]
        self.save(charter(units=units))
        base = self.clone("present")
        roots = charter()["scope_roots"] + [dict(path="src", kind="units")]
        # Content absent from the base tree cannot be a demotion, wherever it is registered.
        self.touch("src/new.py")
        self.save(charter(scope_roots=roots, units=[u for u in units if u["path"] != "src"],
                          legacy=[dict(path="src/new.py", reason="claims to be old")]))
        output = self.check(1, "--base", base)
        self.assertIn("src/new.py: ADDED LEGACY", output)
        (self.repo / "src/new.py").unlink()
        # A unit demoted to debt while one of its children is declared as a unit: reported, not expansion.
        self.save(charter(scope_roots=roots, units=[u for u in units if u["path"] != "src"]
                          + owned("platform", "src/a.py"), legacy=[dict(path="src", reason="now debt")]))
        output = self.check(0, "--base", base)
        self.assertIn("src: DEMOTED from dispatch to legacy", output)
        self.assertIn("src/a.py: OPENED from inside src", output)

    def test_base_decides_redeclared_debt_and_owner_changes(self):
        self.touch("tools/old.sh")
        roots = charter()["scope_roots"] + [dict(path="tools", kind="units")]
        self.save(charter(scope_roots=roots, legacy=[dict(path="tools/old.sh", reason="old script")]))
        base = self.clone("base")
        # Laundering: the responsibility already existed when the item was judged out of scope.
        self.save(charter(scope_roots=roots, units=charter()["units"] + owned("dispatch", "tools", "tools/old.sh")))
        self.assertIn("tools/old.sh: RECLASSIFIED under an existing responsibility", self.check(1, "--base", base))
        # Legitimising: a new responsibility is a charter amendment that the reviewer reads.
        self.save(charter(scope_roots=roots,
                          responsibilities=charter()["responsibilities"] + [dict(id="install", statement="installer")],
                          units=charter()["units"] + owned("dispatch", "tools") + owned("install", "tools/old.sh")))
        output = self.check(0, "--base", base)
        self.assertIn("install: ADDED RESPONSIBILITY", output)
        self.assertIn("tools/old.sh: RECLASSIFIED under the added responsibility install", output)
        self.assertIn("CHARTER TEXT CHANGED", output)
        self.assertNotIn("ADDED LEGACY", output)
        # A root file leaves the ledger by moving, or under an amended owner of the root files.
        shutil.rmtree(self.repo / "tools")
        self.touch("NOTES.md")
        self.save(charter(legacy=[dict(path="NOTES.md", reason="stray note")]))
        base = self.clone("stray")
        self.save(charter(units=charter()["units"] + owned("entrypoints", "NOTES.md")))
        self.assertIn("NOTES.md: RECLASSIFIED under an existing responsibility", self.check(1, "--base", base))
        units = [dict(path="README.md", owner="platform") if u["path"] == "README.md" else u
                 for u in charter()["units"]]
        self.save(charter(entrypoint_owner="platform", units=units + owned("platform", "NOTES.md")))
        output = self.check(0, "--base", base)
        self.assertIn("NOTES.md: RECLASSIFIED under the amended entry-point owner platform", output)
        self.assertIn("README.md: OWNER CHANGED", output)
        # Only a root file may follow a changed entry-point owner.
        self.touch("tools/late.sh")
        roots = charter()["scope_roots"] + [dict(path="tools", kind="units")]
        self.save(charter(scope_roots=roots, units=charter()["units"] + owned("dispatch", "tools"),
                          legacy=[dict(path="tools/late.sh", reason="late")]))
        late = self.clone("late")
        self.save(charter(scope_roots=roots, entrypoint_owner="platform",
                          units=[dict(path="README.md", owner="platform") if u["path"] == "README.md" else u
                                 for u in charter()["units"]] + owned("dispatch", "tools") + owned("platform", "tools/late.sh")))
        self.assertIn("tools/late.sh: RECLASSIFIED under an existing responsibility", self.check(1, "--base", late))
        shutil.rmtree(self.repo / "tools")
        # Changing the owner of an in-scope unit is reported, not failed.
        (self.repo / "NOTES.md").unlink()
        self.save(charter(units=owned("platform", "src") + charter()["units"][1:]))
        output = self.check(0, "--base", base)
        self.assertIn("src: OWNER CHANGED", output)
        self.assertNotIn("CHARTER TEXT CHANGED", output)

    def test_symlinks_are_rejected(self):
        self.save(charter(scope_roots=charter()["scope_roots"] + [dict(path="link", kind="units")]))
        (self.repo / "link").symlink_to(self.repo / "src", target_is_directory=True)
        self.assertIn("symlink inside the checked path", self.check(2))
        self.save()
        (self.repo / "link").unlink()
        real = self.touch("REAL.md", "entry\n")
        (self.repo / "README.md").unlink()
        (self.repo / "README.md").symlink_to(real)
        self.assertIn("symlink is not allowed for a declared entry or the documentation index: README.md",
                      self.check(2))
        (self.repo / "README.md").unlink()
        (self.repo / "README.md").write_text("entry\n", encoding="utf-8")
        (self.repo / "docs" / "README.md").unlink()
        (self.repo / "docs" / "README.md").symlink_to(real)
        self.assertIn("symlink is not allowed for a declared entry or the documentation index: docs/README.md",
                      self.check(2))

    def test_repository_charter_is_clean(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("check_repository_scope", SCRIPT)
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)
        _, roots, owners, debt, _, _, entrypoint, present = checker.read(ROOT)
        self.assertEqual(checker.violations(roots, present, owners, debt, entrypoint), {})

    def test_protocol_schema_and_checker_travel_together(self):
        import importlib.util
        from tools import build_manifest
        for path in (".agents/protocol/REPOSITORY_SCOPE_V1.md",
                     ".agents/schemas/repository-scope.schema.json",
                     ".agents/tools/check_repository_scope.py"):
            self.assertIn(path, build_manifest.DISTRIBUTED_PATHS)
        spec = importlib.util.spec_from_file_location("check_repository_scope", SCRIPT)
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)
        schema = json.loads((ROOT / ".agents/schemas/repository-scope.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["$defs"]["doc_kinds"]["enum"], list(checker.DOC_KINDS))
        self.assertEqual(sorted(schema["required"]), sorted(checker.REQUIRED))
        self.assertEqual(schema["properties"]["schema_version"]["const"], 1)
        for name in ("PREFLIGHT", "REVIEW"):
            text = (ROOT / f".agents/skills/spec-governance/modes/{name}.md").read_text(encoding="utf-8")
            self.assertIn("protocol/REPOSITORY_SCOPE_V1.md", text)
        protocol = (ROOT / ".agents/protocol/REPOSITORY_SCOPE_V1.md").read_text(encoding="utf-8")
        source = (ROOT / "formal/RepositoryScopeAndPlacement.lean").read_text(encoding="utf-8")
        for theorem in ("denylist_sound_iff_covers_complement", "content_within_initial_charter",
                        "root_docs_bounded", "debt_never_grows", "ratchet_step_iff_no_added_debt"):
            self.assertIn(theorem, protocol)
            self.assertIn(f"theorem {theorem}", source)

    def test_spec_binds_contracts_to_acceptances(self):
        spec = (ROOT / "docs/specs/AGENT_REPOSITORY_SCOPE_V1.md").read_text(encoding="utf-8")
        contracts = re.findall(r"^### (CTR-RS-\d{3})", spec, re.M)
        self.assertEqual(contracts, [f"CTR-RS-{n:03d}" for n in range(1, 7)])
        covered = set()
        for match in re.finditer(r"^### ACC-RS-\d{3}.*?(?=^### |\Z)", spec, re.M | re.S):
            covered |= set(re.findall(r"CTR-RS-\d{3}", match.group(0)))
        self.assertEqual(covered, set(contracts))
        for n in range(1, 7):
            self.assertIn(f"CTR-RS-{n:03d}", (ROOT / ".agents/protocol/REPOSITORY_SCOPE_V1.md").read_text(encoding="utf-8"))
        index = (ROOT / "docs/specs/README.md").read_text(encoding="utf-8")
        self.assertRegex(index, r"\|\s*\[`AGENT_REPOSITORY_SCOPE_V1`]\(AGENT_REPOSITORY_SCOPE_V1\.md\)")


if __name__ == "__main__":
    unittest.main()
