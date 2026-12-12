"""Follow the consumer's installed instructions and the PR's review choices."""
import json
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
