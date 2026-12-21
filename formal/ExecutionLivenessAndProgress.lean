/-
  ExecutionLivenessAndProgress.lean
  Formal diagnosis (counterexamples) and constructive repair (sufficiency proofs)
  for why multi-agent build workflows can livelock, stub-deliver, or silently starve,
  and the exact minimal invariants that guarantee real deliverable production.

  Machine-checked in Lean 4.37.1 with 0 sorry and 0 custom axioms.
-/

namespace ExecutionLivenessAndProgress

/-! ## Part 1: Root Cause #1 — Zero-Delta `build ↔ verify` Livelock (game-workbench) -/

/-- Minimal state of a build-verify loop without a progress/return budget. -/
structure UnboundedBuildState where
  inVerify : Bool
  artifactVersion : Nat
  deriving DecidableEq, Repr

/-- Unbounded step: CTO may resubmit the exact same artifactVersion (zero delta),
    and HR returns it to build because verification fails. -/
def zeroDeltaStep (s : UnboundedBuildState) : UnboundedBuildState :=
  { inVerify := !s.inVerify, artifactVersion := s.artifactVersion }

/-- Iterate a step function `n` times. -/
def iterStep {α : Type} (f : α → α) : Nat → α → α
  | 0, s => s
  | n + 1, s => iterStep f n (f s)

/-- Counterexample Theorem 1:
    Without a strict progress gate or finite zero-progress budget, `build ↔ verify`
    admits an infinite livelock where `artifactVersion` never increases for any `n`. -/
theorem zero_delta_return_admits_livelock (s0 : UnboundedBuildState) (n : Nat) :
    (iterStep zeroDeltaStep n s0).artifactVersion = s0.artifactVersion := by
  induction n generalizing s0 with
  | zero => rfl
  | succ k ih =>
    simp [iterStep, zeroDeltaStep, ih]


/-! ## Part 2: Constructive Fix #1 & #2 — Strict Progress Potential & Universal Obligation Gate -/

inductive BuildPhase where
  | intake
  | build
  | verify
  | completed
  | escalated
  deriving DecidableEq, Repr

/-- Governed build-order state with explicit obligation coverage and bounded retries. -/
structure GovernedBuildState where
  phase : BuildPhase
  totalObligations : Nat          -- e.g., 4 subtasks + 7 gates
  verifiedObligations : Nat       -- obligations backed by verified evidence
  newCommitCount : Nat            -- commits strictly beyond baseline SHA
  testsPassed : Bool              -- real automated test execution passed
  intakeBudget : Nat              -- bounded wait in intake before escalation
  returnBudget : Nat              -- bounded RETURN cycles before circuit-breaker
  hObl : verifiedObligations ≤ totalObligations

/-- Well-founded progress potential Φ : GovernedBuildState → ℕ.
    Strictly decreases on EVERY non-terminal transition. -/
def potential (s : GovernedBuildState) : Nat :=
  match s.phase with
  | .completed => 0
  | .escalated => 0
  | .intake =>
      1 + s.intakeBudget + 2 * (s.totalObligations - s.verifiedObligations + 1) + 2 * s.returnBudget + 2
  | .build =>
      1 + 2 * (s.totalObligations - s.verifiedObligations) + 2 * s.returnBudget + 1
  | .verify =>
      1 + 2 * (s.totalObligations - s.verifiedObligations) + 2 * s.returnBudget

/-- Exact transition relation enforcing:
    1. Bounded intake dispatch (no infinite intake starvation)
    2. Build submission requires either a NEW commit or consumes return budget on bounce
    3. Universal obligation gate: `completed` is reachable ONLY when ALL obligations are
       verified, at least one new commit exists, and automated tests pass. -/
inductive GovernedStep : GovernedBuildState → GovernedBuildState → Prop where
  | intakeWait (s : GovernedBuildState) (k : Nat)
      (hP : s.phase = .intake) (hB : s.intakeBudget = k + 1) :
      GovernedStep s { s with intakeBudget := k }
  | intakeEscalate (s : GovernedBuildState)
      (hP : s.phase = .intake) (hB : s.intakeBudget = 0) :
      GovernedStep s { s with phase := .escalated }
  | intakeDispatch (s : GovernedBuildState)
      (hP : s.phase = .intake) :
      GovernedStep s { s with phase := .build }
  | buildSubmit (s : GovernedBuildState) (addedCommits : Nat) (passed : Bool)
      (hP : s.phase = .build) :
      GovernedStep s { s with
        phase := .verify,
        newCommitCount := s.newCommitCount + addedCommits,
        testsPassed := passed
      }
  | verifyApproveAll (s : GovernedBuildState)
      (hP : s.phase = .verify)
      (hAll : s.verifiedObligations = s.totalObligations)
      (hCommit : s.newCommitCount > 0)
      (hTests : s.testsPassed = true) :
      GovernedStep s { s with phase := .completed }
  | verifyReturnWithProgress (s : GovernedBuildState) (newVerified : Nat)
      (hP : s.phase = .verify)
      (hStrict : s.verifiedObligations < newVerified)
      (hLe : newVerified ≤ s.totalObligations) :
      GovernedStep s { s with
        phase := .build,
        verifiedObligations := newVerified,
        hObl := hLe
      }
  | verifyReturnNoProgress (s : GovernedBuildState) (k : Nat)
      (hP : s.phase = .verify)
      (hBud : s.returnBudget = k + 1) :
      GovernedStep s { s with
        phase := .build,
        returnBudget := k
      }
  | verifyCircuitBreak (s : GovernedBuildState)
      (hP : s.phase = .verify)
      (hBud : s.returnBudget = 0) :
      GovernedStep s { s with phase := .escalated }

