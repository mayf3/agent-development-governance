from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

original_read_text = Path.read_text


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build_manifest = load_module("build_manifest", ROOT / "tools/build_manifest.py")
vendor = load_module("vendor", ROOT / "tools/vendor.py")
verify_governance = load_module(
    "verify_governance", ROOT / ".agents/tools/verify_governance.py"
)


class DistributionToolsTest(unittest.TestCase):
    def plan(
        self,
        target: Path,
        source_commit: str = "a" * 40,
        adoption_status: str = "proposed",
    ):
        accepted = adoption_status == "accepted"
        return vendor.plan_vendor(
            ROOT,
            target,
            source_commit,
            "test-author",
            "2026-08-18T00:00:00Z",
            adoption_status,
            "test-maintainer" if accepted else None,
            "2026-08-18T00:01:00Z" if accepted else None,
            verify_source_revision=False,
        )

    def test_manifest_matches_distributed_files(self) -> None:
        expected = build_manifest.build_manifest(ROOT)
        actual = json.loads(
            (ROOT / "distribution/manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(expected, actual)

    def test_spec_index_matches_local_spec_frontmatter(self) -> None:
        specs = ROOT / "docs/specs"
        fields = ("spec_id", "status", "spec_kind", "implementation_authority")
        expected = []
        for source in sorted(specs.glob("*.md")):
            if source.name == "README.md":
                continue
            frontmatter = re.match(r"\A---\n(.*?)\n---\n", source.read_text(encoding="utf-8"), re.S)
            self.assertIsNotNone(frontmatter, source.name)
            metadata = dict(re.findall(r"^(\w+): (.+)$", frontmatter[1], re.M))
            expected.append(tuple(metadata[field] for field in fields))

        rows = re.findall(
            r"^\|\s*(?:\[)?`([^`]+)`(?:\]\(([^)]+)\))?\s*\|\s*(\w+)\s*\|\s*(\w+)\s*\|\s*(\w+)\s*\|",
            (specs / "README.md").read_text(encoding="utf-8"),
            re.M,
        )
        # 带链接的索引行：链接目标必须真实存在，且该文件的 frontmatter
        # spec_id 与行内 ID 一致。无链接的历史行保持既有兼容规则，不强制。
        # 注：findall 对未参与的可选组返回空串（而非 None）。
        for spec_id, target, *_rest in rows:
            if not target:
                continue
            linked = specs / target
            self.assertTrue(linked.is_file(), f"index link target missing: {target}")
            linked_frontmatter = re.match(
                r"\A---\n(.*?)\n---\n", linked.read_text(encoding="utf-8"), re.S
            )
            self.assertIsNotNone(linked_frontmatter, target)
            linked_metadata = dict(
                re.findall(r"^(\w+): (.+)$", linked_frontmatter[1], re.M)
            )
            self.assertEqual(
                linked_metadata.get("spec_id"),
                spec_id,
                f"index link target does not carry the row's spec id: {target}",
            )
        self.assertCountEqual(
            [(spec_id, status, kind, authority) for spec_id, _t, status, kind, authority in rows],
            expected,
        )

    def test_spec_index_link_target_mismatch_is_detected(self) -> None:
        """负控：索引行链接指向另一个 Spec 时必须被检出（防再次静默漂移）。"""
        import tempfile
        import unittest.mock

        specs = ROOT / "docs/specs"
        readme = specs / "README.md"
        original = readme.read_text(encoding="utf-8")
        first_link = re.search(
            r"^\| \[`([^`]+)`\]\(([^)]+)\)", original, re.M
        )
        if first_link is None:
            self.skipTest("index has no linked rows to mutate")
        row_id, row_target = first_link.group(1), first_link.group(2)
        other = next(
            name
            for name in sorted(p.name for p in specs.glob("*.md"))
            if name not in {row_target, "README.md"}
        )
        mutated = original.replace(
            f"]({row_target})", f"]({other})", 1
        )
        self.assertNotEqual(mutated, original)
        with unittest.mock.patch.object(
            Path, "read_text",
            autospec=True,
            side_effect=lambda self, *a, **k: (
                mutated if str(self) == str(readme) else original_read_text(self, *a, **k)
            ),
        ):
            with self.assertRaises(AssertionError):
                self.test_spec_index_matches_local_spec_frontmatter()



    def test_manifest_includes_mode_router_and_local_verifier(self) -> None:
        manifest = build_manifest.build_manifest(ROOT)
        paths = {entry["path"] for entry in manifest["files"]}
        self.assertIn(".agents/skills/spec-governance/SKILL.md", paths)
        for mode in ("PREFLIGHT", "AUTHOR", "REVIEW", "COMPLIANCE"):
            self.assertIn(
                f".agents/skills/spec-governance/modes/{mode}.md", paths
            )
        self.assertIn(".agents/tools/verify_governance.py", paths)
        self.assertIn(".agents/tools/validate_spec_transition.py", paths)
        self.assertTrue(all(path.startswith(".agents/") for path in paths))

    def test_vendor_proposed_adoption_and_tamper_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            operations, lock = self.plan(target)
            vendor.apply_operations(target, operations)

            self.assertEqual([], verify_governance.verify(target))
            self.assertTrue(
                any("adoption is not accepted" in error for error in verify_governance.verify(target, require_accepted=True))
            )
            self.assertEqual("a" * 40, lock["source_commit"])
            self.assertEqual("proposed", lock["adoption"]["status"])
            self.assertIsNone(lock["adoption"]["accepted_by"])
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertTrue((target / ".agents/local/README.md").is_file())
            self.assertTrue((target / "docs/specs/README.md").is_file())

            tampered = target / ".agents/README.md"
            tampered.write_text(
                tampered.read_text(encoding="utf-8") + "\nTAMPERED\n",
                encoding="utf-8",
            )
            errors = verify_governance.verify(target)
            self.assertTrue(any("mismatch" in error for error in errors))

    def test_vendor_can_finalize_accepted_adoption(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            operations, lock = self.plan(target, adoption_status="accepted")
            vendor.apply_operations(target, operations)

            self.assertEqual(
                [], verify_governance.verify(target, require_accepted=True)
            )
            self.assertEqual("accepted", lock["adoption"]["status"])
            self.assertEqual("test-maintainer", lock["adoption"]["accepted_by"])

    def test_vendor_refuses_to_overwrite_dirty_vendored_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            operations, _lock = self.plan(target)
            vendor.apply_operations(target, operations)
            shared = target / ".agents/README.md"
            shared.write_text("LOCAL MUTATION\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
                self.plan(target, source_commit="b" * 40)

            operations, _lock = vendor.plan_vendor(
                ROOT,
                target,
                "b" * 40,
                "test-author",
                "2026-08-18T00:02:00Z",
                verify_source_revision=False,
                allow_dirty_vendored=True,
            )
            vendor.apply_operations(target, operations)
            self.assertEqual([], verify_governance.verify(target))

    def install_with_retired_file(self, target: Path) -> Path:
        operations, lock = self.plan(target, adoption_status="accepted")
        vendor.apply_operations(target, operations)
        relative = ".agents/tools/retired_example.py"
        content = b"# previously distributed\n"
        retired = target / relative
        retired.write_bytes(content)
        lock["files"].append(dict(path=relative, size=len(content), sha256=vendor.sha256_bytes(content)))
        (target / ".agents/governance.lock.json").write_text(json.dumps(lock), encoding="utf-8")
        self.assertEqual([], verify_governance.verify(target, require_accepted=True))
        return retired

    def test_retired_path_blocks_planning_and_apply_even_with_override(self) -> None:
        source_commit = vendor.git_output(ROOT, "rev-parse", "HEAD")
        kinds = ["original", "modified", "directory"]
        if os.name == "posix":
            kinds.extend(["link", "dangling", "loop"])
        for kind in kinds:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp)
                retired = self.install_with_retired_file(target)
                if kind == "modified":
                    retired.write_bytes(b"consumer changes")
                elif kind != "original":
                    retired.unlink()
                    if kind == "directory":
                        retired.mkdir()
                    else:
                        destination = {"link": "verify_governance.py", "dangling": "absent",
                                       "loop": retired.name}[kind]
                        retired.symlink_to(destination)
                args = ["--target", str(target), "--source-commit", source_commit,
                        "--prepared-by", "test-author"]
                for apply in ([], ["--apply"]):
                    for override in ([], ["--allow-dirty-vendored"]):
                        err = io.StringIO()
                        with patch.object(vendor, "apply_operations") as write, \
                                contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                            rc = vendor.main([*args, *apply, *override])
                        self.assertEqual(2, rc, err.getvalue())
                        self.assertIn("retired", err.getvalue())
                        write.assert_not_called()
                        self.assertTrue(retired.is_symlink() or retired.exists())

    def test_only_absent_retired_paths_leave_the_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            retired = self.install_with_retired_file(target)
            lock_path = target / ".agents/governance.lock.json"
            prior = lock_path.read_bytes()
            relocated = target / "local-history"
            retired.rename(relocated)
            kept = target / ".agents/README.md"
            content = kept.read_bytes()
            kept.unlink()
            with self.assertRaisesRegex(ValueError, "missing previously vendored file: .agents/README.md"):
                self.plan(target)
            self.assertEqual(prior, lock_path.read_bytes())
            kept.write_bytes(content)
            for _ in range(2):
                operations, lock = self.plan(target, source_commit="b" * 40)
                self.assertNotIn(retired.relative_to(target).as_posix(), [f["path"] for f in lock["files"]])
                vendor.apply_operations(target, operations)
                self.assertFalse(retired.exists())
                self.assertEqual(b"# previously distributed\n", relocated.read_bytes())
                self.assertEqual([], verify_governance.verify(target))
                self.assertEqual("proposed", lock["adoption"]["status"])
            lock_path.write_bytes(prior)
            relocated.rename(retired)
            self.assertEqual([], verify_governance.verify(target, require_accepted=True))

    def test_dirty_override_needs_a_readable_prior_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            (target / ".agents").mkdir()
            lock = target / ".agents/governance.lock.json"
            for raw in ("{", "{}", '{"files":[null]}', '{"files":[{}]}'):
                with self.subTest(raw=raw):
                    lock.write_text(raw, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "existing .*lock"):
                        vendor.plan_vendor(
                            ROOT, target, "b" * 40, "fixture", "2026-12-12T00:00:00Z",
                            verify_source_revision=False, allow_dirty_vendored=True,
                        )

    def test_vendor_does_not_overwrite_local_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            local = target / ".agents/local/README.md"
            local.parent.mkdir(parents=True)
            local.write_text("LOCAL RULES\n", encoding="utf-8")
            agents = target / "AGENTS.md"
            agents.write_text("LOCAL ENTRY\n", encoding="utf-8")

            operations, _lock = self.plan(target, source_commit="b" * 40)
            vendor.apply_operations(target, operations)

            self.assertEqual("LOCAL RULES\n", local.read_text(encoding="utf-8"))
            self.assertEqual("LOCAL ENTRY\n", agents.read_text(encoding="utf-8"))

    @unittest.skipUnless(os.name == "posix", "POSIX script permissions")
    def test_vendor_preserves_local_tool_modes_across_replacements(self) -> None:
        relative = ".agents/tools/verify_governance.py"
        data = (ROOT / relative).read_bytes()
        for mode in (0o755, 0o550, 0o640, 0o1750):
            for same_bytes in (True, False):
                with self.subTest(mode=oct(mode), same_bytes=same_bytes), tempfile.TemporaryDirectory() as tmp:
                    target = Path(tmp)
                    script = target / relative
                    script.parent.mkdir(parents=True)
                    script.write_bytes(data if same_bytes else b"# previous version\n")
                    script.chmod(mode)
                    # Model a prior installed version. A different untracked
                    # local file must survive the initial preparation.
                    if not same_bytes:
                        data_before = script.read_bytes()
                        entry = dict(path=relative, size=len(data_before),
                                     sha256=vendor.sha256_bytes(data_before))
                        (target / ".agents/governance.lock.json").write_text(
                            json.dumps({"files": [entry]}), encoding="utf-8")
                    operations, _ = self.plan(target)
                    vendor.apply_operations(target, operations)
                    self.assertEqual(data, script.read_bytes())
                    self.assertEqual(mode & 0o777, stat.S_IMODE(script.stat().st_mode))
                    if mode == 0o755:
                        subprocess.run([str(script), "--help"], cwd=target, check=True,
                                       capture_output=True, timeout=15)

    def test_unmanaged_new_paths_preserved_on_first_prepare_and_upgrade(self):
        for relative in (".agents/tools/repository_layout.py",
                         ".agents/protocol/REPOSITORY_QUALITY_V1.md"):
            for upgrade in (False, True):
                with self.subTest(path=relative, upgrade=upgrade), tempfile.TemporaryDirectory() as tmp:
                    target = Path(tmp)
                    if upgrade:
                        ops, lock = self.plan(target)
                        vendor.apply_operations(target, ops)
                        lock["files"] = [f for f in lock["files"] if f["path"] != relative]
                        (target / ".agents/governance.lock.json").write_text(json.dumps(lock))
                    file = target / relative
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes(b"local-only")
                    def snapshot():
                        return {p.relative_to(target): p.read_bytes()
                                for p in target.rglob("*") if p.is_file()}
                    before = snapshot()
                    with self.assertRaisesRegex(ValueError, "unmanaged local path"):
                        self.plan(target, source_commit="b" * 40)
                    with self.assertRaisesRegex(ValueError, "unmanaged local path"):
                        vendor.plan_vendor(ROOT, target, "b" * 40, "test-author",
                                           "2026-12-12T00:00:00Z", verify_source_revision=False,
                                           allow_dirty_vendored=True)
                    self.assertEqual(before, snapshot())

    @unittest.skipUnless(os.name == "posix", "requires symlinks")
    def test_new_entry_cannot_alias_existing_local_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            relative = ".agents/tools/repository_layout.py"
            tool = target / relative
            tool.parent.mkdir(parents=True)
            local = target / "local.py"
            local.write_bytes((ROOT / relative).read_bytes())
            tool.symlink_to(local)
            with self.assertRaisesRegex(ValueError, "aliases another destination"):
                self.plan(target)
            self.assertTrue(tool.is_symlink())
            self.assertFalse((target / ".agents/governance.lock.json").exists())

    def test_partial_lock_cannot_claim_local_path_with_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            relative = ".agents/tools/review_transfer.py"
            local = target / relative
            local.parent.mkdir(parents=True)
            local.write_bytes(b"local work")
            (target / ".agents/governance.lock.json").write_text(
                json.dumps({"files": [{"path": relative}]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unmanaged local path"):
                vendor.plan_vendor(ROOT, target, "b" * 40, "fixture",
                                   "2026-12-12T00:00:00Z", verify_source_revision=False,
                                   allow_dirty_vendored=True)
            self.assertEqual(local.read_bytes(), b"local work")

    @unittest.skipUnless(os.name == "posix", "POSIX script permissions")
    def test_vendor_new_tool_does_not_inherit_source_execute_bits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            operations, _ = self.plan(target)
            vendor.apply_operations(target, operations)
            script = target / ".agents/tools/verify_governance.py"
            self.assertEqual(0, script.stat().st_mode & 0o111)

    @unittest.skipUnless(os.name == "posix", "POSIX script permissions")
    def test_vendor_mode_failure_leaves_original_tool_in_place(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            relative = ".agents/tools/verify_governance.py"
            script = target / relative
            script.parent.mkdir(parents=True)
            script.write_bytes(b"previous")
            script.chmod(0o750)
            with patch.object(os, "fchmod", side_effect=OSError("mode failure")):
                with self.assertRaisesRegex(OSError, "mode failure"):
                    vendor.apply_operations(target, [(relative, b"new", "replace")])
            self.assertEqual(b"previous", script.read_bytes())
            self.assertEqual(0o750, stat.S_IMODE(script.stat().st_mode))
            self.assertEqual([script], list(script.parent.iterdir()))

    def test_adoption_metadata_rejects_false_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            with self.assertRaisesRegex(ValueError, "must not claim"):
                vendor.plan_vendor(
                    ROOT,
                    target,
                    "c" * 40,
                    "test-author",
                    "2026-08-18T00:00:00Z",
                    "proposed",
                    "test-maintainer",
                    "2026-08-18T00:01:00Z",
                    verify_source_revision=False,
                )

    def test_vendor_cli_default_is_no_write_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            source_commit = vendor.git_output(ROOT, "rev-parse", "HEAD")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                result = vendor.main(
                    [
                        "--target",
                        str(target),
                        "--source-commit",
                        source_commit,
                        "--prepared-by",
                        "test-author",
                        "--prepared-at",
                        "2026-08-18T00:00:00Z",
                    ]
                )

            output = stdout.getvalue()
            self.assertEqual(0, result)
            self.assertIn("DRY-RUN:", output)
            self.assertIn("No files written.", output)
            self.assertEqual([], list(target.iterdir()))

    def test_local_markdown_links_resolve(self) -> None:
        link_pattern = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
        errors: list[str] = []
        for path in ROOT.rglob("*.md"):
            if ".git" in path.parts:
                continue
            text = path.read_text(encoding="utf-8")
            for target in link_pattern.findall(text):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_path = target.split("#", 1)[0]
                if not target_path:
                    continue
                resolved = (path.parent / target_path).resolve()
                if not resolved.exists():
                    errors.append(f"{path.relative_to(ROOT)} -> {target}")
        self.assertEqual([], errors)

    def test_json_files_parse(self) -> None:
        for path in ROOT.rglob("*.json"):
            if ".git" in path.parts:
                continue
            json.loads(path.read_text(encoding="utf-8"))

    def test_bootstrap_contract_coverage_is_bidirectional(self) -> None:
        path = ROOT / "docs/specs/AGENT_DEVELOPMENT_GOVERNANCE_BOOTSTRAP_V0.md"
        text = path.read_text(encoding="utf-8")
        contracts = set(re.findall(r"^### (CTR-[A-Z0-9-]+) —", text, re.MULTILINE))
        acceptance_refs: set[str] = set()
        for line in re.findall(r"^- Contracts: (.+)$", text, re.MULTILINE):
            acceptance_refs.update(re.findall(r"`(CTR-[A-Z0-9-]+)`", line))
        coverage_rows = set(
            re.findall(r"^\| `(CTR-[A-Z0-9-]+)` \|", text, re.MULTILINE)
        )
        self.assertTrue(contracts)
        self.assertEqual(contracts, acceptance_refs)
        self.assertEqual(contracts, coverage_rows)

    def test_adoption_template_has_required_sections_in_order(self) -> None:
        path = ROOT / ".agents/templates/GOVERNANCE_ADOPTION_SPEC_TEMPLATE.md"
        text = path.read_text(encoding="utf-8")
        required = [
            "## 1. Goal",
            "## 2. Scope and non-goals",
            "## 3. Authority and dependencies",
            "## 4. Current State",
            "## 5. Observations",
            "## 6. Claims and assumptions",
            "## 7. Evidence relations",
            "## 8. Decisions",
            "## 9. Contracts",
            "## 10. Acceptance",
            "## 11. Alternatives and disposition",
            "## 12. Migration, compatibility, and rollback",
            "## 13. Open questions",
        ]
        positions = [text.index(section) for section in required]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("### EVD-ADOPT-001", text)
        self.assertIn("### EVD-ADOPT-002", text)

        observation = text.split("### OBS-ADOPT-002", 1)[1].split(
            "### OBS-ADOPT-003", 1
        )[0]
        self.assertIn("python3 tools/vendor.py", observation)
        self.assertNotIn("--dry-run", observation)
        self.assertNotIn("--apply", observation)

    def test_adoption_template_contract_coverage_and_acceptance_fields(self) -> None:
        path = ROOT / ".agents/templates/GOVERNANCE_ADOPTION_SPEC_TEMPLATE.md"
        text = path.read_text(encoding="utf-8")
        contracts = set(re.findall(r"^### (CTR-ADOPT-[A-Z0-9-]+) —", text, re.MULTILINE))
        acceptance_refs: set[str] = set()
        items = re.split(r"(?=^### ACC-ADOPT-[A-Z0-9-]+ —)", text, flags=re.MULTILINE)
        acceptance_items = [item for item in items if item.startswith("### ACC-ADOPT-")]
        self.assertTrue(acceptance_items)
        for item in acceptance_items:
            for field in (
                "- Contracts:",
                "- Method:",
                "- Environment:",
                "- Required evidence:",
                "- Expected result:",
                "- Failure condition:",
            ):
                self.assertIn(field, item)
            acceptance_refs.update(re.findall(r"`(CTR-ADOPT-[A-Z0-9-]+)`", item.split("### Contract coverage", 1)[0]))
        coverage_rows = set(re.findall(r"^\| `(CTR-ADOPT-[A-Z0-9-]+)` \|", text, re.MULTILINE))
        self.assertEqual(contracts, acceptance_refs)
        self.assertEqual(contracts, coverage_rows)

    def test_bootstrap_decisions_and_acceptance_have_required_fields(self) -> None:
        path = ROOT / "docs/specs/AGENT_DEVELOPMENT_GOVERNANCE_BOOTSTRAP_V0.md"
        text = path.read_text(encoding="utf-8")
        decision_items = [
            item for item in re.split(r"(?=^### DEC-[A-Z0-9-]+ —)", text, flags=re.MULTILINE)
            if item.startswith("### DEC-")
        ]
        self.assertTrue(decision_items)
        for item in decision_items:
            for field in (
                "- Decision owner:",
                "- Decision:",
                "- Rejected alternative",
                "- Reason:",
                "- Owner input remaining:",
            ):
                self.assertIn(field, item)
        acceptance_items = [
            item for item in re.split(r"(?=^### ACC-GOV-[A-Z0-9-]+ —)", text, flags=re.MULTILINE)
            if item.startswith("### ACC-GOV-")
        ]
        self.assertTrue(acceptance_items)
        for item in acceptance_items:
            for field in (
                "- Contracts:",
                "- Method:",
                "- Environment:",
                "- Required evidence:",
                "- Expected result:",
                "- Failure condition:",
            ):
                self.assertIn(field, item)

    def test_distribution_version_is_coherent(self) -> None:
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        manifest = json.loads(
            (ROOT / "distribution/manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(version, manifest["version"])
        # Accepted authority spec files are byte-frozen; their embedded
        # PROTOCOL/FORMAT versions intentionally stay at their accepted values
        # and are excluded from the release-version coherence check.
        for relative in (
            ".agents/README.md",
            ".agents/templates/consumer/governance.lock.json",
            "README.md",
        ):
            self.assertIn(version, (ROOT / relative).read_text(encoding="utf-8"))

    def test_vendored_surface_is_self_contained(self) -> None:
        """Distributed files must not depend on source-only authority paths."""
        forbidden = ("docs/specs/AGENT_", "docs/guides/")
        for entry in build_manifest.build_manifest(ROOT)["files"]:
            text = (ROOT / entry["path"]).read_text(encoding="utf-8")
            for marker in forbidden:
                self.assertNotIn(
                    marker,
                    text,
                    f"{entry['path']} references source-only path {marker}; the "
                    "vendored surface must stay self-contained",
                )

    def test_model_convergence_surface_is_distributed_and_conditional(self) -> None:
        """The convergence obligation ships in the vendored surface, applied conditionally."""
        grammar = (ROOT / ".agents/README.md").read_text(encoding="utf-8")
        preflight = (
            ROOT / ".agents/skills/spec-governance/modes/PREFLIGHT.md"
        ).read_text(encoding="utf-8")
        review = (
            ROOT / ".agents/skills/spec-governance/modes/REVIEW.md"
        ).read_text(encoding="utf-8")
        for name, text in (
            ("grammar", grammar),
            ("PREFLIGHT", preflight),
            ("REVIEW", review),
        ):
            self.assertIn("TEMPORARY_BRIDGE", text, f"{name} lacks dispositions")
            self.assertIn("exit condition", text, f"{name} lacks bridge exits")
        for name, text in (("grammar", grammar), ("PREFLIGHT", preflight)):
            self.assertIn(
                "legacy state stores", text, f"{name} lacks the trigger set"
            )
        self.assertIn("multiple independently maintained executable models", grammar)
        self.assertIn("no global census", preflight)
        self.assertIn("OLD_EXECUTION_PATH_RETIRED", review)
        self.assertIn("RECOVERY_DOES_NOT_REVIVE_OLD_PATH", review)
        conditional = (
            "# Remaining fields are required only when MODEL_CONVERGENCE_APPLICABLE = YES"
        )
        for name, relative in (
            ("Change Brief", ".agents/templates/CHANGE_BRIEF_TEMPLATE.md"),
            ("Review Record", ".agents/templates/REVIEW_RECORD_TEMPLATE.md"),
        ):
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("MODEL_CONVERGENCE_APPLICABLE = YES | NO", text)
            self.assertIn(conditional, text, f"{name} fields are not conditional")
        self.assertIn(
            "RETIRE", (ROOT / ".agents/templates/CHANGE_BRIEF_TEMPLATE.md").read_text(encoding="utf-8")
        )
        record = (ROOT / ".agents/templates/REVIEW_RECORD_TEMPLATE.md").read_text(encoding="utf-8")
        self.assertIn("NEW_PATH_USABLE", record)
        self.assertIn("NON_REVIVAL_EVIDENCE", record)


if __name__ == "__main__":
    unittest.main()
