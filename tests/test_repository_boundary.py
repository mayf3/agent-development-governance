"""Exercise the distributed CLI against isolated consumer trees."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".agents/tools/check_repository_boundary.py"
CONFIG = ".agents/local/repository-boundary.json"
RULE = r"TEAM_[0-9]+"
HIT = dict(path="src/app.py", pattern=RULE, line_sha256=sha256(b"TEAM_1").hexdigest(), count=1)


class RepositoryBoundaryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "repo"
        self.base = self.repo.parent / "base"
        self.source = self.repo / HIT["path"]
        self.source.parent.mkdir(parents=True)
        self.source.write_text("dispatch(config)\n", encoding="utf-8")
        self.policy = self.repo / CONFIG
        self.policy.parent.mkdir(parents=True)
        self.config = dict(schema_version=1, layer=1, owns=["dispatch"], non_goals=["installation"],
                           forbidden_patterns=[RULE], scan_paths=["src/"], legacy_ratchet=[])

    def save(self, **changes):
        self.policy.write_text(json.dumps({**self.config, **changes}), encoding="utf-8")

    def check(self, code, *args):
        result = subprocess.run([sys.executable, "-ISB", str(SCRIPT), ".", *map(str, args)],
                                cwd=self.repo, capture_output=True, text=True, timeout=10)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn(str(self.repo.parent), output)
        return output

    def test_absent_skips_but_invalid_never_skips(self):
        self.assertIn("SKIP", self.check(0))
        self.assertIn("REQUIRED_GATE_FAILURE", self.check(2, "--require-boundary"))
        self.check(2, "--inventory")
        self.check(2, "--invalid", self.repo)
        self.check(2, "--base", self.base)
        for invalid in ("", "[]", "{}", '{"layer":1,"layer":2}'):
            self.policy.write_text(invalid, encoding="utf-8")
            self.assertIn(CONFIG, self.check(2))

    def test_clean_overlap_and_automatic_specs(self):
        self.save(scan_paths=["src", "src/app.py"])
        self.assertIn("OK files=1 legacy=0 new=0", self.check(0))
        spec = self.repo / "docs/specs/nested/plan.md"
        spec.parent.mkdir(parents=True)
        spec.write_text("title\n示例 TEAM_5\n", encoding="utf-8")
        output = self.check(1)
        self.assertIn("docs/specs/nested/plan.md:2:4: NEW forbidden_patterns[0]", output)
        self.assertIn("BOUNDARY_VIOLATION files=2", output)
        self.assertNotIn("TEAM_5", output)

    def test_same_file_line_drift_passes_with_and_without_base(self):
        self.source.write_text("TEAM_1\n", encoding="utf-8")
        self.save(legacy_ratchet=[HIT])
        shutil.copytree(self.repo, self.base)
        self.source.write_text("\n\nTEAM_1\n", encoding="utf-8")
        self.assertIn("OK files=1 legacy=1 new=0 resolved=0", self.check(0))
        self.assertIn("OK files=1 legacy=1 new=0 resolved=0", self.check(0, "--base", self.base))

    def test_shrinking_is_read_only_and_partial_shrink_prevents_revival(self):
        self.source.write_text("TEAM_1\nTEAM_1\n", encoding="utf-8")
        self.save(legacy_ratchet=[dict(HIT, count=2)])
        shutil.copytree(self.repo, self.base)
        self.assertIn("legacy=2 new=0", self.check(0))
        self.source.write_text("TEAM_1\n", encoding="utf-8")
        output = self.check(1, "--base", self.base)
        self.assertIn("BOUNDARY_VIOLATION", self.check(1, "--require-boundary"))
        self.assertIn("src/app.py: RESOLVED forbidden_patterns[0] (registered=2 actual=1", output)
        self.assertEqual(self.policy.read_bytes(), (self.base / CONFIG).read_bytes())
        self.save(legacy_ratchet=[HIT])
        self.assertIn("resolved=0", self.check(0, "--base", self.base))
        shutil.copyfile(self.policy, self.base / CONFIG)
        self.source.write_text("TEAM_1\nTEAM_1\n", encoding="utf-8")
        self.assertIn("src/app.py:2:1: NEW", self.check(1, "--base", self.base))
        self.save(legacy_ratchet=[dict(HIT, count=2)])
        self.assertIn("ADDED EXCEPTION forbidden_patterns[0] (+1)", self.check(1, "--base", self.base))

    def test_count_cannot_cover_copy_substitution_or_cross_file_move(self):
        self.save(legacy_ratchet=[HIT])
        for text, where in (("TEAM_1 TEAM_1", "1:8"), ("TEAM_2", "1:1"), ("run(TEAM_1)", "1:5")):
            with self.subTest(text=text):
                self.source.write_text(text, encoding="utf-8")
                self.assertIn(f"src/app.py:{where}: NEW", self.check(1))
        self.source.write_text("TEAM_1\n", encoding="utf-8")
        self.source.rename(self.source.with_name("other.py"))
        self.assertIn("src/other.py:1:1: NEW", self.check(1))

    def test_cannot_self_register_or_revive_a_resolved_hit(self):
        self.save()
        shutil.copytree(self.repo, self.base)
        self.save(legacy_ratchet=[HIT])
        self.source.write_text("TEAM_1", encoding="utf-8")
        self.assertIn("ADDED EXCEPTION", self.check(1, "--base", self.base))
        shutil.copyfile(self.policy, self.base / CONFIG)
        self.assertIn("src/app.py:1:1: NEW", self.check(1, "--base", self.base))

    def test_cannot_disable_adopted_boundary(self):
        self.save()
        shutil.copytree(self.repo, self.base)
        self.check(2, "--base", self.repo)
        self.save(forbidden_patterns=["something_else"])
        self.check(2, "--base", self.base)
        self.save(scan_paths=["src/app.py"])
        self.check(2, "--base", self.base)
        for delta in (dict(layer=2), dict(owns=["other"]), dict(non_goals=["other"]),
                      dict(forbidden_patterns=[RULE, "other"])):
            self.save(**delta)
            self.check(2, "--base", self.base)
        self.policy.unlink()
        self.check(2, "--base", self.base)
        self.save()
        (self.base / CONFIG).unlink()
        self.check(2, "--base", self.base)

    def test_read_only_inventory_is_stable_and_never_a_gate(self):
        self.save()
        original = self.policy.read_bytes()
        text = "前缀 TEAM_1 TEAM_2"
        self.source.write_bytes(f"{text}\r\n{text}\nTEAM_1".encode())
        inventory = self.check(0, "--inventory")
        self.assertNotIn("TEAM_1", inventory)
        self.assertEqual(self.policy.read_bytes(), original)
        self.assertEqual(inventory, self.check(0, "--inventory"))
        expected = [HIT, dict(HIT, count=4, line_sha256=sha256(text.encode()).hexdigest())]
        self.assertEqual(json.loads(inventory), sorted(expected, key=lambda r: r["line_sha256"]))
        self.check(2, "--inventory", "--require-boundary")
        self.check(2, "--inventory", "--base", self.base)
        self.save(legacy_ratchet=json.loads(inventory))
        self.assertIn("legacy=5", self.check(0, "--require-boundary"))

    def test_candidate_cannot_trade_one_exception_for_another(self):
        self.source.write_text("TEAM_1", encoding="utf-8")
        self.save(legacy_ratchet=[HIT])
        shutil.copytree(self.repo, self.base)
        self.source.write_text("TEAM_2", encoding="utf-8")
        self.save(legacy_ratchet=json.loads(self.check(0, "--inventory")))
        self.assertIn("ADDED EXCEPTION", self.check(1, "--base", self.base))

    def test_adding_scope_does_not_grant_an_allowance(self):
        self.save()
        shutil.copytree(self.repo, self.base)
        (self.repo / "new.py").write_text("TEAM_1", encoding="utf-8")
        self.save(scan_paths=["src/", "new.py"])
        self.assertIn("new.py:1:1: NEW", self.check(1, "--base", self.base))

    def test_ignore_dirs_skips_binary_caches_and_cannot_expand_against_base(self):
        cache = self.repo / "src/__pycache__"
        cache.mkdir()
        (cache / "x.pyc").write_bytes(b"\xff\xfe")
        (self.repo / "src/.DS_Store").write_bytes(b"\xff")
        self.save()
        self.check(2)
        self.save(ignore_dirs=["__pycache__", ".DS_Store"])
        self.assertIn("OK files=1 legacy=0 new=0", self.check(0))
        shutil.copytree(self.repo, self.base)
        self.save(ignore_dirs=["__pycache__", ".DS_Store", "dist"])
        self.check(2, "--base", self.base)

    def test_invalid_structure_and_unscannable_paths(self):
        for key, values in {
            "schema_version": [True, 2], "layer": [False, -1, 4, "1"], "extra": [1],
            "owns": [[], [" "]], "non_goals": ["x", [1]], "forbidden_patterns": [[], ["("], ["x*"]],
            "scan_paths": [[], [".."], ["/src"], ["missing"], ["src/app.py/"], ["src/../src"]],
            "ignore_dirs": ["x", [""], ["a/b"], [".."], ["x", "x"], ["dist/"], [[]]],
            "legacy_ratchet": [{}, [{}], [HIT, HIT], [dict(HIT, count=0)], [dict(HIT, count=-1)],
                               [dict(HIT, count=True)], [dict(HIT, count="1")],
                               [dict(HIT, line=1)], [dict(HIT, pattern="other")],
                               [dict(HIT, path="../app.py")], [dict(HIT, line_sha256="A"*64)],
                               [dict(HIT, pattern=[])], [dict(HIT, line_sha256="00")]],
        }.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.save(**{key: value})
                    self.check(2)

    def test_no_silent_omission_of_unreadable_or_linked_content(self):
        self.save(scan_paths=[".agents/"])
        self.check(2)
        self.save(ignore_dirs=["app.py"])
        self.assertIn("empty boundary scope", self.check(2))
        self.save(scan_paths=[".git/config"])
        self.assertIn("invalid relative path", self.check(2))
        self.source.write_text("TEAM_1")
        self.save(forbidden_patterns=["(?=TEAM)"])
        self.check(2)
        self.save()
        self.source.write_bytes(b"\0a")
        self.check(2)
        self.source.write_bytes(b"\xff")
        self.check(2)
        self.source.unlink()
        self.source.symlink_to(self.policy)
        self.check(2)
        self.policy.unlink()
        self.policy.symlink_to("missing")
        self.check(2)

    def test_blocks_symlinked_parent_and_untrusted_base(self):
        self.save()
        shutil.copytree(self.repo, self.base)
        directory = self.source.parent
        self.source.unlink()
        directory.rmdir()
        directory.symlink_to(self.base / "src", target_is_directory=True)
        self.check(2, "--base", self.base)
        link = self.repo.parent / "linked"
        link.symlink_to(self.base, target_is_directory=True)
        self.assertIn("missing repository", self.check(2, "--base", link))

    def test_distribution_includes_protocol_schema_and_checker_only_as_shared_assets(self):
        manifest = json.loads((ROOT / "distribution/manifest.json").read_text(encoding="utf-8"))
        paths = {item["path"] for item in manifest["files"]}
        self.assertTrue({".agents/protocol/REPOSITORY_BOUNDARY_V1.md",
                         ".agents/schemas/repository-boundary.schema.json",
                         SCRIPT.relative_to(ROOT).as_posix()} <= paths)
        self.assertNotIn(CONFIG, paths)


if __name__ == "__main__":
    unittest.main()
