"""CTR-HP-001..003. Disposable Git objects. Never fetch or use real grants."""
import contextlib
import io
import itertools
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/tools"))
import check_core_predecessor as hp
sys.path.pop(0)

OLD = f"---\nspec_id: {hp.OLD}\nstatus: accepted\nimplementation_authority: contracts\n---\noriginal\n".encode()
RETIRED = OLD.replace(b"status: accepted", f"status: superseded\nsuperseded_by: {hp.NEW}".encode())
PROPOSED = f"""---
spec_id: {hp.NEW}
status: proposed
spec_kind: implementation
authority_level: governing_spec
implementation_authority: contracts
scope: [example]
governed_by: [PARENT_V1]
external_authorities: []
supersedes: [{hp.OLD}]
superseded_by: null
owners: [maintainer]
---
successor
""".encode()
ACCEPTED = PROPOSED.replace(b"status: proposed", b"status: accepted")
LATER = PROPOSED.replace(b"status: proposed", b"status: superseded")


class StateTable(unittest.TestCase):
    def test_argument_errors_never_echo_private_values(self):
        for value, extra, status in [("/dummy/not-a-number", [], 2),
                                     ("1", ["/dummy/extra-argument"], 2),
                                     ("1", ["--help"], 0)]:
            argv = ["/dummy/checker", "--target", "/dummy/target", "--source", "/dummy/review",
                    "--pr", value, "--base", "A", "--candidate", "B", *extra]
            out, err = io.StringIO(), io.StringIO()
            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                with self.assertRaises(SystemExit) as stopped:
                    hp.main()
            self.assertEqual(stopped.exception.code, status)
            self.assertNotIn("/dummy/", out.getvalue() + err.getvalue())
            self.assertEqual(err.getvalue(), "BAD_ARGUMENTS\n" if status else "")
            if not status:
                self.assertIn("--candidate", out.getvalue())

    def test_all_256_pairs(self):
        files = {hp.SCHEMA: (ROOT / hp.SCHEMA).read_bytes()}
        options = [None, hp.A, hp.R, "changed"], [None, PROPOSED, ACCEPTED, LATER]
        valid = {(hp.R, ACCEPTED, hp.R, ACCEPTED)}
        for first in (None, PROPOSED):
            valid.add((hp.A, first, hp.A, PROPOSED))
            valid.add((hp.A, first, hp.R, ACCEPTED))
        observed = set()
        for a, b, c, d in itertools.product(*options, *options):
            try:
                hp.transition(a, c, b, d, files)
            except (hp.Rejected, jsonschema.ValidationError):
                continue
            observed.add((a, b, c, d))
        self.assertEqual(observed, valid)
        for invalid in (PROPOSED + b"amended", ACCEPTED + b"amended"):
            with self.assertRaises(hp.Rejected):
                hp.transition(hp.R, hp.R, ACCEPTED, invalid, files)

    def test_json_path_has_no_registration(self):
        old = hp.front(OLD)
        new = hp.front(PROPOSED)
        module = hp.existing_tool({".agents/tools/validate_spec_transition.py":
                                   (ROOT / ".agents/tools/validate_spec_transition.py").read_bytes()},
                                  "validate_spec_transition")
        self.assertEqual(len(module.validate_transition([old], [old, new])), 3)
        self.assertEqual(len(module.validate_transition([old], [old, new],
                             format_correction_specs=frozenset([hp.OLD]))), 3)
        with self.assertRaises(hp.Rejected):
            hp.decode('{"status":"accepted","status":"proposed"}')


class GitCheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "-q")
        before = self.commit({hp.V1: OLD})
        # Only syntax tests and temporary repositories use substitute coordinates.
        self.install(patch.multiple(hp, BEFORE=before, A=hp.digest(OLD), R=hp.digest(RETIRED)))
        manifest = (ROOT / "distribution/manifest.json").read_bytes()
        data = json.loads(manifest)
        tree = {x["path"]: (ROOT / x["path"]).read_bytes() for x in data["files"]}
        source = self.commit({**tree, "distribution/manifest.json": manifest})
        status = dict(status="accepted", accepted_by="maintainer", accepted_at="2026-01-02T00:00:00Z")
        bound = dict(source_commit=source, distribution_manifest_sha256=hp.digest(manifest))
        self.lock = dict(schema_version=1, source_repository=hp.SOURCE, distribution=data["distribution"],
                         version=data["version"], files=data["files"], **bound,
                         adoption=dict(mode="vendored", prepared_by="author", prepared_at="2026-01-01T00:00:00Z", **status))
        self.grant = dict(repository=hp.CORE, rule=hp.RULE, predecessor=hp.OLD, successor=hp.NEW,
                          original_commit=before, original_sha256=hp.A, retired_sha256=hp.R,
                          authority_level="governing_spec", **bound, **status)
        self.adopted = self.commit({hp.LOCK: json.dumps(self.lock).encode(),
                                    hp.ADOPTION: json.dumps(self.grant).encode()})
        self.source = source
        self.refs = {}
        self.install(patch.object(hp, "advertised", side_effect=self.refs_for))

    def install(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    def refs_for(self, repo, *refs):
        return {hp.MAIN: self.source} if repo == hp.SOURCE else self.refs

    def git(self, *args):
        return hp.git(self.repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                      "-c", "core.autocrlf=false", *args).decode().strip()

    def commit(self, files):
        for relative, raw in files.items():
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        self.git("add", ".")
        self.git("commit", "-qm", "fixture", "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def check(self, base, candidate):
        self.refs = {hp.MAIN: base, "refs/pull/1/head": candidate}
        report = {}
        hp.check(SimpleNamespace(base=base, candidate=candidate, target=self.repo, source=self.repo, pr=1), report)
        return report

    def test_real_git_proposal_acceptance_history_and_repeat(self):
        proposal = self.commit({hp.V2: PROPOSED})
        retired = self.commit({hp.V1: RETIRED, hp.V2: ACCEPTED})
        final = self.commit({})
        (self.repo / hp.V1).write_bytes(b"unstaged, untrusted bytes")
        before = self.git("status", "--porcelain")
        for base, tip, expected in [(self.adopted, proposal, "proposal"),
                                    (self.adopted, retired, "retirement"),
                                    (proposal, retired, "retirement"), (retired, final, "history")]:
            proof = self.check(base, tip)
            self.assertEqual(proof["transition"], expected)
            self.assertEqual(proof["status"], "STRUCTURE_ONLY")
            self.assertEqual(self.check(base, tip), proof)
            self.assertNotIn(str(self.repo), json.dumps(proof))
        self.assertEqual(before, self.git("status", "--porcelain"))

    def test_source_and_base_must_match(self):
        for changes in [{hp.ADOPTION: json.dumps(dict(self.grant, repository="other")).encode()},
                        {hp.LOCK: json.dumps(dict(self.lock, adoption={"status":"proposed"})).encode()},
                        {hp.ADOPTION: json.dumps(dict(self.grant, accepted_by="not-the-maintainer")).encode()},
                        {hp.CHECKER: b"drift"}, {hp.V1: OLD + b"x"},
                        {"docs/specs/OTHER.md": OLD},
                        {"docs/specs/OTHER.md": PROPOSED.replace(hp.NEW.encode(), b"OTHER_V1")}]:
            self.git("reset", "--hard", self.adopted)
            base = self.commit(changes)
            with self.assertRaises(hp.Rejected):
                self.check(base, self.commit({hp.V2: PROPOSED}))
        with self.assertRaises(hp.Rejected):
            self.check(self.source, self.commit({hp.V2: PROPOSED}))

    def test_wrong_successor_and_unrelated_effects(self):
        for changes in [{hp.V1: RETIRED, hp.V2: PROPOSED},
                        {hp.V2: PROPOSED.replace(b"status: proposed", b"status: proposed\nstatus: proposed")},
                        {hp.V2: PROPOSED.replace(hp.OLD.encode(), b"OTHER_V1")},
                        {hp.V2: PROPOSED.replace(hp.OLD.encode(), hp.OLD.encode() + b", OTHER_V1")},
                        {hp.V2: PROPOSED.replace(b"owners: [maintainer]", b"owners: []")},
                        {hp.V2: PROPOSED, "extra.py": b"unrelated"},
                        {hp.V2: PROPOSED, hp.V1: OLD + b"changed"},
                        {hp.V1: RETIRED.replace(hp.NEW.encode(), b"OTHER_V1"), hp.V2: ACCEPTED}]:
            self.git("reset", "--hard", self.adopted)
            with self.assertRaises((hp.Rejected, jsonschema.ValidationError)):
                self.check(self.adopted, self.commit(changes))

    def test_merge_ref_and_final_ref_drift(self):
        head = self.commit({hp.V2: PROPOSED})
        merge = self.git("commit-tree", f"{head}^{{tree}}", "-p", self.adopted, "-p", head, "-m", "merge")
        self.refs = {hp.MAIN: self.adopted, "refs/pull/1/head": head, "refs/pull/1/merge": merge}
        args = SimpleNamespace(base=self.adopted, candidate=merge, target=self.repo, source=self.repo, pr=1)
        proof = {}
        hp.check(args, proof)
        self.assertEqual(proof["transition"], "proposal")
        self.assertEqual(proof["head"], head)
        with patch.object(hp, "advertised", side_effect=[self.refs, {hp.MAIN:self.source}, {}]):
            with self.assertRaisesRegex(hp.Rejected, "REF_DRIFT"):
                hp.check(args, {})
        self.refs["refs/pull/1/head"] = self.source
        with self.assertRaisesRegex(hp.Rejected, "STALE_MERGE"):
            hp.check(args, {})

    def test_wrong_mode_shallow_and_untrusted_ref(self):
        candidate = self.commit({hp.V2: PROPOSED})
        self.git("update-index", "--chmod=+x", hp.V2)
        self.git("commit", "-qm", "changed file mode")
        with self.assertRaisesRegex(hp.Rejected, "NONREGULAR"):
            self.check(self.adopted, self.git("rev-parse", "HEAD"))
        self.refs = {hp.MAIN: self.adopted, "refs/pull/1/head": self.adopted}
        output = io.StringIO()
        argv = ["checker", "--target", str(self.repo), "--source", str(self.repo),
                "--pr", "1", "--base", self.adopted, "--candidate", candidate]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            self.assertEqual(hp.main(), 1)
        self.assertEqual(json.loads(output.getvalue())["reason"], "UNTRUSTED_COORDINATE")
        (self.repo / ".git/shallow").write_text(self.adopted + "\n")
        with self.assertRaisesRegex(hp.Rejected, "SHALLOW"):
            self.check(self.adopted, candidate)
