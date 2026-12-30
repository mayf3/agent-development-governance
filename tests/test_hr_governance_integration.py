import pathlib
import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools" / "governance"))

import hr_governance_integration as hgi
import verify_publish_18770_smoke as smoke


class TestHrGovernanceIntegration(unittest.TestCase):
    def test_cto_role_upgrade_packet_is_valid_and_compact(self):
        packet_path = (
            REPO_ROOT
            / "tools"
            / "governance"
            / "hr-change-requests"
            / "cto-workbench-factory-role-upgrade.json"
        )
        packet = json.loads(packet_path.read_text(encoding="utf-8"))
        errors = hgi.validate_role_upgrade_packet(packet, existing_agents_md_lines=120)
        self.assertEqual(errors, [])
        self.assertTrue(packet.get("domainId"))
        self.assertTrue(packet.get("definitionVersionId"))
        self.assertTrue(packet["input"].get("targetPrincipalId"))

    def test_rejects_agents_md_line_cap_overflow(self):
        packet_path = (
            REPO_ROOT
            / "tools"
            / "governance"
            / "hr-change-requests"
            / "cto-workbench-factory-role-upgrade.json"
        )
        packet = json.loads(packet_path.read_text(encoding="utf-8"))
        errors = hgi.validate_role_upgrade_packet(packet, existing_agents_md_lines=148)
        self.assertTrue(any("150" in e for e in errors))

    def test_rejects_invalid_change_type_and_short_reason(self):
        bad = {
            "workflow_definition_key": "agent-role-upgrade-v1",
            "idempotency_key": "test-idem-key-1234",
            "input": {
                "targetAgentId": "agt_cto-agent",
                "changeType": "unknown_type",
                "changeSummary": "too short",
                "reason": "short",
                "affectedFiles": ["AGENTS.md"],
                "changeDetails": "ok",
            },
        }
        errors = hgi.validate_role_upgrade_packet(bad)
        self.assertTrue(any("changeType" in e for e in errors))
        self.assertTrue(any("changeSummary" in e for e in errors))
        self.assertTrue(any("reason" in e for e in errors))

    def test_circuit_breaker_evaluator(self):
        healthy = hgi.evaluate_circuit_breaker_snapshot(
            {"breakers": [{"workflow_key": "wf-a", "state": "CLOSED"}], "stale_running_count": 0}
        )
        self.assertTrue(healthy["healthy"])
        self.assertEqual(healthy["tripped_count"], 0)

        tripped = hgi.evaluate_circuit_breaker_snapshot(
            {
                "breakers": [
                    {"workflow_key": "wf-a", "state": "CLOSED"},
                    {"workflow_key": "wf-b", "state": "OPEN"},
                ],
                "stale_running_count": 2,
            }
        )
        self.assertFalse(tripped["healthy"])
        self.assertEqual(tripped["tripped_count"], 1)
        self.assertEqual(tripped["tripped_keys"], ["wf-b"])
        self.assertEqual(tripped["stale_running_count"], 2)

    def test_lean_proof_gate_passes_on_all_fourteen_modules(self):
        res = hgi.check_lean_proof_gate(REPO_ROOT)
        self.assertTrue(res["passed"], f"Unexpected findings: {res}")
        self.assertEqual(
            sorted(res["checked_files"]),
            [
                "ActiveDispatchAndHumanRoutingLiveness.lean",
                "AutoPublishSafetyAndIdempotency.lean",
                "ControlPlaneRecoveryAndOrphanClosure.lean",
                "CrossLayerContractAndAssistanceClosure.lean",
            "CrossLayerContractTotalityAndLedgerSafety.lean",
                "DeliveryAccountabilityAndHonestClosure.lean",
                "ExecutionLivenessAndProgress.lean",
                "GovernanceClosureAndSoD.lean",
                "KnowledgeQualityAndPublicBoundary.lean",
                "MultiWorkbenchContractAndRollback.lean",
                "OwnerPendingTerminationAndTTL.lean",
                "PlatformAuthAndPublishPrecondition.lean",
                "QueueFairnessAndReviewerScaling.lean",
                "SystemResilienceAndBlastRadius.lean",
                "TriggerAndEventLiveness.lean",
                "WorkbenchFactoryAndLiveness.lean",
                "WorkflowSupervision.lean",
            ],
        )

    def test_assistance_sla_forces_human_escalation_on_timeout(self):
        under = hgi.check_assistance_sla(elapsed_hours=2.5, sla_hours=4.0, status="OPEN")
        self.assertFalse(under["must_escalate_to_human"])
        self.assertEqual(under["status"], "OPEN")

        breached = hgi.check_assistance_sla(elapsed_hours=5.8, sla_hours=4.0, status="OPEN")
        self.assertTrue(breached["must_escalate_to_human"])
        self.assertEqual(breached["status"], "ESCALATED_TO_HUMAN")

    def test_separation_of_duties_and_bounded_delegation(self):
        # Writer self-approval must be rejected
        self_approve = hgi.check_separation_of_duties(
            owner="agt_blog-agent",
            effective_author="agt_blog-agent",
            reviewer="agt_blog-agent",
            ticket_scope="blog-agents-md",
        )
        self.assertFalse(self_approve["admitted"])

        # Valid 1-hop delegation with independent reviewer must pass
        valid_del = hgi.check_separation_of_duties(
            owner="agt_blog-agent",
            effective_author="agt_build-in-public-agent",
            reviewer="agt_hr-agent",
            ticket_scope="blog-agents-md",
            delegation={
                "active": True,
                "delegator": "agt_blog-agent",
                "delegatee": "agt_build-in-public-agent",
                "scope": "blog-agents-md",
                "hop_depth": 1,
            },
        )
        self.assertTrue(valid_del["admitted"])

        # Transitive 2-hop delegation must be rejected
        hop2 = hgi.check_separation_of_duties(
            owner="agt_blog-agent",
            effective_author="agt_other",
            reviewer="agt_hr-agent",
            ticket_scope="blog-agents-md",
            delegation={
                "active": True,
                "delegator": "agt_blog-agent",
                "delegatee": "agt_other",
                "scope": "blog-agents-md",
                "hop_depth": 2,
            },
        )
        self.assertFalse(hop2["admitted"])

    def test_config_compression_semantic_conservation(self):
        ok = hgi.check_config_compression_conservation(
            line_count=138,
            local_rules=["role_boundary", "skill_ref_main"],
            shared_rules=["token_anti_leak", "endpoint_routing", "http_409_terminal_wait"],
            required_rules=["role_boundary", "token_anti_leak", "http_409_terminal_wait"],
        )
        self.assertTrue(ok["admitted"])

        dropped = hgi.check_config_compression_conservation(
            line_count=36,
            local_rules=["role_boundary"],
            shared_rules=["token_anti_leak"],
            required_rules=["role_boundary", "token_anti_leak", "http_409_terminal_wait"],
        )
        self.assertFalse(dropped["admitted"])
        self.assertEqual(dropped["missing_required_rules"], ["http_409_terminal_wait"])

    def test_dry_run_submission_matches_frozen_contract(self):
        packet_path = (
            REPO_ROOT
            / "tools"
            / "governance"
            / "hr-change-requests"
            / "cto-workbench-factory-role-upgrade.json"
        )
        packet = json.loads(packet_path.read_text(encoding="utf-8"))
        out = hgi.submit_role_upgrade(packet, dry_run=True)
        self.assertEqual(out["mode"], "dry_run")
        payload = out["payload"]
        self.assertEqual(
            set(payload.keys()),
            {"domainId", "definitionVersionId", "externalReference", "metadata", "contextPayload"},
        )
        self.assertEqual(payload["domainId"], packet["domainId"])
        self.assertEqual(payload["definitionVersionId"], packet["definitionVersionId"])
        self.assertEqual(payload["externalReference"], packet["idempotency_key"])
        self.assertEqual(payload["contextPayload"]["targetAgentId"], "agt_cto-agent")
        self.assertEqual(
            payload["contextPayload"]["targetPrincipalId"],
            packet["input"]["targetPrincipalId"],
        )

    def test_round2_hardening_repair_l4_and_smoke_self_test(self):
        req_dir = REPO_ROOT / "tools" / "governance" / "hr-change-requests"

        r2 = json.loads((req_dir / "hr-round2-agents-md-hardening-pack.json").read_text(encoding="utf-8"))
        self.assertEqual(len(r2["four_hardening_rules"]), 4)
        self.assertEqual(len(r2["target_agents"]), 7)
        self.assertEqual(r2["hygiene_cap"]["AGENTS.md_max_lines"], 150)

        repair = json.loads((req_dir / "hr-bip-single-platform-dist-v1-repair.json").read_text(encoding="utf-8"))
        self.assertEqual(repair["workflow_definition_key"], "hr_bip_definition_repair_v1")
        self.assertEqual(repair["target_workflow_definition_key"], "single_platform_dist_v1")
        self.assertGreaterEqual(len(repair["required_definition_changes"]), 4)

        l4_patch = json.loads((req_dir / "hr-l4-circuit-breaker-patch.json").read_text(encoding="utf-8"))
        self.assertEqual(l4_patch["target_scheduler_job_name"], "HR L4 治理层")
        self.assertIn("/api/circuit-breaker", l4_patch["additive_prompt_text"])

        smoke_res = smoke.run_self_test()
        self.assertEqual(smoke_res["self_test"], "PASS")


    def test_knowledge_curation_template_and_trigger_liveness(self):
        tpl_path = REPO_ROOT / "tools" / "governance" / "workflow-templates" / "knowledge_curation_v1.json"
        tpl = json.loads(tpl_path.read_text(encoding="utf-8"))
        self.assertEqual(tpl["definition_key"], "knowledge_curation_v1")
        self.assertEqual(tpl["semantic_model_version"], 3)
        self.assertGreaterEqual(len(tpl["nodes"]), 9)
        self.assertGreaterEqual(len(tpl["transitions"]), 12)
        node_keys = {n["node_key"] for n in tpl["nodes"]}
        for t in tpl["transitions"]:
            self.assertIn(t["source_node_key"], node_keys)
            self.assertIn(t["target_node_key"], node_keys)

    def test_execution_liveness_anti_livelock_and_watchdog_coverage(self):
        r1 = hgi.evaluate_build_submission_gate(
            baseline_sha="7c83141",
            submitted_sha="7c83141",
            verified_obligations=0,
            total_obligations=4,
            tests_passed=False,
            zero_progress_returns=0,
        )
        self.assertEqual(r1["decision"], "RETURN_TO_BUILD")
        self.assertEqual(r1["zero_progress_returns"], 1)

        r2 = hgi.evaluate_build_submission_gate(
            baseline_sha="7c83141",
            submitted_sha="7c83141",
            verified_obligations=0,
            total_obligations=4,
            tests_passed=False,
            zero_progress_returns=1,
        )
        self.assertEqual(r2["decision"], "CIRCUIT_BREAK_ESCALATE")

        stub = hgi.evaluate_build_submission_gate(
            baseline_sha="7c83141",
            submitted_sha="b96c714",
            verified_obligations=1,
            total_obligations=4,
            tests_passed=True,
        )
        self.assertFalse(stub["admitted"])
        self.assertEqual(stub["decision"], "RETURN_TO_BUILD")

        ok = hgi.evaluate_build_submission_gate(
            baseline_sha="7c83141",
            submitted_sha="abc1234",
            verified_obligations=4,
            total_obligations=4,
            tests_passed=True,
        )
        self.assertTrue(ok["admitted"])
        self.assertEqual(ok["decision"], "APPROVE_COMPLETED")

        blind = hgi.evaluate_watchdog_coverage_and_auth(["OPEN"], 401)
        self.assertFalse(blind["ready"])
        self.assertEqual(blind["missing_statuses"], ["OWNER_PENDING"])
        self.assertFalse(blind["sink_auth_ok"])

        ready = hgi.evaluate_watchdog_coverage_and_auth(["OPEN", "OWNER_PENDING"], 200)
        self.assertTrue(ready["ready"])

        owner_pending_breach = hgi.check_assistance_sla(elapsed_hours=5.0, sla_hours=4.0, status="OWNER_PENDING")
        self.assertTrue(owner_pending_breach["must_escalate_to_human"])

    def test_control_plane_recovery_and_orphan_closure_gates(self):
        self_rec = hgi.evaluate_control_plane_stratification(
            target_tier="patrol", executor_tier="patrol", executor_fenced=False
        )
        self.assertFalse(self_rec["admitted"])
        ok_rec = hgi.evaluate_control_plane_stratification(
            target_tier="patrol", executor_tier="admin", executor_fenced=False
        )
        self.assertTrue(ok_rec["admitted"])

        orphans = hgi.evaluate_post_unfence_orphan_sweep(
            pending_visit_ids=["v1", "v2", "v3"],
            delivery_failed_not_executed_visit_ids=["v2", "v3", "v9"],
        )
        self.assertFalse(orphans["clean"])
        self.assertEqual(orphans["orphan_visit_ids"], ["v2", "v3"])
        self.assertEqual(orphans["required_action"], "CANCEL_AND_REDISPATCH_OR_REENTER")

        clean = hgi.evaluate_post_unfence_orphan_sweep(
            pending_visit_ids=["v1"], delivery_failed_not_executed_visit_ids=["v9"]
        )
        self.assertTrue(clean["clean"])

        drift = hgi.evaluate_atomic_contract_parity([
            {"name": "agentcore-cron", "producer_version": 3, "consumer_version": 2},
            {"name": "distribution.sqlite3", "producer_version": 2, "consumer_version": 2},
        ])
        self.assertFalse(drift["compatible"])
        self.assertEqual(drift["drifted"][0]["name"], "agentcore-cron")

        parity = hgi.evaluate_atomic_contract_parity([
            {"name": "agentcore-cron", "producer_version": 3, "consumer_version": 3},
        ])
        self.assertTrue(parity["compatible"])

        unsafe = hgi.evaluate_drain_before_restart(active_turns=2, new_dispatch_paused=True)
        self.assertFalse(unsafe["safe_to_restart"])
        safe = hgi.evaluate_drain_before_restart(active_turns=0, new_dispatch_paused=True)
        self.assertTrue(safe["safe_to_restart"])



    def test_wave2_formal_gates_modules_7_8_9(self):
        # Module 7: queue fairness & reviewer scaling
        starved = hgi.evaluate_reviewer_queue_fairness(
            cron_arrivals=5,
            service_rate=4,
            reserved_review_slots=0,
            reviewer_pool_size=1,
            wait_minutes=75,
            sla_minutes=60,
            fallback_reviewer_available=False,
        )
        self.assertFalse(starved["fair"])
        self.assertTrue(starved["cron_saturated_without_reservation"])

        scaled = hgi.evaluate_reviewer_queue_fairness(
            cron_arrivals=10,
            service_rate=4,
            reserved_review_slots=2,
            reviewer_pool_size=3,
            wait_minutes=75,
            sla_minutes=60,
            fallback_reviewer_available=True,
        )
        self.assertTrue(scaled["fair"])
        self.assertEqual(scaled["sharded_review_throughput"], 6)
        self.assertTrue(scaled["must_reassign"])

        # Module 8: multi-workbench schema evolution & rollback
        drifted = hgi.evaluate_schema_evolution_guard(
            removed_fields=0,
            renamed_fields=1,
            shadow_verified=True,
            backup_present=True,
            rollback_tested=True,
            atomic_cutover=True,
        )
        self.assertFalse(drifted["admitted"])

        safe_mig = hgi.evaluate_schema_evolution_guard(
            removed_fields=0,
            renamed_fields=0,
            shadow_verified=True,
            backup_present=True,
            rollback_tested=True,
            atomic_cutover=True,
        )
        self.assertTrue(safe_mig["admitted"])

        # Module 9: knowledge quality & public boundary non-interference
        leak = hgi.evaluate_knowledge_public_boundary(
            source_reviewed=True,
            human_verified=False,
            quality_score=95,
            min_quality_floor=70,
            duplicate_score=5,
            max_duplicate_threshold=20,
            target_visibility="publicExternal",
        )
        self.assertFalse(leak["admitted"])

        unreviewed = hgi.evaluate_knowledge_public_boundary(
            source_reviewed=False,
            human_verified=False,
            quality_score=95,
            min_quality_floor=70,
            duplicate_score=5,
            max_duplicate_threshold=20,
            target_visibility="internalKB",
        )
        self.assertFalse(unreviewed["admitted"])

        pub_ok = hgi.evaluate_knowledge_public_boundary(
            source_reviewed=True,
            human_verified=True,
            quality_score=90,
            min_quality_floor=70,
            duplicate_score=10,
            max_duplicate_threshold=20,
            target_visibility="publicExternal",
        )
        self.assertTrue(pub_ok["admitted"])

    def test_platform_health_audit_cli_smoke(self):
        import tempfile
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "governance"))
        import platform_health_audit as pha

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "control").mkdir()
            (root / "workflow-execution").mkdir()
            (root / "scheduler").mkdir()
            (root / "control" / "turn-recovery-v3.json").write_text(
                json.dumps({"runtimeEpoch": "e1", "records": {}}), encoding="utf-8"
            )
            (root / "workflow-execution" / "attempts.jsonl").write_text("", encoding="utf-8")
            (root / "scheduler" / "jobs.json").write_text(json.dumps({"jobs": []}), encoding="utf-8")
            rep = pha.run_platform_audit(
                agent_core_dir=root,
                cron_bin=root / "nonexistent-cron",
                release_link=root / "nonexistent-rel",
            )
            self.assertEqual(rep["overall"], "HEALTHY")


    def test_module_10_platform_auth_and_publish_precondition(self):
        exp = hgi.evaluate_platform_auth_and_publish_precondition(
            platform="xiaohongshu",
            session_valid=False,
            human_inbox_ready=True,
            exposes_raw_secret=False,
            release_validated=True,
            human_approval_granted=True,
        )
        self.assertFalse(exp["admitted"])
        self.assertTrue(exp["must_notify_human_reauth"])

        leak = hgi.evaluate_platform_auth_and_publish_precondition(
            platform="wechat_mp",
            session_valid=True,
            human_inbox_ready=True,
            exposes_raw_secret=True,
            release_validated=True,
            human_approval_granted=True,
        )
        self.assertFalse(leak["admitted"])

        ok = hgi.evaluate_platform_auth_and_publish_precondition(
            platform="zhihu",
            session_valid=True,
            human_inbox_ready=True,
            exposes_raw_secret=False,
            release_validated=True,
            human_approval_granted=True,
        )
        self.assertTrue(ok["admitted"])
        self.assertFalse(ok["must_notify_human_reauth"])


    def test_needs_review_alert_and_return_rework_schema_compat(self):
        import tempfile, sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "governance"))
        import platform_health_audit as pha

        # 1. Verify cto_workbench_build_order_v2 allows v3 RETURN metadata fields
        tpl = json.loads(
            (Path(__file__).resolve().parents[1] / "tools" / "governance" / "workflow-templates" / "cto_workbench_build_order_v2.json").read_text(encoding="utf-8")
        )
        ret_tr = [t for t in tpl["transitions"] if t["transition_key"] == "verify_return_rework"][0]
        props = ret_tr["submission_schema"]["properties"]
        for k in ("rootCauseNodeVisitId", "reasonCode", "reason", "relatedSubmissionIds"):
            self.assertIn(k, props)

        # 2. Verify NEEDS_REVIEW raises ALERT_NEEDS_REVIEW
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "control").mkdir()
            (root / "workflow-execution").mkdir()
            (root / "scheduler").mkdir()
            (root / "control" / "turn-recovery-v3.json").write_text(json.dumps({"records": {}}), encoding="utf-8")
            (root / "workflow-execution" / "attempts.jsonl").write_text(
                json.dumps({
                    "workflowInstanceId": "12f860d4-0000-0000-0000-000000000000",
                    "agentId": "agt_hr-agent",
                    "kind": "readback_checked",
                    "expectedState": "NEEDS_REVIEW",
                    "reason": "unfinished_visit_recheck",
                }) + "\n",
                encoding="utf-8",
            )
            (root / "scheduler" / "jobs.json").write_text(json.dumps({"jobs": []}), encoding="utf-8")
            rep = pha.run_platform_audit(agent_core_dir=root, cron_bin=root / "x", release_link=root / "y")
            self.assertEqual(rep["overall"], "ALERT")
            self.assertEqual(rep["workflow_attempts"]["status"], "ALERT_NEEDS_REVIEW")
            self.assertEqual(rep["workflow_attempts"]["needs_review_count"], 1)


    def test_module_11_all_templates_cross_layer_witness_and_assistance_closure(self):
        tpl_dir = Path(__file__).resolve().parents[1] / "tools" / "governance" / "workflow-templates"
        tpl_files = sorted(tpl_dir.glob("*.json"))
        # Business templates moved to their owning repositories; the two still here are
        # registered legacy debt in .agents/local/repository-scope.json.
        self.assertGreaterEqual(len(tpl_files), 2)
        for tf in tpl_files:
            tpl = json.loads(tf.read_text(encoding="utf-8"))
            res = hgi.audit_workflow_template_cross_layer_witnesses(tpl)
            self.assertTrue(res["passed"], f"{tf.name} failed cross-layer witness check: {res['violations']}")

        # Negative test: unsatisfiable RETURN schema caught immediately
        bad_tpl = {
            "definition_key": "bad_return_demo",
            "transitions": [{
                "transition_key": "reject",
                "transition_effect": "RETURN",
                "submission_schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["note"],
                    "properties": {"note": {"type": "string"}},
                },
            }],
        }
        bad_res = hgi.audit_workflow_template_cross_layer_witnesses(bad_tpl)
        self.assertFalse(bad_res["passed"])

        # Module 11 assistance closure & projection parity
        drifted = hgi.evaluate_cross_layer_assistance_closure(
            covers_open=True,
            covers_owner_pending=False,
            covers_needs_review=False,
            live_sink_port=18768,
            requester_id="agt_hr-agent",
            responder_id="agt_hr-agent",
            escalates_to_human_on_sla=False,
            downstream_required_fields=3,
            upstream_provided_fields=1,
            external_refs_verified=False,
        )
        self.assertFalse(drifted["admitted"])
        self.assertEqual(len(drifted["violations"]), 5)

        closed = hgi.evaluate_cross_layer_assistance_closure(
            covers_open=True,
            covers_owner_pending=True,
            covers_needs_review=True,
            live_sink_port=18765,
            requester_id="agt_hr-agent",
            responder_id="agt_qa-reviewer",
            escalates_to_human_on_sla=True,
            downstream_required_fields=3,
            upstream_provided_fields=3,
            external_refs_verified=True,
        )
        self.assertTrue(closed["admitted"])


    def test_module_12_owner_pending_reconciler_bounded_exit_and_zero_human_noise(self):
        from tools.governance import owner_pending_reconciler as opr

        # Internal faults NEVER route to human_inbox at any age, and ALWAYS leave OWNER_PENDING past 4h
        for fc in ("missing_upstream_input", "stale_definition_or_superseded", "domain_arbiter_resolvable"):
            d_early = opr.decide_owner_pending_action("OWNER_PENDING", fc, age_hours=1.0)
            self.assertEqual(d_early["notify_target"], "none")
            self.assertTrue(d_early["must_wake_principal"])

            d_mid = opr.decide_owner_pending_action("OWNER_PENDING", fc, age_hours=8.0)
            self.assertEqual(d_mid["next_state"], "REASSIGNED_TO_ARBITER")
            self.assertNotEqual(d_mid["notify_target"], "human_inbox")
            self.assertTrue(d_mid["must_wake_principal"])

            d_over = opr.decide_owner_pending_action("OWNER_PENDING", fc, age_hours=25.0)
            self.assertNotEqual(d_over["next_state"], "OWNER_PENDING")
            self.assertNotEqual(d_over["notify_target"], "human_inbox")

        # Human-only fault routes to human_inbox past 4h and auto-defers past 24h
        d_hum = opr.decide_owner_pending_action("OWNER_PENDING", "human_only_policy_or_auth", age_hours=8.0)
        self.assertEqual(d_hum["next_state"], "HUMAN_REQUIRED")
        self.assertEqual(d_hum["notify_target"], "human_inbox")
        d_def = opr.decide_owner_pending_action("OWNER_PENDING", "human_only_policy_or_auth", age_hours=25.0)
        self.assertEqual(d_def["next_state"], "DEFERRED")


    def test_qa_feedback_loop_helper_and_upgraded_template(self):
        from tools.governance import qa_feedback_loop_helper as qfh

        bad = qfh.check_trailing_components("写完了，欢迎点赞关注，欢迎提建议。")
        self.assertFalse(bad["passed"])
        self.assertIn("missing_10s_fill_in_blank_comment_hook", bad["issues"])

        good_md = (
            "一页决策表正文...\n"
            "你正在用什么工具 + 卡在哪个场景？直接评论区回一句，我把高频坑补进下一版。\n"
            "完整问答统一归档在 map.mayf3.com/qa。"
        )
        good = qfh.check_trailing_components(good_md, expected_funnel="map.mayf3.com/qa")
        self.assertTrue(good["passed"], good)

        card = qfh.render_14d_tracking_card("A7选型", "2027-01-04", "map.mayf3.com/qa")
        self.assertIn("human_minutes_spent", card)
        self.assertIn("independent_feedback_users", card)
        self.assertIn("real_friction_quotes", card)

        out = qfh.build_qa_draft_entries(
            ["用 Cursor 接本地模型总是超时怎么办？", "Claude 和 Gemini 写长文怎么分工？"],
            topic="A7选型",
            date_str="2026-12-22",
        )
        self.assertEqual(len(out["qa_draft_entries"]), 2)
        self.assertIn("最新版", out["comment_reply_one_liner"])


    def test_lean_module_13_auto_publish_safety_gate(self):
        from tools.governance import hr_governance_integration as hgi
        res = hgi.check_lean_proof_gate(pathlib.Path(__file__).resolve().parents[1])
        self.assertTrue(res["passed"], res)
        self.assertIn("AutoPublishSafetyAndIdempotency.lean", res["checked_files"])
        self.assertEqual(len(res["checked_files"]), 17)

if __name__ == "__main__":
    unittest.main()
