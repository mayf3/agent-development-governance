"""Follow the consumer's installed instructions and the PR's review choices."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_bounded_delivery_review import review_record
from tools import replay_consumers

ROOT = Path(__file__).resolve().parents[1]


class AgentEntrypoints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.target = Path(temp.name)
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        subprocess.run([sys.executable, "tools/vendor.py", "--target", temp.name,
                        "--source-commit", sha, "--prepared-by", "entrypoint-test", "--apply"],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL, timeout=30)

    def installed(self, path):
        return (self.target / path).read_text(encoding="utf-8")

    def test_new_index_leads_to_active_workflow_and_retains_format(self):
        index = self.installed("docs/specs/README.md")
        paths = re.findall(r"\.agents/protocol/SPEC_(?:FORMAT|GOVERNANCE)_V\d+\.md", index)
        self.assertCountEqual(paths, [".agents/protocol/SPEC_FORMAT_V0.md",
                                     ".agents/protocol/SPEC_GOVERNANCE_V1.md"])
        for path in paths:
            self.assertIn("STATUS = accepted", self.installed(path))

    def test_fresh_install_has_no_consumer_specific_predecessor_adapter(self):
        paths = {item["path"] for item in json.loads(
            self.installed(".agents/governance.lock.json"))["files"]}
        self.assertIn(".agents/tools/validate_spec_transition.py", paths)
        for path in paths:
            self.assertNotIn("check_core_predecessor.py", self.installed(path), path)
            self.assertNotIn("AGENT_CORE_TRUSTED_NATIVE_TOOL_POLICY", self.installed(path), path)
        self.assertFalse((self.target / ".agents/tools/check_core_predecessor.py").exists())
        self.assertIn("withdrawn", self.installed("docs/specs/README.md"))

    def test_proposed_adoption_binds_current_source_authority(self):
        template = self.installed(".agents/templates/GOVERNANCE_ADOPTION_SPEC_TEMPLATE.md")
        front = template.split("---\n", 2)[1]
        self.assertIn("status: proposed\n", front)
        self.assertEqual(re.findall(r"^ +authority_id: (\S+)$", front, re.M),
                         ["AGENT_DEVELOPMENT_GOVERNANCE_V1"])
        self.assertIn("GOVERNING_AUTHORITY = AGENT_DEVELOPMENT_GOVERNANCE_V1",
                      self.installed(".agents/README.md"))
        command = ".agents/tools/verify_governance.py --target ."
        self.assertIn(f"`python3 {command}`", template)
        subprocess.run([sys.executable, *command.split()], cwd=self.target, check=True,
                       capture_output=True, timeout=15)

    def test_replay_observes_installed_references_and_local_ownership(self):
        self.assertEqual(replay_consumers.entrypoints(self.target, {}), {
            "index_origin": "created",
            "workflow_mentions": ["SPEC_GOVERNANCE_V1.md"],
            "template_authorities": ["AGENT_DEVELOPMENT_GOVERNANCE_V1"],
        })
        local = {"docs/specs/README.md": self.installed("docs/specs/README.md")}
        self.assertEqual(replay_consumers.entrypoints(self.target, local)["index_origin"], "preserved")

    def test_installed_decision_guidance_is_self_contained(self):
        protocol = self.target / ".agents/protocol/MODEL_CODE_CONFORMANCE_V1.md"
        for name in (".agents/README.md", ".agents/templates/CHANGE_BRIEF_TEMPLATE.md",
                     ".agents/templates/REVIEW_RECORD_TEMPLATE.md",
                     ".agents/templates/CONFORMANCE_RECORD_TEMPLATE.md"):
            with self.subTest(name=name):
                links = re.findall(r"\]\(([^)]+)#reasoning-about-a-decision\)", self.installed(name))
                self.assertEqual([(self.target / name).parent.joinpath(p).resolve() for p in links],
                                 [protocol.resolve()])
        section = protocol.read_text(encoding="utf-8").split(
            "### Reasoning about a decision\n", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(re.findall(r"^\| \*\*(\w+)\*\*", section, re.M),
                         ["Agent", "Human", "Joint"])
        self.assertIn("W × c < G", section)
        self.assertIn("jointly sufficient as well as necessary", section)
        self.assertIn("quiet period", section)
        self.assertIn("ready → returned → ready again", section)
        self.assertNotIn("](", section)

    def test_installed_quality_links_and_commands(self):
        guide = self.target / ".agents/protocol/REPOSITORY_QUALITY_V1.md"
        for name in (".agents/README.md", ".agents/templates/CHANGE_BRIEF_TEMPLATE.md",
                     ".agents/templates/REVIEW_RECORD_TEMPLATE.md",
                     ".agents/skills/spec-governance/modes/PREFLIGHT.md",
                     ".agents/skills/spec-governance/modes/REVIEW.md"):
            with self.subTest(name=name):
                links = re.findall(r"\]\(([^)]+REPOSITORY_QUALITY_V1.md)\)", self.installed(name))
                self.assertEqual([(self.target / name).parent.joinpath(p).resolve() for p in links],
                                 [guide.resolve()])
        text = guide.read_text(encoding="utf-8")
        for contract in ("CTR-RP-001", "CTR-RQ-001"):
            self.assertIn(contract, text)
        for tool in ("repository_layout.py", "review_transfer.py"):
            program = ".agents/tools/" + tool
            self.assertIn(program + " .", text)
            self.assertIn(b"usage:", replay_consumers.python(self.target, program, "--help"))

    def test_installed_repository_boundary_links_and_example(self):
        protocol = self.target / ".agents/protocol/REPOSITORY_BOUNDARY_V1.md"
        for name in (".agents/README.md",
                     ".agents/skills/spec-governance/modes/PREFLIGHT.md",
                     ".agents/skills/spec-governance/modes/REVIEW.md"):
            links = re.findall(r"\]\(([^)]+REPOSITORY_BOUNDARY_V1.md)\)", self.installed(name))
            self.assertEqual([(self.target / name).parent.joinpath(p).resolve() for p in links],
                             [protocol.resolve()])
        self.assertTrue((self.target / ".agents/schemas/repository-boundary.schema.json").is_file())
        declaration = ".agents/local/repository-boundary.json"
        self.assertFalse((self.target / declaration).exists())
        example = re.search(r"```json\n(.*?)\n```", protocol.read_text(encoding="utf-8"), re.S)[1]
        with tempfile.TemporaryDirectory() as tmp:
            base, candidate = Path(tmp) / "base", Path(tmp) / "candidate"
            for tree in (base, candidate):
                (tree / declaration).parent.mkdir(parents=True)
                (tree / declaration).write_text(example, encoding="utf-8")
                (tree / "src").mkdir()
                (tree / "src/example").write_text("dispatch(config)", encoding="utf-8")
            cmd = [sys.executable, "-ISB", self.target / ".agents/tools/check_repository_boundary.py",
                   candidate, "--require-boundary", "--base", base]
            self.assertIn(b"OK", subprocess.check_output(cmd, timeout=10))
            (candidate / "src/example").write_text("EXAMPLE_TEAM_1", encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertIn(b"BOUNDARY_VIOLATION", result.stdout)

    def test_installed_repository_scope_links_and_example(self):
        protocol = self.target / ".agents/protocol/REPOSITORY_SCOPE_V1.md"
        for name in (".agents/README.md",
                     ".agents/skills/spec-governance/modes/PREFLIGHT.md",
                     ".agents/skills/spec-governance/modes/REVIEW.md"):
            links = re.findall(r"\]\(([^)]+REPOSITORY_SCOPE_V1\.md)\)", self.installed(name))
            self.assertEqual([(self.target / name).parent.joinpath(p).resolve() for p in links],
                             [protocol.resolve()])
        self.assertTrue((self.target / ".agents/schemas/repository-scope.schema.json").is_file())
        declaration = ".agents/local/repository-scope.json"
        self.assertFalse((self.target / declaration).exists())
        example = re.search(r"```json\n(.*?)\n```", protocol.read_text(encoding="utf-8"), re.S)[1]
        with tempfile.TemporaryDirectory() as tmp:
            base, candidate = Path(tmp) / "base", Path(tmp) / "candidate"
            for tree in (base, candidate):
                for name in ("src", ".agents/local", "docs/specs", "docs/changes", "packages/core"):
                    (tree / name).mkdir(parents=True)
                (tree / declaration).write_text(example, encoding="utf-8")
                (tree / "README.md").write_text("entry\n", encoding="utf-8")
                (tree / "docs/README.md").write_text("index\n", encoding="utf-8")
            cmd = [sys.executable, "-ISB", self.target / ".agents/tools/check_repository_scope.py",
                   candidate, "--require-scope", "--base", base]
            self.assertIn(b"OK", subprocess.check_output(cmd, cwd=candidate, timeout=10))
            (candidate / "NOTES.md").write_text("stray\n", encoding="utf-8")
            result = subprocess.run(cmd, cwd=candidate, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertIn(b"SCOPE_VIOLATION", result.stdout)

    def test_installed_branch_probe_tracks_reuse_and_reversion(self):
        index = self.installed(".agents/README.md")
        guide = self.installed(".agents/protocol/REPOSITORY_QUALITY_V1.md")
        title = "合仓前先试一条业务路径"
        self.assertIn("protocol/REPOSITORY_QUALITY_V1.md#" + title, index)
        self.assertIn("### " + title, guide)
        probe = ["git", "--no-replace-objects", "merge-base", "--is-ancestor"]
        prefix = 'GIT_ALLOW_PROTOCOL="" GIT_NO_LAZY_FETCH=1 '
        self.assertIn(prefix + " ".join(probe) + ' "$TIP" "$BASE"', guide)

        with tempfile.TemporaryDirectory() as work:
            env = {"HOME": work, "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1"}

            def run(*cmd, check=True):
                return subprocess.run(cmd, cwd=work, env=env, check=check, text=True,
                                      capture_output=True, timeout=15)

            def git(*args):
                return run("git", "-c", "user.name=Fixture", "-c", "user.email=git@example.invalid",
                           *args).stdout.strip()

            git("init", "-q", "-b", "main")
            entry = Path(work, "entry")
            for value in ("initial", "delivered"):
                entry.write_text(value, encoding="utf-8")
                git("add", "entry")
                git("commit", "-qm", value)
            git("branch", "topic")
            delivered = git("rev-parse", "topic")
            git("revert", "--no-edit", delivered)
            base = git("rev-parse", "HEAD")
            run(*probe, delivered, base)
            self.assertEqual(entry.read_text(encoding="utf-8"), "initial")

            # Reuse the name with the very same final tree on a sibling commit.
            tip = git("commit-tree", "HEAD^{tree}", "-p", delivered, "-m", "new work")
            git("update-ref", "refs/heads/topic", tip, delivered)
            self.assertEqual(git("rev-parse", "topic^{tree}"), git("rev-parse", "HEAD^{tree}"))
            self.assertEqual(run(*probe, tip, base, check=False).returncode, 1)
            self.assertGreater(run(*probe, "missing", base, check=False).returncode, 1)
            self.assertEqual(git("rev-parse", "topic"), tip)

    def test_acceptance_requires_matching_provenance_and_content(self):
        r = replay_consumers
        sha = r.git(ROOT, "rev-parse", "HEAD")
        manifest = (ROOT / r.MANIFEST).read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            r.git(target, "init", "-q", "-b", "main")
            common = ("--source-commit", sha, "--target", temp, "--prepared-at", r.PREPARED,
                      "--prepared-by", "fixture", "--apply")
            verify = (".agents/tools/verify_governance.py", "--target", ".", "--require-accepted")
            r.python(ROOT, "tools/vendor.py", *common)
            proposed = r.bind_lock(target, sha, manifest, "proposed")
            self.assertIn(b"adoption is not accepted", r.python(target, *verify, expected=1))
            r.python(ROOT, "tools/vendor.py", *common, "--adoption-status", "accepted",
                     "--accepted-at", r.PREPARED, "--accepted-by", "fixture-owner")
            r.git(target, "add", "-A")
            r.git(target, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                  "commit", "-qm", "Simulate a local adoption")
            self.assertEqual(r.git(target, "rev-parse", "HEAD"), r.git(target, "rev-parse", "main"))
            accepted = r.bind_lock(target, sha, manifest, "accepted")
            self.assertEqual(proposed["files"], accepted["files"])
            r.python(target, *verify)
            lock = target / r.LOCK
            original = lock.read_bytes()
            accepted["source_commit"] = "f" * 40
            lock.write_text(json.dumps(accepted), encoding="utf-8")
            with self.assertRaises(r.Regression):
                r.bind_lock(target, sha, manifest, "accepted")
            lock.write_bytes(original)
            (target / ".agents/tools/repository_layout.py").write_bytes(b"# drift\n")
            r.python(target, *verify, expected=1)

    def test_pr_choices_work_in_the_installed_route_cli(self):
        template = (ROOT / ".github/pull_request_template.md").read_text(encoding="utf-8")
        review = self.installed(".agents/templates/REVIEW_RECORD_TEMPLATE.md")
        matrix = self.installed(".agents/templates/CONFORMANCE_RECORD_TEMPLATE.md")
        for record in (review, matrix):
            self.assertIn("`review.scope`", record)
        options = re.findall(r"^review\.scope = (.+)$", template, re.M)
        self.assertEqual(len(options), 1, "distinguish route scope from conformance breadth")
        scopes = options[0].split(" | ")
        schema = json.loads(self.installed(".agents/schemas/governance-route.schema.json"))
        self.assertCountEqual(scopes, schema["properties"]["review"]["properties"]["scope"]["enum"])
        self.assertEqual(re.findall(r"^REVIEW_SCOPE = (.+)$", review, re.M), options)
        for record in (matrix, template):
            self.assertEqual(re.findall(r"^REVIEW_SCOPE = (.+)$", record, re.M), ["AFFECTED | FULL"])
        for scope in [*scopes, "AFFECTED"]:
            with self.subTest(scope=scope):
                value = review_record(moved=scope in ("DELTA", "AFFECTED"), scope=scope,
                                      basis="INITIAL_REVIEW" if scope == "FULL" else None)
                route = self.target / "route.json"
                route.write_text(json.dumps(value), encoding="utf-8")
                p = subprocess.run([sys.executable, ".agents/tools/validate_governance_route.py",
                                    route.name], cwd=self.target, text=True, capture_output=True, timeout=15)
                self.assertEqual(p.returncode, int(scope == "AFFECTED"), p.stderr)
                if scope == "AFFECTED":
                    self.assertIn("review.scope", p.stderr)
