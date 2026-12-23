/-
  Module 20: Cross-Platform Content Primitives (G/S/O/C/D/A) &
  Online Feedback Relay Closure.

  Formalizes the 5 structural invariants of the unified Build-in-Public
  content review loop (podcast + article + video -> 18770 publish-cdw ->
  online T+7 / T+42 fetch -> Content Review Workbench -> primitives):
    1. Feedback Relay Boundedness & Dual-Window Idempotency (T+7, T+42).
    2. Epistemic Lattice & Anti-Hearsay (external benchmarks cannot
       directly prove Claims or mutate Decisions).
    3. WIP Cap (<= 8 INCONCLUSIVE) & 3-Episode Hysteresis Anti-Jitter.
    4. Online Provenance Precondition (drafts/test_voided/premature
       windows cannot pollute State or Claim evidence).
    5. Privacy Redaction & Human Decision Sovereignty.

  Target: Lean 4.37.1 with `-DwarningAsError=true`.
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
  if st.epochUsed >= st.epochBudget then false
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
  unfold triggeredCount
  cases st.t7Done <;> cases st.t42Done <;> decide

theorem record_trigger_idempotent (st : RelayState) (w : ReviewWindow) :
    recordTrigger (recordTrigger st w) w = recordTrigger st w := by
  unfold recordTrigger canTriggerWindow
  cases h : (st.epochUsed >= st.epochBudget)
  · cases w
    · cases ht7 : st.t7Done <;> simp [h, ht7]
    · cases ht42 : st.t42Done <;> simp [h, ht42]
  · simp [h]

theorem record_trigger_respects_budget (st : RelayState) (w : ReviewWindow)
    (h : st.epochUsed ≤ st.epochBudget) :
    (recordTrigger st w).epochUsed ≤ st.epochBudget := by
  unfold recordTrigger canTriggerWindow
  by_cases hge : st.epochUsed ≥ st.epochBudget
  · simp [hge, h]
  · have hlt : st.epochUsed < st.epochBudget := Nat.lt_of_not_ge hge
    cases w
    · cases ht7 : st.t7Done <;> simp [hge, ht7] <;> omega
    · cases ht42 : st.t42Done <;> simp [hge, ht42] <;> omega

/-! ## 2. Epistemic Lattice & Anti-Hearsay -/

inductive ObservationKind where
  | subjectiveReport
  | externalSourceRecord
  | ownPlatformMeasurement
  deriving DecidableEq, Repr

inductive ClaimStatus where
  | inconclusive
  | supported
  | weakened
  | contradicted
  | retired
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
  · simp [hlt] at hadmit
    cases retireOne
    · simp at hadmit
    · simp at hadmit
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

end ContentPrimitivesClosure
