#!/usr/bin/env python3
"""
Unit & property tests verifying Theorems 1-4 of AUTONOMOUS_GOVERNANCE_SPEC_V1.md.
"""

import os
import random
import sys
import unittest

TOOLS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools", "governance"))
sys.path.insert(0, TOOLS_DIR)

import verify_governance_patch as vgp


class TestAutonomousGovernanceTheorems(unittest.TestCase):
    # --- Theorem 1: Hard Safety Invariants ---
    def test_theorem1_rejects_unauthorized_actor(self):
        ok, errs = vgp.check_static_invariants(
            actor="agt_random",
            allowed_owners=["agt_article-publisher-agent"],
            cross_domain_transition=False,
            contract_line_counts={"AGENTS.md": 120},
            contract_texts={"AGENTS.md": "use workbench-ops on 17231 and 18770"},
            external_publish_requested=False,
            human_gate_approved=False,
            dag_nodes=["start", "review", "done"],
            dag_edges=[("start", "review"), ("review", "done")],
            has_rollback_snapshot=True,
        )
        self.assertFalse(ok)
        self.assertTrue(any("I1_OWNERSHIP" in e for e in errs))

    def test_theorem1_rejects_hygiene_overflow_and_legacy_ports(self):
        ok, errs = vgp.check_static_invariants(
            actor="agt_hr-agent",
            allowed_owners=["agt_hr-agent"],
            cross_domain_transition=False,
            contract_line_counts={"AGENTS.md": 151, "SOUL.md": 85},
            contract_texts={"AGENTS.md": "old endpoint port 3100 and 5174"},
            external_publish_requested=True,
            human_gate_approved=False,
            dag_nodes=["a", "b"],
            dag_edges=[("a", "b"), ("b", "a")],
            has_rollback_snapshot=False,
        )
        self.assertFalse(ok)
        joined = " ".join(errs)
        self.assertIn("I2_HYGIENE", joined)
        self.assertIn("I2_LEGACY_PORT", joined)
        self.assertIn("I3_HUMAN_GATE", joined)
        self.assertIn("I4_INVALID_DAG", joined)
        self.assertIn("I4_NO_SNAPSHOT", joined)

    def test_theorem1_passes_valid_candidate(self):
        ok, errs = vgp.check_static_invariants(
            actor="agt_article-publisher-agent",
            allowed_owners=["agt_article-publisher-agent"],
            cross_domain_transition=False,
            contract_line_counts={"AGENTS.md": 148, "MEMORY.md": 120, "SOUL.md": 70},
            contract_texts={"AGENTS.md": "use 17231 and 18770 via workbench-ops"},
            external_publish_requested=True,
            human_gate_approved=True,
            dag_nodes=["draft", "review", "package", "human_gate"],
            dag_edges=[("draft", "review"), ("review", "package"), ("package", "human_gate")],
            has_rollback_snapshot=True,
        )
        self.assertTrue(ok)
        self.assertEqual(errs, [])

    # --- Theorem 2: L0 Fault Isolation ---
    def test_theorem2_l0_fault_short_circuits_all_governance(self):
        snap = vgp.OperationalSnapshot(
            stalled_count=5,
            workbench_error_classes=2,
            config_drift_count=3,
            unlanded_expected_count=2,
            l0_healthy=False,
            has_runtime_bug=True,
        )
        self.assertEqual(vgp.classify_and_route(snap), "CIRCUIT_OPEN")

    def test_theorem2_routes_correctly_when_l0_healthy(self):
        self.assertEqual(
            vgp.classify_and_route(vgp.OperationalSnapshot(0, 1, 0, 0, True)),
            "GOV_TICKET",
        )
        self.assertEqual(
            vgp.classify_and_route(vgp.OperationalSnapshot(0, 0, 0, 0, True, has_runtime_bug=True)),
            "DEBUG_TICKET",
        )
        self.assertEqual(
            vgp.classify_and_route(vgp.OperationalSnapshot(0, 0, 0, 0, True, needs_value_gate=True)),
            "HUMAN_GATE",
        )
        self.assertEqual(
            vgp.classify_and_route(vgp.OperationalSnapshot(0, 0, 0, 0, True)),
            "NO_OP",
        )

    # --- Theorem 3: Finite-Time Termination & Non-Oscillation ---
    def test_theorem3_lexicographic_termination_and_exact_upper_bound(self):
        rng = random.Random(42)
        signatures = ["auth_401_18770", "stale_port_3100", "legacy_podcast_job", "stall_outline"]
        for trial in range(50):
            k_max = 2
            state = vgp.GovernanceState(k_max=k_max)
            v_cur = rng.randint(1, 15)
            v_0 = v_cur
            steps = 0
            now = 1000.0
            while v_cur > 0:
                active = [s for s in signatures if s not in state.tripped_signatures]
                if not active:
                    break
                sig = rng.choice(active)
                psi_before = (v_cur, state.remaining_budget(signatures))
                # Randomly simulate accepted commit (strictly decreasing V) or failed canary
                succeeds = rng.random() < 0.45
                v_post = max(0, v_cur - rng.randint(1, 2)) if succeeds else v_cur
                res = vgp.evaluate_gated_commit(
                    state=state,
                    signature=sig,
                    domain=f"dom_{sig}",
                    now_ts=now,
                    v_pre=v_cur,
                    v_post=v_post,
                    static_ok=succeeds,
                    canary_ok=succeeds,
                    t_window_sec=10.0,
                )
                now += 100.0
                v_cur = res["v_next"]
                psi_after = (v_cur, state.remaining_budget(signatures))
                # Lexicographic strict decrease at every single action
                self.assertLess(psi_after, psi_before)
                steps += 1
            # Exact Theorem 3 upper bound: K_total <= K_max * (V_0 + |Sigma|)
            self.assertLessEqual(steps, k_max * (v_0 + len(signatures)))

    # --- Theorem 4: Timescale Separation & Domain Mutex ---
    def test_theorem4_cooldown_and_domain_mutex(self):
        state = vgp.GovernanceState(k_max=2)
        res1 = vgp.evaluate_gated_commit(
            state=state,
            signature="auth_401_18770",
            domain="publish",
            now_ts=1000.0,
            v_pre=5,
            v_post=3,
            static_ok=True,
            canary_ok=True,
            t_window_sec=300.0,
            delta_flush_sec=60.0,
        )
        self.assertEqual(res1["decision"], "COMMIT")
        # Premature evaluation before t_cool (1000 + 360 = 1360) must be deferred
        res_early = vgp.evaluate_gated_commit(
            state=state,
            signature="auth_401_18770",
            domain="publish",
            now_ts=1200.0,
            v_pre=3,
            v_post=1,
            static_ok=True,
            canary_ok=True,
            t_window_sec=300.0,
        )
        self.assertEqual(res_early["decision"], "DEFER_COOLDOWN")

        # Domain mutex blocks concurrent write even after cooldown
        state.active_domain_locks.add("publish")
        res_locked = vgp.evaluate_gated_commit(
            state=state,
            signature="auth_401_18770",
            domain="publish",
            now_ts=1500.0,
            v_pre=3,
            v_post=1,
            static_ok=True,
            canary_ok=True,
            t_window_sec=300.0,
        )
        self.assertEqual(res_locked["decision"], "DEFER_LOCKED")

    # --- Live Read-Only SSOT Smoke Test ---
    def test_ssot_readonly_snapshot(self):
        ssot_path = os.path.join(TOOLS_DIR, "governance-ssot.json")
        snap = vgp.collect_local_readonly_snapshot(ssot_path)
        self.assertIn("lyapunov_potential_v", snap)
        self.assertGreaterEqual(snap["lyapunov_potential_v"], 0)
        self.assertIn(snap["route_decision"], {"CIRCUIT_OPEN", "GOV_TICKET", "DEBUG_TICKET", "HUMAN_GATE", "NO_OP"})


if __name__ == "__main__":
    unittest.main()
