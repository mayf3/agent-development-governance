"""The protected PR comparison reads the integration using only the base tools."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TrustedComparison(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        for name in ("scope", "boundary"):
            path = f".agents/tools/check_repository_{name}.py"
            self.write(path, (ROOT / path).read_text(encoding="utf-8"))
        self.write(".agents/local/repository-scope.json", """
        {"schema_version":1,"project":"test","non_goals":["fixtures outside the charter"],
         "responsibilities":[{"id":"source","statement":"checker and entrypoint"}],
         "entrypoint_owner":"source","scope_roots":[{"path":".","kind":"units"}],
         "units":[{"path":".agents","owner":"source"}],"legacy":[]}""")
        self.write(".agents/local/repository-boundary.json", """
        {"schema_version":1,"layer":0,"owns":["source"],"non_goals":["data"],
         "scan_paths":[".agents/tools/"],"forbidden_patterns":["EXAMPLE_FORBIDDEN"],
         "legacy_ratchet":[]}""")
        self.base = self.commit("base")

    def write(self, path, data):
        dest = self.repo / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(data, encoding="utf-8")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def commit(self, message):
        self.git("add", ".")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def integration(self, extra=""):
        for name in ("scope", "boundary"):
            self.write(f".agents/tools/check_repository_{name}.py",
                       "raise SystemExit('candidate executed')\n" + extra)
        self.head = self.commit("topic")
        self.git("checkout", "--quiet", "--detach", self.base)
        self.git("merge", "-q", "--no-ff", "-m", "integration", self.head)
        self.merge = self.git("rev-parse", "HEAD")
        self.git("checkout", "--quiet", "--detach", self.base)

    def check(self, expected, head=None, merge=None):
        result = subprocess.run(["bash", str(ROOT / ".github/trusted-check.sh"), self.base,
                                 head or self.head, merge or self.merge], cwd=self.repo,
                                env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull},
                                capture_output=True, text=True, timeout=30)
        out = result.stdout + result.stderr
        self.assertEqual(result.returncode, expected, out)
        self.assertNotIn("candidate executed", out)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.git("worktree", "list", "--porcelain").count("worktree "), 1)
        return out

    def test_base_only_and_exact_pair(self):
        self.integration()
        self.assertIn("OK files=2", self.check(0))
        self.assertIn("two parents", self.check(1, head=self.base))
        self.assertIn("two parents", self.check(1, merge=self.head))

    def test_real_boundary_failure(self):
        self.integration("# EXAMPLE_FORBIDDEN")
        self.assertIn("BOUNDARY_VIOLATION", self.check(1))

    def test_real_scope_failure(self):
        self.write("unassigned.md", "outside")
        self.integration()
        self.assertIn("SCOPE_VIOLATION", self.check(1))