/-- Theorem 2 (Strict Potential Decrease / Anti-Livelock):
    Every legal transition in the governed build workflow strictly decreases `potential`.
    Since ℕ is well-founded, infinite `build ↔ verify` spinning is mathematically IMPOSSIBLE. -/
theorem governed_step_strictly_decreases_potential
    {s s' : GovernedBuildState} (h : GovernedStep s s') :
    potential s' < potential s := by
  cases h with
  | intakeWait k hP hB =>
    simp [potential, hP, hB]
  | intakeEscalate hP hB =>
    simp [potential, hP]
  | intakeDispatch hP =>
    simp [potential, hP]
    omega
  | buildSubmit addedCommits passed hP =>
    simp [potential, hP]
  | verifyApproveAll hP hAll hCommit hTests =>
    simp [potential, hP]; omega
  | verifyReturnWithProgress newVerified hP hStrict hLe =>
    have hObl := s.hObl
    simp [potential, hP]
    omega
  | verifyReturnNoProgress k hP hBud =>
    simp [potential, hP, hBud]
    omega
  | verifyCircuitBreak hP hBud =>
    simp [potential, hP]; omega

/-- Theorem 3 (Universal Obligation Gate — Anti-Stub & Anti-Baseline-Reuse):
    No transition can move a build order into `completed` unless ALL obligations are
    verified, at least one genuinely new commit exists beyond baseline, and tests pass. -/
theorem universal_obligation_gate_prevents_stub
    {s s' : GovernedBuildState}
    (h : GovernedStep s s')
    (hDone : s'.phase = .completed) :
    s'.verifiedObligations = s'.totalObligations ∧
    s'.newCommitCount > 0 ∧
    s'.testsPassed = true := by
  cases h with
  | verifyApproveAll hP hAll hCommit hTests =>
    exact ⟨hAll, hCommit, hTests⟩
  | intakeWait _ hP _ => simp [hP] at hDone
  | intakeEscalate _ _ => simp at hDone
  | intakeDispatch _ => simp at hDone
  | buildSubmit _ _ _ => simp at hDone
  | verifyReturnWithProgress _ _ _ _ => simp at hDone
  | verifyReturnNoProgress _ _ _ => simp at hDone
  | verifyCircuitBreak _ _ => simp at hDone


/-! ## Part 3: Root Cause #3 — Watchdog Coverage & Sink Auth Precondition (09:30 Catch) -/

inductive CaseStatus where
  | openCase
  | ownerPending
  | resolved
  | escalated
  deriving DecidableEq, Repr

/-- States that represent an unresolved, waiting case needing SLA supervision. -/
def isWaiting : CaseStatus → Bool
  | .openCase => true
  | .ownerPending => true
  | .resolved => false
  | .escalated => false

/-- Buggy 09:30 watchdog filter: only watches `openCase`, ignoring `ownerPending`. -/
def partialWatchFilter : CaseStatus → Bool
  | .openCase => true
  | _ => false

/-- Complete watchdog filter: covers ALL waiting states (`openCase` and `ownerPending`). -/
def completeWatchFilter : CaseStatus → Bool
  | .openCase => true
  | .ownerPending => true
  | _ => false

/-- Counterexample Theorem 4:
    The partial filter misses `ownerPending`, leaving a waiting case completely unseen. -/
theorem partial_watch_misses_owner_pending :
    isWaiting .ownerPending = true ∧ partialWatchFilter .ownerPending = false := by
  decide

/-- Theorem 5 (Total Stall Coverage):
    The complete filter watches every waiting status without blind spots. -/
theorem complete_watch_covers_all_waiting (st : CaseStatus) :
    isWaiting st = true → completeWatchFilter st = true := by
  cases st <;> simp [isWaiting, completeWatchFilter]

/-- Escalation delivery model: requires BOTH filter match AND valid sink auth (`≠ 401`). -/
def deliverEscalation (watched : Bool) (sinkAuthValid : Bool) (overdue : Bool) : Bool :=
  watched && sinkAuthValid && overdue

/-- Counterexample Theorem 6:
    When sink authentication fails (e.g., 401 LOGIN_REQUIRED on 18768),
    no overdue case can ever be delivered to the human cockpit. -/
theorem unauthorized_sink_blocks_all_escalations (watched overdue : Bool) :
    deliverEscalation watched false overdue = false := by
  simp [deliverEscalation]

/-- Theorem 7 (End-to-End Watchdog Delivery Guarantee):
    If a case is waiting, overdue, watched by the complete filter, and the sink's
    preflight auth is valid, escalation delivery is guaranteed to succeed. -/
theorem complete_watch_and_valid_auth_guarantees_delivery
    (st : CaseStatus) (hWait : isWaiting st = true) :
    deliverEscalation (completeWatchFilter st) true true = true := by
  have hCov := complete_watch_covers_all_waiting st hWait
  simp [deliverEscalation, hCov]

end ExecutionLivenessAndProgress

#print axioms ExecutionLivenessAndProgress.zero_delta_return_admits_livelock
#print axioms ExecutionLivenessAndProgress.governed_step_strictly_decreases_potential
#print axioms ExecutionLivenessAndProgress.universal_obligation_gate_prevents_stub
#print axioms ExecutionLivenessAndProgress.partial_watch_misses_owner_pending
#print axioms ExecutionLivenessAndProgress.complete_watch_covers_all_waiting
#print axioms ExecutionLivenessAndProgress.unauthorized_sink_blocks_all_escalations
#print axioms ExecutionLivenessAndProgress.complete_watch_and_valid_auth_guarantees_delivery
