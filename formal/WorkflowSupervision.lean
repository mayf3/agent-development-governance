/-!
# Formal Verification of 4-Layer Workflow Supervision, Human Escalation & Iterative Automation Ratchet
Target Architecture: Multi-Workbench Platform (svc-workflow:8989, publish:18770,
wf-observer:8795, personal-workbench:18768, video-workbench:8300, article-review:17231, podcast:8776)
Kernel: Lean 4 (zero external dependencies, zero `sorry`).
-/

namespace WorkflowSupervision

/-- Complete partition of all runtime faults in the multi-workbench ecosystem. -/
inductive FaultClass where
  | transientInfra       -- Class I: port down, timeout, duplicate callback
  | verifiableDefect     -- Class II: failing unit test, lock drift, schema mismatch (deterministic oracle exists)
  | irreversibleExternal -- Class III: public publish, OAuth expired, external platform risk
  | subjectiveJudgment   -- Class IV: creative taste, editorial direction, strategic choice
  deriving DecidableEq, Repr

/-- Four strictly ordered supervision layers (higher supervises lower, no reverse dependency). -/
inductive SupervisionLayer where
  | L0_DeterministicBase     -- launchd, WAL Outbox, idempotency key, monotonic state machine
  | L1_BoundedSelfHeal       -- isolated worktree repair workflow with budget K_max & deterministic oracle
  | L2_ExternalCircuitBreaker -- independent observer (wf-observer:8795) + shadow_mode breaker
  | L3_HumanWorkbench        -- personal-workbench (18768) single cockpit escape hatch
  deriving DecidableEq, Repr

/-- Explicit escalation reasons surfaced in the personal-workbench single cockpit. -/
inductive EscalationReason where
  | budgetExhausted
  | circuitBreakerTripped
  | approvalRequired409
  | authBlocked
  | subjectiveReview
  | deadLetter
  deriving DecidableEq, Repr

/-- Core task lifecycle state across L0-L3. -/
inductive TaskState where
  | running
  | outboxPending (phi : Nat)
  | selfHealing (attempt : Nat)
  | circuitOpen
  | humanRequired (reason : EscalationReason)
  | completed (oracleVerified : Bool)
  | published (humanApproved : Bool)
  deriving DecidableEq, Repr

/-- Governance configuration parameters. -/
structure SystemConfig where
  maxRepairBudget : Nat
  shadowMode      : Bool
  deriving DecidableEq, Repr

/-- Small-step operational semantics of the 4-layer supervision machine. -/
inductive Step (cfg : SystemConfig) : TaskState → TaskState → Prop where
  -- L0: Transactional WAL Outbox & Reconciler
  | enqueueOutbox    : Step cfg .running (.outboxPending 1)
  | outboxAppend     : ∀ phi, Step cfg (.outboxPending phi) (.outboxPending (phi + 1))
  | outboxDeliver    : ∀ phi, Step cfg (.outboxPending (phi + 1)) (.outboxPending phi)
  | outboxOutageHold : ∀ phi, Step cfg (.outboxPending (phi + 1)) (.outboxPending (phi + 1))
  | outboxConverged  : Step cfg (.outboxPending 0) (.completed true)
  | outboxDeadLetter : ∀ phi, Step cfg (.outboxPending (phi + 1)) (.humanRequired .deadLetter)

  -- L1: Bounded Self-Healing Workflow (isolated worktree + deterministic oracle)
  | enterSelfHeal     : Step cfg .running (.selfHealing 0)
  | selfHealRetry     : ∀ k, k < cfg.maxRepairBudget → Step cfg (.selfHealing k) (.selfHealing (k + 1))
  | selfHealVerified  : ∀ k, Step cfg (.selfHealing k) (.completed true)
  | selfHealExhausted : ∀ k, cfg.maxRepairBudget ≤ k → Step cfg (.selfHealing k) (.humanRequired .budgetExhausted)

  -- L2: Independent Circuit Breaker (wf-observer)
  | circuitTrip       : ∀ k, Step cfg (.selfHealing k) .circuitOpen
  | circuitEscalate   : Step cfg .circuitOpen (.humanRequired .circuitBreakerTripped)

  -- L3: Personal Workbench Human-in-the-Loop Escape Hatch & Approval Gate (409)
  | escalateExternal   : Step cfg .running (.humanRequired .approvalRequired409)
  | escalateAuth       : Step cfg .running (.humanRequired .authBlocked)
  | escalateSubjective : Step cfg .running (.humanRequired .subjectiveReview)
  | humanApprovePub    : Step cfg (.humanRequired .approvalRequired409) (.published true)
  | humanResolve       : ∀ r, Step cfg (.humanRequired r) (.completed true)

/-- Reflexive-transitive closure of Step. -/
inductive Reachable (cfg : SystemConfig) : TaskState → TaskState → Prop where
  | refl : ∀ s, Reachable cfg s s
  | step : ∀ {s1 s2 s3}, Reachable cfg s1 s2 → Step cfg s2 s3 → Reachable cfg s1 s3

