/-
  Module 20: Cross-Platform Content Primitives (G/S/O/C/D/A),
  Online Feedback Relay Closure & External Wisdom Read-Only Isolation.

  Target: Lean 4.19+ / 4.37+ with `-DwarningAsError=true`.
  Zero `sorry`, zero custom axioms.
-/

namespace ContentPrimitivesClosure

/-! ## 1. Feedback Relay Boundedness & Dual-Window Idempotency -/

inductive ReviewWindow where
  | t7
  | t42
  deriving DecidableEq, Repr

def windowMinDelayDays : ReviewWindow → Nat
  | .t7 => 7
  | .t42 => 42

structure RelayState where
  t7Done : Bool
  t42Done : Bool
  epochUsed : Nat
  epochBudget : Nat
  deriving DecidableEq, Repr

def canTriggerWindow (st : RelayState) (w : ReviewWindow) : Bool :=
  if st.epochUsed ≥ st.epochBudget then false
  else match w with
    | .t7 => !st.t7Done
    | .t42 => !st.t42Done

def recordTrigger (st : RelayState) (w : ReviewWindow) : RelayState :=
  if !canTriggerWindow st w then st
  else match w with
    | .t7 => { st with t7Done := true, epochUsed := st.epochUsed + 1 }
    | .t42 => { st with t42Done := true, epochUsed := st.epochUsed + 1 }

def triggeredCount (st : RelayState) : Nat :=
  (if st.t7Done then 1 else 0) + (if st.t42Done then 1 else 0)

theorem triggered_count_le_two (st : RelayState) :
    triggeredCount st ≤ 2 := by
  cases st with
  | mk t7 t42 _ _ =>
    -- Lean 4.19: `decide` chokes on the anonymous epochUsed/epochBudget free
    -- variables; simp+omega reduces the boolean sum without them.
    cases t7 <;> cases t42 <;> simp [triggeredCount] <;> omega

theorem record_trigger_idempotent (st : RelayState) (w : ReviewWindow) :
    recordTrigger (recordTrigger st w) w = recordTrigger st w := by
  cases st with
  | mk t7 t42 used budget =>
    by_cases hge : used ≥ budget
    · cases w <;> simp [recordTrigger, canTriggerWindow, hge]
    · cases w with
      | t7 =>
        cases t7 with
        | true => simp [recordTrigger, canTriggerWindow, hge]
        | false =>
          by_cases hge1 : used + 1 ≥ budget <;>
            simp [recordTrigger, canTriggerWindow, hge, hge1]
      | t42 =>
        cases t42 with
        | true => simp [recordTrigger, canTriggerWindow, hge]
        | false =>
          by_cases hge1 : used + 1 ≥ budget <;>
            simp [recordTrigger, canTriggerWindow, hge, hge1]

theorem record_trigger_respects_budget (st : RelayState) (w : ReviewWindow)
    (h : st.epochUsed ≤ st.epochBudget) :
    (recordTrigger st w).epochUsed ≤ st.epochBudget := by
  cases st with
  | mk t7 t42 used budget =>
    dsimp at h
    by_cases hge : used ≥ budget
    · simp [recordTrigger, canTriggerWindow, hge, h]
    · cases w with
      | t7 =>
        cases t7 <;> simp [recordTrigger, canTriggerWindow, hge] <;> omega
      | t42 =>
        cases t42 <;> simp [recordTrigger, canTriggerWindow, hge] <;> omega

/-! ## 2. Epistemic Lattice & Anti-Hearsay -/

inductive ObservationKind where
  | subjectiveReport
  | externalSourceRecord
  | ownPlatformMeasurement
  deriving DecidableEq, Repr

def canPromoteClaim (kind : ObservationKind) (contradictions : Nat) : Bool :=
  match kind with
  | .ownPlatformMeasurement => contradictions == 0
  | .externalSourceRecord => false
  | .subjectiveReport => false

theorem external_benchmark_cannot_prove_claim (contradictions : Nat) :
    canPromoteClaim .externalSourceRecord contradictions = false := by
  rfl

theorem subjective_report_cannot_prove_claim (contradictions : Nat) :
    canPromoteClaim .subjectiveReport contradictions = false := by
  rfl

/-! ## 3. WIP Cap (<= 8) & 3-Episode Hysteresis Anti-Jitter -/

def maxInconclusive : Nat := 8
def decisionStreakThreshold : Nat := 3

def admitNewClaim (currentInconclusive : Nat) (retireOne : Bool) : Option Nat :=
  if currentInconclusive < maxInconclusive then
    some (currentInconclusive + 1)
  else if retireOne && currentInconclusive == maxInconclusive then
    some maxInconclusive
  else
    none

theorem wip_cap_preserved (cur next : Nat) (retireOne : Bool)
    (hcur : cur ≤ maxInconclusive)
    (hadmit : admitNewClaim cur retireOne = some next) :
    next ≤ maxInconclusive := by
  unfold admitNewClaim maxInconclusive at *
  by_cases hlt : cur < 8
  · simp [hlt] at hadmit
    omega
  · cases retireOne with
    | false => simp [hlt] at hadmit
    | true =>
      have heq : cur = 8 := by omega
      simp [heq] at hadmit
      omega

