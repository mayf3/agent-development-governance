/-
Module 22: OwnerPendingToHumanDecisionCard
Formalizes the escalation bridge from `svc-workflow` `OWNER_PENDING` assistance cases
to `HUMAN_REQUIRED` (`PERSONAL_DECISION`) cards projected by `personal`
(`personal_agent/assistance_decisions.py` + `personal_agent/feishu_cards.py`,
contract `SVC_WORKFLOW_ASSISTANCE_DECISION_HANDOFF_V1` / CTR-ADH-001..007).

Design goals (0 sorry, 0 custom axioms, Lean 4.19 pure core):
  1. No Silent Starvation: if the Domain Owner cannot resolve, requires human authority,
     or exceeds the SLA (`ageMinutes >= slaMinutes`), `OWNER_PENDING` MUST escalate to
     `HUMAN_REQUIRED` (`PERSONAL_DECISION`).
  2. Zero Premature Interruption: owner-resolvable non-human-authority cases within SLA
     stay silent in `OWNER_PENDING` and never emit a human card.
  3. Exact Card Boundary: `personal` projects a decision card iff state is
     `humanRequiredCard`, `hasValidOptions = true`, `sourceRevision >= 1`, and not yet
     projected.
  4. Single-Card Idempotency: once projected for a revision, no duplicate card is emitted.
  5. Bounded Visibility Latency: unresolved `OWNER_PENDING` reaches human visibility in
     at most `slaMinutes` (and 0 minutes when human authority is required or owner cannot
     resolve).
-/

namespace OwnerPendingToHumanDecisionCard

inductive AssistanceState where
  | ownerPending
  | humanRequiredCard
  | resolvedByOwner
  | resolvedByHuman
  | cancelled
  deriving DecidableEq, Repr

structure EscalationContext where
  state : AssistanceState
  ownerCanResolve : Bool
  requiresHumanAuthority : Bool
  ageMinutes : Nat
  slaMinutes : Nat
  hasValidOptions : Bool
  sourceRevision : Nat
  cardProjected : Bool
  deriving Repr

/-- Whether an `ownerPending` case must escalate to `humanRequiredCard` (`PERSONAL_DECISION`). -/
def mustEscalateToHuman (ctx : EscalationContext) : Bool :=
  ctx.requiresHumanAuthority || (!ctx.ownerCanResolve) || decide (ctx.ageMinutes >= ctx.slaMinutes)

/-- Deterministic governance transition for an `OWNER_PENDING` assistance case. -/
def stepOwnerPending (ctx : EscalationContext) : AssistanceState :=
  match ctx.state with
  | .ownerPending =>
      if mustEscalateToHuman ctx then .humanRequiredCard else .ownerPending
  | s => s

/-- Exact projection predicate for `personal` (`WorkflowDecisionService` + Feishu JSON 2.0 card). -/
def shouldProjectCard (ctx : EscalationContext) : Bool :=
  (ctx.state == .humanRequiredCard)
    && ctx.hasValidOptions
    && decide (ctx.sourceRevision >= 1)
    && (!ctx.cardProjected)

/-- Remaining wait minutes before an unresolved `OWNER_PENDING` case becomes human-visible. -/
def remainingWaitMinutes (ctx : EscalationContext) : Nat :=
  if ctx.requiresHumanAuthority || (!ctx.ownerCanResolve) then
    0
  else
    ctx.slaMinutes - ctx.ageMinutes

/-- Theorem 1 (No Silent Starvation):
    Any `ownerPending` case that requires human authority, cannot be resolved by the owner,
    or has reached `slaMinutes` strictly transitions to `humanRequiredCard`. -/
theorem no_silent_owner_pending_starvation
    (ctx : EscalationContext)
    (hState : ctx.state = .ownerPending)
    (hTrigger : ctx.requiresHumanAuthority = true
                ∨ ctx.ownerCanResolve = false
                ∨ ctx.ageMinutes >= ctx.slaMinutes) :
    stepOwnerPending ctx = .humanRequiredCard := by
  unfold stepOwnerPending mustEscalateToHuman
  rw [hState]
  rcases hTrigger with hReq | hCant | hSla
  · simp [hReq]
  · simp [hCant]
  · simp [hSla]

/-- Theorem 2 (Zero Premature Human Interruption):
    An owner-resolvable, non-human-authority `ownerPending` case strictly within SLA
    stays in `ownerPending` and does not project a card. -/
theorem zero_premature_human_interruption
    (ctx : EscalationContext)
    (hState : ctx.state = .ownerPending)
    (hCan : ctx.ownerCanResolve = true)
    (hNoHuman : ctx.requiresHumanAuthority = false)
    (hWithinSla : ctx.ageMinutes < ctx.slaMinutes) :
    stepOwnerPending ctx = .ownerPending ∧ shouldProjectCard ctx = false := by
  constructor
  · unfold stepOwnerPending mustEscalateToHuman
    rw [hState, hCan, hNoHuman]
    have hNotGe : ¬ (ctx.ageMinutes >= ctx.slaMinutes) := by omega
    simp [hNotGe]
  · unfold shouldProjectCard
    rw [hState]
    simp

/-- Theorem 3 (Exact Card Boundary):
    `personal` projects a decision card only when the case is `humanRequiredCard`,
    carries valid options, has `sourceRevision >= 1`, and has not already been projected. -/
theorem card_projection_exact_boundary
    (ctx : EscalationContext)
    (hProj : shouldProjectCard ctx = true) :
    ctx.state = .humanRequiredCard
      ∧ ctx.hasValidOptions = true
      ∧ ctx.sourceRevision >= 1
      ∧ ctx.cardProjected = false := by
  unfold shouldProjectCard at hProj
  simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq, Bool.not_eq_true'] at hProj
  rcases hProj with ⟨⟨⟨hS, hOpt⟩, hRev⟩, hNotProj⟩
  exact ⟨hS, hOpt, hRev, hNotProj⟩

/-- Theorem 4 (Single-Card Idempotency):
    Once `cardProjected = true` for a revision, `shouldProjectCard` is strictly `false`,
    preventing duplicate workbench or Feishu pushes. -/
theorem card_idempotency_no_duplicate_push
    (ctx : EscalationContext)
    (hAlready : ctx.cardProjected = true) :
    shouldProjectCard ctx = false := by
  unfold shouldProjectCard
  simp [hAlready]

/-- Theorem 5 (Bounded Visibility Latency):
    Every unresolved `OWNER_PENDING` case has remaining wait time `<= slaMinutes`,
    and wait time is `0` immediately when human authority is required or owner cannot resolve. -/
theorem bounded_time_to_human_visibility (ctx : EscalationContext) :
    remainingWaitMinutes ctx <= ctx.slaMinutes
    ∧ ((ctx.requiresHumanAuthority = true ∨ ctx.ownerCanResolve = false) ->
        remainingWaitMinutes ctx = 0) := by
  constructor
  · unfold remainingWaitMinutes
    split
    · omega
    · omega
  · intro hImmediate
    unfold remainingWaitMinutes
    rcases hImmediate with hReq | hCant
    · simp [hReq]
    · simp [hCant]

end OwnerPendingToHumanDecisionCard