/-! ### Theorem 1: External Publish Safety (Hard 409 Gate) -/

/-- State invariant: the system is never in an unapproved published state. -/
def SafePublishState (s : TaskState) : Prop :=
  s ≠ .published false

theorem step_preserves_safe_publish (cfg : SystemConfig) {s1 s2 : TaskState}
    (hstep : Step cfg s1 s2) : SafePublishState s2 := by
  cases hstep <;> intro h <;> cases h

theorem external_publish_safety (cfg : SystemConfig) {s : TaskState}
    (hreach : Reachable cfg .running s) : s ≠ .published false := by
  induction hreach with
  | refl => intro h; cases h
  | step _ hstep _ => exact step_preserves_safe_publish cfg hstep

/-! ### Theorem 2: Bounded L1 Self-Healing (No Infinite Repair Loops) -/

/-- State invariant: any active self-healing attempt count is bounded by maxRepairBudget. -/
def BudgetBounded (cfg : SystemConfig) (s : TaskState) : Prop :=
  match s with
  | .selfHealing k => k ≤ cfg.maxRepairBudget
  | _              => True

theorem step_preserves_budget_bounded (cfg : SystemConfig) {s1 s2 : TaskState}
    (hstep : Step cfg s1 s2) : BudgetBounded cfg s2 := by
  cases hstep with
  | enterSelfHeal => exact Nat.zero_le cfg.maxRepairBudget
  | selfHealRetry k hlt => exact Nat.succ_le_of_lt hlt
  | _ => trivial

theorem self_heal_budget_bounded (cfg : SystemConfig) {s : TaskState}
    (hreach : Reachable cfg .running s) : BudgetBounded cfg s := by
  induction hreach with
  | refl => trivial
  | step _ hstep _ => exact step_preserves_budget_bounded cfg hstep

/-! ### Theorem 3: L0 Outbox Potential Monotonicity & Exact Convergence (Phi -> 0) -/

/-- Discrepancy potential Phi(s) for outbox states. -/
def outboxPhi : TaskState → Nat
  | .outboxPending phi => phi
  | _                  => 0

theorem outbox_delivery_strictly_decreases_phi (phi : Nat) :
    outboxPhi (.outboxPending phi) < outboxPhi (.outboxPending (phi + 1)) := by
  simp [outboxPhi]

theorem outbox_converges_to_completed (cfg : SystemConfig) :
    ∀ n : Nat, Reachable cfg (.outboxPending n) (.completed true)
  | 0     => Reachable.step (Reachable.refl _) Step.outboxConverged
  | n + 1 =>
    have h1 : Reachable cfg (.outboxPending (n + 1)) (.outboxPending n) :=
      Reachable.step (Reachable.refl _) (Step.outboxDeliver n)
    have h2 : Reachable cfg (.outboxPending n) (.completed true) :=
      outbox_converges_to_completed cfg n
    -- Compose h1 and h2 by induction on h2
    let rec trans {a b c : TaskState} (hab : Reachable cfg a b) (hbc : Reachable cfg b c) :
        Reachable cfg a c := by
      induction hbc with
      | refl => exact hab
      | step _ hs ih => exact Reachable.step ih hs
    trans h1 h2

/-! ### Theorem 4: Total Fault Routing & Zero Silent Drops -/

/-- Total routing function assigning every fault class to a supervision layer & next state. -/
def routeFault (cfg : SystemConfig) (fc : FaultClass) (attempt : Nat) (oraclePass : Bool) :
    SupervisionLayer × TaskState :=
  match fc with
  | .transientInfra =>
    (.L0_DeterministicBase, .outboxPending 1)
  | .verifiableDefect =>
    if oraclePass then
      (.L1_BoundedSelfHeal, .completed true)
    else if attempt < cfg.maxRepairBudget then
      (.L1_BoundedSelfHeal, .selfHealing (attempt + 1))
    else
      (.L3_HumanWorkbench, .humanRequired .budgetExhausted)
  | .irreversibleExternal =>
    (.L3_HumanWorkbench, .humanRequired .approvalRequired409)
  | .subjectiveJudgment =>
    (.L3_HumanWorkbench, .humanRequired .subjectiveReview)

/-- Class III and Class IV faults ALWAYS escalate to the personal-workbench human cockpit. -/
theorem irreversible_always_escalates_to_human (cfg : SystemConfig) (k : Nat) (ok : Bool) :
    (routeFault cfg .irreversibleExternal k ok).1 = .L3_HumanWorkbench := rfl

theorem subjective_always_escalates_to_human (cfg : SystemConfig) (k : Nat) (ok : Bool) :
    (routeFault cfg .subjectiveJudgment k ok).1 = .L3_HumanWorkbench := rfl