def canSolidifyDecision (streak : Nat) (ownerApproved : Bool) : Bool :=
  decide (streak ≥ decisionStreakThreshold) && ownerApproved

theorem single_or_double_episode_noise_cannot_mutate_decision
    (streak : Nat) (ownerApproved : Bool) (h : streak < 3) :
    canSolidifyDecision streak ownerApproved = false := by
  unfold canSolidifyDecision decisionStreakThreshold
  have hnot : ¬ (streak ≥ 3) := by omega
  simp [hnot]

theorem non_owner_cannot_solidify_decision (streak : Nat) :
    canSolidifyDecision streak false = false := by
  unfold canSolidifyDecision
  simp

/-! ## 4. Online Provenance Precondition -/

inductive ReleaseStatus where
  | draft
  | testVoided
  | packaged
  | published
  deriving DecidableEq, Repr

structure OnlineAnchor where
  status : ReleaseStatus
  hasRemoteUrl : Bool
  elapsedDays : Nat
  deriving DecidableEq, Repr

def canIngestIncrementalReview (anchor : OnlineAnchor) (w : ReviewWindow) : Bool :=
  (anchor.status == .published) &&
  anchor.hasRemoteUrl &&
  decide (anchor.elapsedDays ≥ windowMinDelayDays w)

theorem test_voided_cannot_pollute_review (hasUrl : Bool) (days : Nat) (w : ReviewWindow) :
    canIngestIncrementalReview { status := .testVoided, hasRemoteUrl := hasUrl, elapsedDays := days } w = false := by
  rfl

theorem missing_remote_url_cannot_pollute_review (st : ReleaseStatus) (days : Nat) (w : ReviewWindow) :
    canIngestIncrementalReview { status := st, hasRemoteUrl := false, elapsedDays := days } w = false := by
  unfold canIngestIncrementalReview
  simp

theorem premature_window_rejected (w : ReviewWindow) (days : Nat)
    (h : days < windowMinDelayDays w) :
    canIngestIncrementalReview { status := .published, hasRemoteUrl := true, elapsedDays := days } w = false := by
  unfold canIngestIncrementalReview
  have hnot : ¬ (days ≥ windowMinDelayDays w) := by omega
  simp [hnot]

/-! ## 5. Privacy Redaction & Human Sovereignty -/

inductive ActorRole where
  | owner
  | contentOpsAgent
  | otherAgent
  deriving DecidableEq, Repr

inductive PrimitiveWriteOp where
  | writeObservation (piiRedacted : Bool)
  | proposeClaim (piiRedacted : Bool)
  | writeDecision (piiRedacted : Bool)
  | activateActivity (piiRedacted : Bool)
  deriving DecidableEq, Repr

def allowPrimitiveWrite (actor : ActorRole) (op : PrimitiveWriteOp) : Bool :=
  match op with
  | .writeObservation red => red
  | .proposeClaim red => red
  | .writeDecision red => red && (actor == .owner)
  | .activateActivity red => red && (actor == .owner)

theorem unredacted_pii_always_rejected (actor : ActorRole) :
    allowPrimitiveWrite actor (.writeObservation false) = false ∧
    allowPrimitiveWrite actor (.proposeClaim false) = false ∧
    allowPrimitiveWrite actor (.writeDecision false) = false ∧
    allowPrimitiveWrite actor (.activateActivity false) = false := by
  simp [allowPrimitiveWrite]

theorem agent_cannot_mutate_decision_or_activate_activity (red : Bool) :
    allowPrimitiveWrite .contentOpsAgent (.writeDecision red) = false ∧
    allowPrimitiveWrite .contentOpsAgent (.activateActivity red) = false ∧
    allowPrimitiveWrite .otherAgent (.writeDecision red) = false ∧
    allowPrimitiveWrite .otherAgent (.activateActivity red) = false := by
  simp [allowPrimitiveWrite]

/-! ## 6. External Wisdom Dual-Library Isolation -/

inductive LibraryTarget where
  | externalWisdom
  | lifeInternal
  deriving DecidableEq, Repr

def allowExternalWisdomWrite (target : LibraryTarget) : Bool :=
  match target with
  | .externalWisdom => true
  | .lifeInternal => false

theorem external_wisdom_never_writes_life :
    allowExternalWisdomWrite .lifeInternal = false := by
  rfl

def allowWeeklySoulDiff (diffsSentThisWeek : Nat) : Bool :=
  decide (diffsSentThisWeek < 1)

theorem weekly_soul_diff_capped_at_one (n : Nat) (h : n ≥ 1) :
    allowWeeklySoulDiff n = false := by
  unfold allowWeeklySoulDiff
  have hnot : ¬ (n < 1) := by omega
  simp [hnot]

end ContentPrimitivesClosure
