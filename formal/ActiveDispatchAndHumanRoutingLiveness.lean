/-
  Module 14: ActiveDispatchAndHumanRoutingLiveness.lean
  Resolves the architectural flaw exposed on 2026-12-22:
    - Why did `delivery_failed (trusted_not_executed_terminal)` stall waiting on a
      30-minute patrol instead of actively triggering inside the workflow engine?
    - Why must human-required work immediately emit a Human Request instead of
      hiding in `OWNER_PENDING` or an orphan list?

  Formal Guarantees (Lean 4.37.1, 0 sorry, 0 custom axioms):
    1. Zero patrol dependency on the critical path (`no_branch_waits_for_patrol`).
    2. Immediate Human Request routing for human-required events (`human_action_immediately_routes_to_human_request`).
    3. Safe active re-dispatch for `confirmed_not_executed` failures within retry budget
       (`confirmed_not_executed_actively_redispatches_without_patrol`).
    4. Lean N1 safety preserved for ambiguous side-effect failures: never blind-redispatch,
       but actively trigger read-only readback verification (`ambiguous_side_effect_never_blind_redispatches`).
    5. Bounded termination of internal retries (`internal_retry_strictly_bounded`).
    6. Zero human spam from pure internal delivery faults (`internal_fault_never_spams_human_request`).
-/

namespace ActiveDispatchAndHumanRoutingLiveness

/-- Classification of a single workflow dispatch attempt outcome. -/
inductive DeliveryOutcome where
  | executedOk
  | failedConfirmedNotExecuted   -- e.g. trusted_not_executed_terminal (zero new prompt)
  | failedAmbiguousSideEffect    -- execution uncertain; external side effect may have occurred
  | needsHumanAction             -- auth expired, 409 content dispute, owner decision
  deriving Repr, DecidableEq

/-- Result of an active read-only readback probe after an ambiguous failure. -/
inductive ReadbackResult where
  | confirmedDone
  | confirmedNotDone
  | stillUnknownExternalRisk
  deriving Repr, DecidableEq

/-- Workflow dispatch state machine. -/
inductive DispatchState where
  | active (retriesUsed : Nat)
  | verifyingReadback (retriesUsed : Nat)
  | reassignedArbiter
  | humanRequestSent
  | completed
  | boundedAbort
  deriving Repr, DecidableEq

/-- Observable side-effect and routing flags emitted by a single workflow transition. -/
structure StepResult where
  nextState         : DispatchState
  emitsActiveKick   : Bool
  emitsReadback     : Bool
  emitsHumanRequest : Bool
  blindRedispatch   : Bool
  waitsForPatrol    : Bool
  deriving Repr, DecidableEq