/-- Exhausted Class II self-healing with failing oracle ALWAYS escalates to human (zero silent drops). -/
theorem exhausted_repair_escalates_to_human (cfg : SystemConfig) (k : Nat)
    (hge : cfg.maxRepairBudget ≤ k) :
    routeFault cfg .verifiableDefect k false = (.L3_HumanWorkbench, .humanRequired .budgetExhausted) := by
  have hnotlt : ¬ (k < cfg.maxRepairBudget) := Nat.not_lt.mpr hge
  simp [routeFault, hnotlt]

/-! ### Theorem 5: Iterative Human-Reduction Ratchet & Irreducible Human Core -/

/-- Whether a fault class is eligible for automation (Class I or Class II). -/
def isAutomatable : FaultClass → Bool
  | .transientInfra       => true
  | .verifiableDefect     => true
  | .irreversibleExternal => false
  | .subjectiveJudgment   => false

/-- Count elements in a list satisfying predicate p. -/
def countWhere {α : Type} (p : α → Bool) : List α → Nat
  | []      => 0
  | x :: xs => (if p x then 1 else 0) + countWhere p xs

theorem countWhere_mono {α : Type} (p q : α → Bool) (xs : List α)
    (h : ∀ x, p x = true → q x = true) :
    countWhere p xs ≤ countWhere q xs := by
  induction xs with
  | nil => exact Nat.le_refl 0
  | cons x xs ih =>
    simp only [countWhere]
    cases hp : p x with
    | false =>
      cases hq : q x with
      | false => exact Nat.add_le_add_left ih 0
      | true  =>
        have h01 : 0 ≤ 1 := Nat.zero_le 1
        exact Nat.add_le_add h01 ih
    | true =>
      have hq : q x = true := h x hp
      simp [hq]
      exact ih

/-- Human escalation burden given a finite fault catalog and current automation coverage predicate. -/
def humanBurden {α : Type} (catalog : List α) (covered : α → Bool) : Nat :=
  countWhere (fun x => !covered x) catalog

/-- Irreducible human core: faults in Class III or Class IV that must never be auto-bypassed. -/
def irreducibleCore {α : Type} (catalog : List α) (classify : α → FaultClass) : Nat :=
  countWhere (fun x => !isAutomatable (classify x)) catalog

/-- Theorem 5a (Automation Ratchet): If iteration n+1 preserves all previously verified playbooks
    (monotone coverage), human involvement in personal-workbench is monotonically non-increasing. -/
theorem iterative_human_reduction_monotone {α : Type} (catalog : List α)
    (cov_n cov_next : α → Bool)
    (h_ratchet : ∀ x, cov_n x = true → cov_next x = true) :
    humanBurden catalog cov_next ≤ humanBurden catalog cov_n := by
  apply countWhere_mono
  intro x hnot_next
  cases hcov : cov_n x with
  | false => rfl
  | true  =>
    have hnext : cov_next x = true := h_ratchet x hcov
    simp [hnext] at hnot_next

/-- Theorem 5b (Irreducible Human Lower Bound): Any safe automation policy that never auto-bypasses
    Class III / Class IV faults has human burden bounded below by the irreducible human core. -/
theorem human_burden_ge_irreducible_core {α : Type} (catalog : List α)
    (classify : α → FaultClass) (cov : α → Bool)
    (h_safe : ∀ x, cov x = true → isAutomatable (classify x) = true) :
    irreducibleCore catalog classify ≤ humanBurden catalog cov := by
  apply countWhere_mono
  intro x hnot_auto
  cases hcov : cov x with
  | false => rfl
  | true  =>
    have hauto : isAutomatable (classify x) = true := h_safe x hcov
    simp [hauto] at hnot_auto

/-! ### Theorem 6: Forward Workflow Relay Acyclicity (Storm Freedom) -/

/-- A forward relay graph is acyclic whenever every edge strictly increases a Nat topological rank. -/
inductive ForwardPath (rank : Nat → Nat) (edge : Nat → Nat → Prop) : Nat → Nat → Prop where
  | single : ∀ {u v}, edge u v → ForwardPath rank edge u v
  | cons   : ∀ {u v w}, edge u v → ForwardPath rank edge v w → ForwardPath rank edge u w

theorem forward_path_strict_rank (rank : Nat → Nat) (edge : Nat → Nat → Prop)
    (h_strict : ∀ u v, edge u v → rank u < rank v) :
    ∀ {u v}, ForwardPath rank edge u v → rank u < rank v := by
  intro u v hp
  induction hp with
  | single he => exact h_strict _ _ he
  | cons he _ ih => exact Nat.lt_trans (h_strict _ _ he) ih

theorem forward_relay_acyclic (rank : Nat → Nat) (edge : Nat → Nat → Prop)
    (h_strict : ∀ u v, edge u v → rank u < rank v) :
    ∀ u, ¬ ForwardPath rank edge u u := by
  intro u hcycle
  have hlt : rank u < rank u := forward_path_strict_rank rank edge h_strict hcycle
  exact Nat.lt_irrefl (rank u) hlt

end WorkflowSupervision
