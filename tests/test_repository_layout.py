from pathlib import Path
import subprocess
import tempfile
import unittest

import importlib.util
import json
import os
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".agents/tools/repository_layout.py"
spec = importlib.util.spec_from_file_location("repository_layout", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def rows(*names):
    return audit.inspect([(p, "100644") for p in names])


class LayoutTests(unittest.TestCase):
    def test_immediate_entries_and_special_files(self):
        entries = [(f"{i}.md", "100644") for i in range(17)]
        entries += [("d/e/f.py", "100755"), ("ref", "120000"), ("sub", "160000")]
        root = audit.summarize(audit.inspect(entries))["root"]
        self.assertEqual((root["children"], root["files"], root["links"]), (20, 17, 2))
        self.assertEqual(root["signals"], ["near_width", "root_docs", "review_index"])
        root = audit.inspect(entries + [("README.md", "100644")])[0]
        self.assertEqual(root["signals"], ["wide", "root_docs"])

    def test_depth_relative_to_package(self):
        items = rows("a/b/c/package.json", "a/b/c/d/e/f/g/file.js", "a/b/c/d/e/f/g/h/i.ts",
                     "a/b/c/d/e/f/g/h/package.json", "b/c/d/e/f/g/x.py")
        signals = {r["path"]: r["signals"] for r in items}
        self.assertEqual(signals["a/b/c/d/e/f/g"], ["deep", "near_source_depth"])
        self.assertEqual(signals["a/b/c/d/e/f/g/h"], ["deep"])
        self.assertEqual(signals["b/c/d/e/f/g"], ["deep_source"])

    def test_growth_and_index(self):
        docs = [f"docs/{i}.MD" for i in range(21)]
        base, now = rows(*docs), rows(*docs, "docs/README.md")
        diff = audit.changes(base, now)
        self.assertEqual({r["signal"]: r["after"] for r in diff},
                         dict(many_docs=22, wide=22, review_index=None, many_files=22))
        self.assertEqual(audit.changes(now, now), [])
        self.assertEqual(audit.summarize(rows())["depth"], 0)
        self.assertEqual(rows(*(f"{i}.md" for i in range(5)))[0]["signals"], [])

    def test_git_snapshot_ignores_uncommitted_content_and_refuses_subdir(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            sub = repo / "part"
            sub.mkdir()
            def git(*args):
                subprocess.check_call(["git", "-C", folder, "-c", "user.name=Test",
                                       "-c", "user.email=test@example.invalid",
                                       "-c", "core.hooksPath=/dev/null",
                                       "-c", "commit.gpgSign=false", *args])
            git("init", "-q")
            (repo / "首页.md").write_text("text")
            (sub / "main.py").touch()
            git("add", ".")
            git("commit", "-qm", "fixture")
            (sub / "pending.md").touch()
            git("add", ".")
            with self.assertRaisesRegex(ValueError, "root"):
                audit.snapshot(sub)
            pin, entries = audit.snapshot(repo)
            self.assertEqual(set(entries), {("首页.md", "100644"), ("part/main.py", "100644"),
                                            ("part", "040000")})
            self.assertEqual(audit.snapshot(repo, pin), (pin, entries))

    def test_thresholds_are_advisory_and_independent(self):
        def width(n):
            return rows(*(f"dir/{i}.txt" for i in range(n)))[1]["signals"]
        self.assertEqual([width(k) for k in (16, 17, 20, 21)],
                         [[], ["near_width"], ["near_width"], ["wide", "many_files"]])
        self.assertEqual(rows(*(f"{i}.md" for i in range(6)))[0]["signals"], ["root_docs"])
        self.assertEqual(rows(*(f"d/{i}.rst" for i in range(9)))[1]["signals"], [])
        self.assertEqual(rows(*(f"d/{i}.rst" for i in range(10)))[1]["signals"], ["review_index"])
        self.assertEqual(rows("a/b/c/d/e/f/file.txt")[-1]["signals"], [])
        self.assertEqual(rows("a/b/c/d/e/f/g/file.txt")[-1]["signals"], ["deep"])

    def test_directory_links_and_gitlinks_are_never_documents_or_module_roots(self):
        entries = [("README.md", "120000"), ("empty", "040000"), ("external", "160000"),
                   ("a/b/c/d/e/package.json", "120000"), ("a/b/c/d/e/demo.py", "100755")]
        result = audit.summarize(audit.inspect(entries))
        self.assertEqual((result["root"]["dirs"], result["root"]["links"]), (2, 2))
        self.assertFalse(result["root"]["index"])
        self.assertEqual(result["hotspots"][0]["signals"], ["deep_source"])
        self.assertEqual(audit.entrypoints(entries)["readme"], [])
        with self.assertRaises(ValueError):
            audit.inspect([("file", "bad")])

    def test_candidate_channels_are_just_regular_filenames(self):
        candidates = audit.entrypoints([(p, "100644") for p in (
            "README.md", "README.js", "docs/ReadMe.rst", "COPYING", "LICENSE-MIT",
            ".github/SECURITY.md", "docs/SUPPORT.md", "other/license", ".github/CONTRIBUTING.md")])
        self.assertEqual(candidates, {
            "readme": ["README.md", "docs/ReadMe.rst"], "license": ["COPYING", "LICENSE-MIT"],
            "contributing": [".github/CONTRIBUTING.md"], "security": [".github/SECURITY.md"],
            "support": ["docs/SUPPORT.md"]})

    def test_same_revision_is_not_resolved_twice(self):
        with patch.object(audit, "snapshot", return_value=("a" * 40, [])) as snap:
            result = audit.report(".", "HEAD", "HEAD")
        snap.assert_called_once_with(".", "HEAD")
        self.assertEqual(result["base"], result["head"])
        self.assertEqual(result["changes"], [])

    def test_git_uses_no_transport_or_caller_repository(self):
        full = b"b" * 40
        tree = b"100644 blob " + full + b"\tfile\twith\nnewline.md\0"
        with patch.dict(os.environ, GIT_DIR="elsewhere", GIT_ALLOW_PROTOCOL="https"):
            answers = [b"\ntrue\n", full + b"\n", tree]
            with patch.object(subprocess, "check_output", side_effect=answers) as call:
                self.assertEqual(audit.snapshot("/repo")[1], [("file\twith\nnewline.md", "100644")])
        for req in call.call_args_list:
            self.assertNotIn("--no-lazy-fetch", req.args[0])
            self.assertNotIn("GIT_DIR", req.kwargs["env"])
            self.assertEqual(req.kwargs["env"]["GIT_ALLOW_PROTOCOL"], "")
            self.assertEqual(req.kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")

    def test_bad_revision_never_becomes_an_empty_success(self):
        for rev in ("", "HEAD..HEAD", "not-a-real-revision", "--help"):
            with self.subTest(rev=rev):
                p = subprocess.run([sys.executable, "-IB", SCRIPT, ROOT, "--head=" + rev],
                                   capture_output=True, timeout=15)
                self.assertEqual(p.returncode, 2)
                self.assertFalse(p.stdout)
                self.assertIn(b"Cannot inspect", p.stderr)
                self.assertTrue(p.stderr.endswith(b"\n"))
