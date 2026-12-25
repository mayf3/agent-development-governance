/-
Module 25: IntakeSlaAndAssistanceVisibility
Formalizes the two engine-liveness gaps surfaced by the Module 23 order
(e233372a) during the 2026-12-24 4001 outage window:

  Gap A — Intake SLA timer enforcement: the CTO workbench template declares
    `intake_sla_hours` and an `intake_sla_escalate` TERMINATE transition, but
    the engine implements neither. The model specifies the deterministic
    timer policy: an un-dispatched, un-escalated intake visit strictly past
    its SLA deadline MUST escalate to `humanRequired` — exactly once.

  Gap B — OWNER_PENDING assistance-case visibility: an unresolved assistance
    case gates every transition on its visit (409 `assistance_open`), yet
    nothing projects it to the human cockpit. The model specifies the
    visibility loop: every non-resolved assistance case MUST carry a
    projected cockpit card; the only card-less state is `resolved`.

Core invariants (0 sorry, 0 custom axioms, Lean 4.19 pure core):
  1. `sla_never_fires_early`        — the timer cannot fire before its deadline.
  2. `sla_fires_targets_human`      — past deadline it fires and targets `humanRequired`.
  3. `sla_no_refire`                — dispatched or already-escalated visits never re-fire.
  4. `open_or_escalated_has_card`   — every open/escalated case carries a projected card.
  5. `cardless_is_resolved`         — the only card-less assistance state is `resolved`;
                                     there is no silent `assistance_open` lock.
-/

namespace IntakeSlaAndAssistanceVisibility

inductive NodeKey where
  | intake | build | verify | humanRequired | completed
  deriving DecidableEq, Repr

inductive AssistanceStatus where
  | openPending | escalatedHuman | resolved
  deriving DecidableEq, Repr

structure Clock where
  nowMs : Nat
  deriving DecidableEq, Repr

structure IntakeVisit where
  enteredAtMs : Nat
  slaHours : Nat
  dispatched : Bool
  escalated : Bool
  deriving DecidableEq, Repr

def slaDeadlineMs (v : IntakeVisit) : Nat :=
  v.enteredAtMs + v.slaHours * 3600000

/-- Deterministic timer predicate: un-dispatched, un-escalated, past deadline. -/
def slaExpired (v : IntakeVisit) (c : Clock) : Bool :=
  !v.dispatched && !v.escalated && decide (c.nowMs ≥ slaDeadlineMs v)

/-- The SLA escalation action: `humanRequired`, nothing else. -/
def escalateIntake (v : IntakeVisit) (c : Clock) : Option NodeKey :=
  if slaExpired v c then some NodeKey.humanRequired else none

structure AssistanceCase where
  status : AssistanceStatus
  projectedCard : Bool
  openedAtMs : Nat
  deriving DecidableEq, Repr

/-- Cockpit visibility policy: every non-resolved case carries a projected card. -/
def cardProjectedFor (a : AssistanceCase) : Bool :=
  a.status != AssistanceStatus.resolved

-- ── Theorem 1: the timer never fires early ────────────────────────────────
theorem sla_never_fires_early (v : IntakeVisit) (c : Clock)
    (h : c.nowMs < v.enteredAtMs + v.slaHours * 3600000) :
    escalateIntake v c = none := by
  have hExp : slaExpired v c = false := by
    simp [slaExpired, slaDeadlineMs]
    omega
  simp [escalateIntake, hExp]

-- ── Theorem 2: past deadline it fires and targets humanRequired ───────────
theorem sla_fires_targets_human (v : IntakeVisit) (c : Clock)
    (h : v.enteredAtMs + v.slaHours * 3600000 ≤ c.nowMs)
    (hd : v.dispatched = false)
    (he : v.escalated = false) :
    escalateIntake v c = some NodeKey.humanRequired := by
  simp [slaExpired, slaDeadlineMs, escalateIntake, h, hd, he]

-- ── Theorem 3: dispatched or already-escalated visits never re-fire ───────
theorem sla_no_refire (v : IntakeVisit) (c : Clock)
    (hOr : v.dispatched = true ∨ v.escalated = true) :
    escalateIntake v c = none := by
  have hExp : slaExpired v c = false := by
    simp [slaExpired, slaDeadlineMs]
    cases hOr with
    | inl hd => simp [hd]
    | inr he => simp [he]
  simp [escalateIntake, hExp]

-- ── Theorem 4: every open or escalated case carries a projected card ──────
theorem open_or_escalated_has_card (a : AssistanceCase)
    (h : a.status = AssistanceStatus.openPending ∨
         a.status = AssistanceStatus.escalatedHuman) :
    cardProjectedFor a = true := by
  cases h with
  | inl h => simp [cardProjectedFor, h]
  | inr h => simp [cardProjectedFor, h]

-- ── Theorem 5: the only card-less assistance state is resolved ────────────
theorem cardless_is_resolved (a : AssistanceCase)
    (h : cardProjectedFor a = false) :
    a.status = AssistanceStatus.resolved := by
  cases hs : a.status with
  | openPending => simp [cardProjectedFor, hs] at h
  | escalatedHuman => simp [cardProjectedFor, hs] at h
  | resolved => simp [hs]

end IntakeSlaAndAssistanceVisibility
