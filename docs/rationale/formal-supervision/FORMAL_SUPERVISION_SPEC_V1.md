# Formal Supervision & Living Spec V1

> **Status**: Living Specification (Machine-Checked in Lean 4.37.1, 0 `sorry`, 0 custom axioms)
> **Lean 4 Proof Artifact**: `formal/WorkflowSupervision.lean`
> **Machine-Readable Gap Ledger**: `formal/SPEC_GAP_LEDGER.json`
> **Shared Base SDK**: `packages/workbench-bridge/` (`uae.v1`, `SqliteOutbox`, `OutboxReconciler`, `WorkflowRelay`)

## 1. Requirements (What Must Always Hold)

1. **Zero Unapproved External Publishing**: No automated workflow, retry loop, or relay cascade may publish externally without an explicit human approval artifact bound to immutable content hashes (`HTTP 409 APPROVAL_REQUIRED`).
2. **Bounded Self-Healing (No Repair Storms)**: Governance/Debug/Repair workflows ($L_1$) must operate in isolated git worktrees with a hard retry budget $K_{\max}$ and a deterministic verification oracle (unit/contract tests). Exhausted repairs escalate to `personal-workbench` ($L_3$).
3. **Zero Silent Drops**: Every runtime fault across Classes I–IV either converges deterministically ($L_0$/$L_1$) or lands in the unified human escape-hatch inbox ($L_3$) with a direct local backlink.
4. **Independent Circuit Breaking ($L_2$)**: Supervision cannot depend on the supervised orchestrator (`svc-workflow:8989`). An independent observer (`wf-observer:8795` + deterministic breaker) must force `shadow_mode=true` when dead-letters or consecutive failures breach thresholds.
5. **Iterative Human-Reduction Ratchet**: Each governance iteration that turns a resolved human escalation into a verified $L_1$ playbook + regression test must preserve prior verified playbooks (`h_ratchet`), ensuring human burden $H(n)$ is monotonically non-increasing down to the irreducible human core $H_{\min} = |\mathcal{F}_{\text{III}} \cup \mathcal{F}_{\text{IV}}|$.

## 2. Lean 4 Formal Theorem Map (`formal/WorkflowSupervision.lean`)

| Theorem | Formal Property | Runtime Precondition (Hypothesis) |
| :--- | :--- | :--- |
| `external_publish_safety` | `Reachable cfg .running s -> s != .published false` | `publish` enforces `409 APPROVAL_REQUIRED` on all schedule/dispatch paths |
| `self_heal_budget_bounded` | `Reachable cfg .running (.selfHealing k) -> k <= cfg.maxRepairBudget` | $L_1$ repair workflows enforce `attempt < K_max` and isolated worktrees |
| `outbox_converges_to_completed` | `Reachable cfg (.outboxPending n) (.completed true)` | `workbench-bridge` `SqliteOutbox` + `OutboxReconciler` enabled per workbench |
| `exhausted_repair_escalates_to_human` | `K_max <= k -> routeFault .verifiableDefect k false = (L3, humanRequired .budgetExhausted)` | `DEAD_LETTER` & exhausted repairs surface in `personal-workbench` (`18768`) |
| `iterative_human_reduction_monotone` | `h_ratchet -> humanBurden cov_next <= humanBurden cov_n` | Regression suite locks previously automated playbooks before merging new rules |
| `human_burden_ge_irreducible_core` | `h_safe -> irreducibleCore <= humanBurden cov` | Class III/IV faults are never auto-bypassed |
| `forward_relay_acyclic` | `h_strict -> ¬ ForwardPath rank edge u u` | `tools/governance/relay-rules.json` forward edges strictly increase rank |

## 3. Living Spec Iteration Protocol (Ratchet Workflow)

1. **Incident Escalates to $L_3$**: An unhandled fault lands in `personal-workbench` (`18768`) unified inbox (`GET /api/human-cockpit/inbox`).
2. **Human Resolves Once**: User resolves the blocker in the linked workbench.
3. **Classify & Spec Update**:
   - If Class III/IV (irreversible external action or subjective taste): stays in irreducible human core $H_{\min}$.
   - If Class I/II (transient infra or verifiable defect): add a deterministic test (Oracle) + $L_1$ playbook, update `formal/SPEC_GAP_LEDGER.json`, and run full regression + `lean formal/WorkflowSupervision.lean` before merging to `main`.
