/-
Module 22: OwnerPendingToHumanDecisionCard (v2 — Agent-First Conscious Escalation + Timeout Backstop)
Formalizes the dual-path escalation bridge from `svc-workflow` `OWNER_PENDING` assistance cases
to `HUMAN_REQUIRED` (`PERSONAL_DECISION`) cards projected by `personal`
(`personal_agent/assistance_decisions.py` + `personal_agent/feishu_cards.py`,
contract `SVC_WORKFLOW_ASSISTANCE_DECISION_HANDOFF_V1` / CTR-ADH-001..007).

Core design principle:
  Escalation to the human is NOT blind auto-escalation.
  1. Primary Path (Owner Agent Conscious Escalation):
     The assigned Domain Owner Agent triages `OWNER_PENDING`. If it can resolve, it calls
     `resolveCase`. If it realizes it cannot resolve, it explicitly calls `escalateToHuman`
     with structured options -> `(.humanRequiredCard, .ownerAgentExplicit)`.
  2. Fallback Safety-Net (SLA Timeout Backstop):
     Only when the Owner Agent takes `noActionYet` AND `ageMinutes >= slaMinutes` does the
     system fall back to `(.humanRequiredCard, .slaTimeoutBackstop)` so no case starves silently.

Zero `sorry`, zero custom axioms, Lean 4.19 pure core.
-/

namespace OwnerPendingToHumanDecisionCard

inductive AssistanceState where
  | ownerPending
  | humanRequiredCard
  | resolvedByOwner
  | resolvedByHuman
  | cancelled
  deriving DecidableEq, Repr

inductive OwnerAction where
  | noActionYet
  | resolveCase
  | escalateToHuman
  deriving DecidableEq, Repr

inductive EscalationOrigin where
  | none
  | ownerAgentExplicit
  | slaTimeoutBackstop
  deriving DecidableEq, Repr

structure EscalationContext where
  state : AssistanceState
  ownerAction : OwnerAction
  ageMinutes : Nat
  slaMinutes : Nat
  hasValidOptions : Bool
  sourceRevision : Nat
  cardProjected : Bool
  deriving Repr

/-- Deterministic dual-path transition for an `OWNER_PENDING` assistance case. -/
def stepOwnerPending (ctx : EscalationContext) : AssistanceState × EscalationOrigin :=
  match ctx.state with
  | .ownerPending =>
      match ctx.ownerAction with
      | .resolveCase => (.resolvedByOwner, .none)
      | .escalateToHuman => (.humanRequiredCard, .ownerAgentExplicit)
      | .noActionYet =>
          if ctx.ageMinutes >= ctx.slaMinutes then
            (.humanRequiredCard, .slaTimeoutBackstop)
          else
            (.ownerPending, .none)
  | s => (s, .none)

/-- Exact projection predicate for `personal` (`WorkflowDecisionService` + Feishu JSON 2.0 card). -/
def shouldProjectCard (ctx : EscalationContext) : Bool :=
  (ctx.state == .humanRequiredCard)
    && ctx.hasValidOptions
    && decide (ctx.sourceRevision >= 1)
    && (!ctx.cardProjected)

/-- Theorem 1 (Primary Path — Agent Conscious Escalation):
    When the Owner Agent explicitly invokes `escalateToHuman` on an `ownerPending` case,
    it immediately transitions to `humanRequiredCard` with origin `ownerAgentExplicit`,
    without waiting for SLA timeout. -/
theorem agent_conscious_escalation_is_primary
    (ctx : EscalationContext)
    (hState : ctx.state = .ownerPending)
    (hAct : ctx.ownerAction = .escalateToHuman) :
    stepOwnerPending ctx = (.humanRequiredCard, .ownerAgentExplicit) := by
  unfold stepOwnerPending
  rw [hState, hAct]

/-- Theorem 2 (No Premature Auto-Escalation Before SLA):
    While the Owner Agent has not acted yet (`noActionYet`) and `ageMinutes < slaMinutes`,
    the system MUST NOT auto-escalate: state stays `ownerPending`, origin is `none`,
    and no human card is projected. -/
theorem no_premature_auto_escalation_before_sla
    (ctx : EscalationContext)
    (hState : ctx.state = .ownerPending)
    (hNoAct : ctx.ownerAction = .noActionYet)
    (hWithinSla : ctx.ageMinutes < ctx.slaMinutes) :
    stepOwnerPending ctx = (.ownerPending, .none) ∧ shouldProjectCard ctx = false := by
  constructor
  · unfold stepOwnerPending
    rw [hState, hNoAct]
    have hNotGe : ¬ (ctx.ageMinutes >= ctx.slaMinutes) := by omega
    simp [hNotGe]
  · unfold shouldProjectCard
    rw [hState]
    simp

/-- Theorem 3 (Owner Self-Resolution Never Interrupts Human):
    When the Owner Agent resolves the case (`resolveCase`), state moves to `resolvedByOwner`
    with origin `none` and never triggers a human decision card. -/
theorem owner_resolve_never_interrupts_human
    (ctx : EscalationContext)
    (hState : ctx.state = .ownerPending)
    (hRes : ctx.ownerAction = .resolveCase) :
    stepOwnerPending ctx = (.resolvedByOwner, .none) ∧ shouldProjectCard ctx = false := by
  constructor
  · unfold stepOwnerPending
    rw [hState, hRes]
  · unfold shouldProjectCard
    rw [hState]
    simp

/-- Theorem 4 (Timeout Backstop Prevents Silent Starvation):
    If the Owner Agent takes no action and `ageMinutes >= slaMinutes`, the safety-net backstop
    strictly transitions the case to `humanRequiredCard` tagged as `slaTimeoutBackstop`. -/
theorem timeout_backstop_prevents_starvation
    (ctx : EscalationContext)
    (hState : ctx.state = .ownerPending)
    (hNoAct : ctx.ownerAction = .noActionYet)
    (hSla : ctx.ageMinutes >= ctx.slaMinutes) :
    stepOwnerPending ctx = (.humanRequiredCard, .slaTimeoutBackstop) := by
  unfold stepOwnerPending
  rw [hState, hNoAct]
  simp [hSla]

/-- Theorem 5 (Exact Card Projection Boundary):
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

/-- Theorem 6 (Single-Card Idempotency):
    Once `cardProjected = true` for a revision, `shouldProjectCard` is strictly `false`,
    preventing duplicate workbench or Feishu pushes. -/
theorem card_idempotency_no_duplicate_push
    (ctx : EscalationContext)
    (hAlready : ctx.cardProjected = true) :
    shouldProjectCard ctx = false := by
  unfold shouldProjectCard
  simp [hAlready]

end OwnerPendingToHumanDecisionCard