/-- Event-driven transition inside `svc-workflow` (zero patrol polling dependency). -/
def workflowStep (maxRetries : Nat) (st : DispatchState) (out : DeliveryOutcome) : StepResult :=
  match st with
  | .completed =>
    { nextState := .completed, emitsActiveKick := false, emitsReadback := false,
      emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
  | .boundedAbort =>
    { nextState := .boundedAbort, emitsActiveKick := false, emitsReadback := false,
      emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
  | .humanRequestSent =>
    { nextState := .humanRequestSent, emitsActiveKick := false, emitsReadback := false,
      emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
  | .reassignedArbiter =>
    match out with
    | .executedOk =>
      { nextState := .completed, emitsActiveKick := false, emitsReadback := false,
        emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
    | .needsHumanAction =>
      { nextState := .humanRequestSent, emitsActiveKick := false, emitsReadback := false,
        emitsHumanRequest := true, blindRedispatch := false, waitsForPatrol := false }
    | .failedAmbiguousSideEffect =>
      { nextState := .verifyingReadback maxRetries, emitsActiveKick := false, emitsReadback := true,
        emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
    | .failedConfirmedNotExecuted =>
      { nextState := .boundedAbort, emitsActiveKick := false, emitsReadback := false,
        emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
  | .verifyingReadback r =>
    match out with
    | .needsHumanAction =>
      { nextState := .humanRequestSent, emitsActiveKick := false, emitsReadback := false,
        emitsHumanRequest := true, blindRedispatch := false, waitsForPatrol := false }
    | _ =>
      { nextState := .verifyingReadback r, emitsActiveKick := false, emitsReadback := true,
        emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
  | .active r =>
    match out with
    | .executedOk =>
      { nextState := .completed, emitsActiveKick := false, emitsReadback := false,
        emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
    | .needsHumanAction =>
      { nextState := .humanRequestSent, emitsActiveKick := false, emitsReadback := false,
        emitsHumanRequest := true, blindRedispatch := false, waitsForPatrol := false }
    | .failedAmbiguousSideEffect =>
      { nextState := .verifyingReadback r, emitsActiveKick := false, emitsReadback := true,
        emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
    | .failedConfirmedNotExecuted =>
      if r < maxRetries then
        { nextState := .active (r + 1), emitsActiveKick := true, emitsReadback := false,
          emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
      else
        { nextState := .reassignedArbiter, emitsActiveKick := true, emitsReadback := false,
          emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }

/-- Event-driven resolution once the read-only readback probe returns. -/
def resolveReadback (maxRetries : Nat) (retriesUsed : Nat) (res : ReadbackResult) : StepResult :=
  match res with
  | .confirmedDone =>
    { nextState := .completed, emitsActiveKick := false, emitsReadback := false,
      emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
  | .confirmedNotDone =>
    if retriesUsed < maxRetries then
      { nextState := .active (retriesUsed + 1), emitsActiveKick := true, emitsReadback := false,
        emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
    else
      { nextState := .reassignedArbiter, emitsActiveKick := true, emitsReadback := false,
        emitsHumanRequest := false, blindRedispatch := false, waitsForPatrol := false }
  | .stillUnknownExternalRisk =>
    { nextState := .humanRequestSent, emitsActiveKick := false, emitsReadback := false,
      emitsHumanRequest := true, blindRedispatch := false, waitsForPatrol := false }

/-! ## Theorem 1: Zero Patrol Dependency on the Critical Path -/

theorem no_branch_waits_for_patrol (maxRetries : Nat) (st : DispatchState) (out : DeliveryOutcome) :
    (workflowStep maxRetries st out).waitsForPatrol = false := by
  cases st <;> cases out <;> simp [workflowStep]
  split <;> rfl

theorem readback_never_waits_for_patrol (maxRetries r : Nat) (res : ReadbackResult) :
    (resolveReadback maxRetries r res).waitsForPatrol = false := by
  cases res <;> simp [resolveReadback]
  split <;> rfl

/-! ## Theorem 2: Human-Required Work Immediately Emits Human Request -/

theorem human_action_immediately_routes_to_human_request (maxRetries r : Nat) :
    let res := workflowStep maxRetries (.active r) .needsHumanAction
    res.nextState = .humanRequestSent ∧
    res.emitsHumanRequest = true ∧
    res.waitsForPatrol = false := by
  simp [workflowStep]

theorem unresolved_external_risk_routes_to_human_request (maxRetries r : Nat) :
    let res := resolveReadback maxRetries r .stillUnknownExternalRisk
    res.nextState = .humanRequestSent ∧
    res.emitsHumanRequest = true := by
  simp [resolveReadback]

/-! ## Theorem 3: Confirmed-Not-Executed Actively Re-dispatches Without Patrol -/

theorem confirmed_not_executed_actively_redispatches_without_patrol
    (maxRetries r : Nat) (hUnder : r < maxRetries) :
    let res := workflowStep maxRetries (.active r) .failedConfirmedNotExecuted
    res.nextState = .active (r + 1) ∧
    res.emitsActiveKick = true ∧
    res.waitsForPatrol = false := by
  simp [workflowStep, hUnder]

/-! ## Theorem 4: Lean N1 Safety Preserved for Ambiguous Side Effects -/

theorem ambiguous_side_effect_never_blind_redispatches
    (maxRetries : Nat) (st : DispatchState) :
    (workflowStep maxRetries st .failedAmbiguousSideEffect).blindRedispatch = false := by
  cases st <;> simp [workflowStep]

theorem ambiguous_side_effect_triggers_active_readback (maxRetries r : Nat) :
    let res := workflowStep maxRetries (.active r) .failedAmbiguousSideEffect
    res.nextState = .verifyingReadback r ∧
    res.emitsReadback = true ∧
    res.blindRedispatch = false ∧
    res.waitsForPatrol = false := by
  simp [workflowStep]

/-! ## Theorem 5: Bounded Termination of Active Internal Retries -/

def repeatConfirmedNotExecuted (maxRetries : Nat) : Nat → DispatchState → DispatchState
  | 0, st => st
  | n + 1, st =>
    repeatConfirmedNotExecuted maxRetries n
      (workflowStep maxRetries st .failedConfirmedNotExecuted).nextState

theorem repeat_from_active_reaches_budget (maxRetries k r : Nat) (hLe : r + k ≤ maxRetries) :
    repeatConfirmedNotExecuted maxRetries k (.active r) = .active (r + k) := by
  induction k generalizing r with
  | zero => simp [repeatConfirmedNotExecuted]
  | succ k ih =>
    have hLt : r < maxRetries := by omega
    have hNext : (r + 1) + k ≤ maxRetries := by omega
    simp only [repeatConfirmedNotExecuted, workflowStep, hLt, ite_true]
    rw [ih (r + 1) hNext]
    congr 1
    omega

theorem internal_retry_strictly_bounded (maxRetries : Nat) :
    repeatConfirmedNotExecuted maxRetries (maxRetries + 1) (.active 0) = .reassignedArbiter := by
  have hReach : repeatConfirmedNotExecuted maxRetries maxRetries (.active 0) = .active maxRetries := by
    simpa using repeat_from_active_reaches_budget maxRetries maxRetries 0 (by omega)
  have hStep : ∀ n st,
      repeatConfirmedNotExecuted maxRetries (n + 1) st =
      (workflowStep maxRetries (repeatConfirmedNotExecuted maxRetries n st) .failedConfirmedNotExecuted).nextState := by
    intro n
    induction n with
    | zero => intro st; rfl
    | succ n ih =>
      intro st
      simp only [repeatConfirmedNotExecuted]
      exact ih _
  rw [hStep maxRetries (.active 0), hReach]
  simp [workflowStep]

/-! ## Theorem 6: Pure Internal Delivery Faults Never Spam Human Request -/

theorem internal_fault_never_spams_human_request (maxRetries : Nat) (st : DispatchState) :
    (workflowStep maxRetries st .failedConfirmedNotExecuted).emitsHumanRequest = false := by
  cases st <;> simp [workflowStep]
  split <;> rfl

#print axioms no_branch_waits_for_patrol
#print axioms human_action_immediately_routes_to_human_request
#print axioms confirmed_not_executed_actively_redispatches_without_patrol
#print axioms ambiguous_side_effect_never_blind_redispatches
#print axioms internal_retry_strictly_bounded
#print axioms internal_fault_never_spams_human_request

end ActiveDispatchAndHumanRoutingLiveness
