"""Synthetic transfers. Do not put private samples into failures or the fixture."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".agents/tools"


class TransferTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0")
        self.git("init", "-q", "-b", "main")
        self.base = self.commit("root")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", self.repo, "-c", "user.name=Fixture",
             "-c", "user.email=test@example.invalid", "-c", "core.hooksPath=" + os.devnull,
             *args], env=self.env, text=True, timeout=20).strip()

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "--allow-empty", "-qm", msg)
        return self.git("rev-parse", "HEAD")

    def command(self, name, result, *args, repo=None):
        p = subprocess.run([sys.executable, "-IB", TOOLS / name, repo or self.repo, *args],
                           env=self.env, capture_output=True, timeout=30)
        self.assertEqual(p.returncode, result)
        for value in (str(self.repo), "anonymous-fixture", "contact.test"):
            self.assertNotIn(value.encode(), p.stdout + p.stderr)
        if result == 2:
            self.assertFalse(p.stdout)
            return
        self.assertFalse(p.stderr)
        return json.loads(p.stdout)

    def transfer(self, result, *args, repo=None):
        return self.command("review_transfer.py", result, *args, repo=repo)

    def test_same_tree_different_transfer(self):
        f = self.repo / "anonymous-fixture"
        f.write_text("placeholder" + "@contact.test")
        self.commit("add fixture")
        f.unlink()
        self.commit("remove fixture")
        self.assertEqual(self.git("rev-parse", "HEAD^{tree}"),
                         self.git("rev-parse", self.base + "^{tree}"))
        prior = self.transfer(0, "--base", self.base, "--head", self.base)
        self.assertEqual(prior["commits"], 0)
        self.assertTrue(prior["human_review_required"])
        changed = self.transfer(1, "--base", self.base)
        self.assertEqual(changed["commits"], 2)
        self.assertEqual(changed["hints"], {"blob_contact": 1})
        self.assertTrue(changed["human_review_required"])
        self.assertEqual(self.transfer(1, "--full-history")["commits"], 3)

    def test_exclude_unresolved_material_and_rebuild_from_reviewed_base(self):
        draft = self.repo / "anonymous-fixture"
        draft.write_text("sample" + "@contact.test")
        flagged = self.commit("synthetic original")
        self.assertEqual(self.transfer(1, "--base", self.base)["hints"], {"blob_contact": 1})
        self.git("checkout", "-qb", "fresh", self.base)
        draft.write_text("synthetic role")
        clean = self.commit("isolated replacement")
        result = self.transfer(0, "--base", self.base, "--head", clean)
        self.assertTrue(result["human_review_required"])
        self.assertEqual(result["blobs"], 1)
        # A separately transferred ref would still expose its own history.
        self.assertEqual(self.transfer(1, "--base", self.base, "--head", flagged)["hints"],
                         {"blob_contact": 1})

    def test_pattern_review_can_miss_a_unique_combination(self):
        pairs = [("slot-a", "group-a"), ("slot-a", "group-b"), ("slot-b", "group-a")]
        chosen = pairs[0]
        for index, item in enumerate(chosen):
            self.assertEqual(sum(p[index] == item for p in pairs), 2)
        self.assertEqual(pairs.count(chosen), 1)
        (self.repo / "anonymous-fixture").write_text(json.dumps(chosen))
        self.commit("synthetic attributes only")
        result = self.transfer(0, "--base", self.base)
        self.assertFalse(result["hints"])
        self.assertTrue(result["human_review_required"])

    def test_merge_parent_path_message_and_resolution(self):
        self.git("checkout", "-qb", "side")
        sample = self.repo / ("anonymous-fixture" + "@contact.test")
        sample.write_text("ordinary")
        self.commit("anonymous-fixture" + "@contact.test")
        self.git("checkout", "-q", "main")
        self.git("merge", "--quiet", "--no-ff", "--no-commit", "side")
        (self.repo / "merged").write_text("/" + "Users/" + "anonymous-fixture/work")
        self.commit("merge")
        observed = self.transfer(1, "--base", self.base)
        self.assertEqual(observed["hints"], {"commit_contact": 1, "path_contact": 1,
                                             "blob_home_path": 1})

    def test_unread_material_cannot_look_clean(self):
        (self.repo / "opaque").write_bytes(b"\0data")
        (self.repo / "large").write_bytes(b"x" * (1024 * 1024 + 1))
        (self.repo / "pointer").write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
        self.commit("oversize, binary and pointer")
        report = self.transfer(1, "--base", self.base)
        self.assertEqual(report["uninspected"], {"blob_oversize": 1, "blob_opaque": 1,
                                                 "blob_external_payload": 1})
        self.assertFalse(report["hints"])

    def test_invalid_ancestry_missing_objects_and_shallow_history(self):
        child = self.commit("more")
        self.transfer(2, "--base", child, "--head", self.base)
        self.transfer(2, "--base", "anonymous-fixture")
        self.transfer(2, "--base", "")
        shallow = self.repo / "shallow"
        self.git("clone", "-q", "--depth=1", self.repo.as_uri(), str(shallow))
        self.transfer(2, "--full-history", repo=shallow)

    def test_uninitialized_project_cannot_select_parent(self):
        (self.repo / "parent").write_text("unrelated")
        self.commit("parent content")
        child = self.repo / "anonymous-fixture"
        child.mkdir()
        self.command("repository_layout.py", 2, "--counts-only", repo=child)
        self.transfer(2, "--full-history", repo=child)
        self.assertEqual(self.command("repository_layout.py", 0, "--counts-only")["files"], 1)
        self.assertEqual(self.transfer(0, "--full-history")["commits"], 2)
        self.git("-C", str(child), "init", "-q", "-b", "main")
        self.git("-C", str(child), "commit", "--allow-empty", "-qm", "empty")
        self.assertEqual(self.command("repository_layout.py", 0, "--counts-only", repo=child)["files"], 0)
        self.assertEqual(self.transfer(0, "--full-history", repo=child)["commits"], 1)

    def test_name_free_layout_summary(self):
        folder = self.repo / "anonymous-fixture"
        folder.mkdir()
        for i in range(21):
            (folder / f"{i}.md").touch()
        self.commit("synthetic directory")
        result = self.command("repository_layout.py", 0, "--counts-only", "--base", self.base)
        self.assertEqual(result["signals"]["wide"], 1)
        self.assertEqual(result["changes"], {"added": 4})
        self.assertNotIn("head", result)
        self.assertNotIn("hotspots", result)
        self.assertNotIn("root", result)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_layout_does_not_identify_whether_instructions_work(self):
        script = self.repo / "add.py"
        script.write_text("import sys\nprint(int(sys.argv[1]) + 1)\n")
        readme = self.repo / "README.md"
        reports = []
        for arg, expect in (("41", True), ("40", False), ("41", True)):
            readme.write_text(f"add.py {arg}\n")
            self.commit("document the example")
            actual = subprocess.check_output([sys.executable, "-IB", *readme.read_text().split()],
                                             cwd=self.repo, env=self.env, text=True, timeout=10)
            self.assertEqual(actual.strip() == "42", expect)
            reports.append(self.command("repository_layout.py", 0, "--counts-only"))
        self.assertEqual(reports[0], reports[1])
        self.assertEqual(reports[1], reports[2])
