/-
  Module 16: Delivery Accountability, Typed Assistance Routing,
  Honest Experiment Closure, and Sequence-Preserving Ledger Safety.

  Compiled under Lean 4.37.1 with `-DwarningAsError=true`.
  Zero `sorry`, zero custom axioms.
-/

namespace DeliveryAccountability

/-! ## 1. Six-Outcome Handshake & Anti-Fake-Success -/

structure ArtifactEvidence where
  artifactExists : Bool
  schemaValid : Bool
  readableByDownstream : Bool
  deriving DecidableEq, Repr

def ArtifactEvidence.isQualified (e : ArtifactEvidence) : Bool :=
  e.artifactExists && e.schemaValid && e.readableByDownstream

inductive AgentTurnResult where
  | qualifiedArtifact (ev : ArtifactEvidence)
  | rejectedForRework (reasonNonEmpty : Bool)
  | missingUpstreamInput (upstreamProducerAssigned : Bool)
  | technicalFault (retryRemaining : Nat)
  | ownerDecisionRequired (cardWritable : Bool)
  | effectUnknown
  | unverifiedTextReply
  deriving DecidableEq, Repr

inductive NextStep where
  | advanceToNextNode
  | returnToProducerForRework
  | requestUpstreamBackfillAndVerify
  | boundedTechRetryOrOps
  | deliverOwnerDecisionCard
  | readbackBeforeAnyRetry
  | rejectTurnAsIncomplete
  deriving DecidableEq, Repr

def decideNextStep : AgentTurnResult → NextStep
  | .qualifiedArtifact ev =>
      if ev.isQualified then .advanceToNextNode else .rejectTurnAsIncomplete
  | .rejectedForRework reasonNonEmpty =>
      if reasonNonEmpty then .returnToProducerForRework else .rejectTurnAsIncomplete
  | .missingUpstreamInput upstreamAssigned =>
      if upstreamAssigned then .requestUpstreamBackfillAndVerify else .rejectTurnAsIncomplete
  | .technicalFault _ => .boundedTechRetryOrOps
  | .ownerDecisionRequired cardWritable =>
      if cardWritable then .deliverOwnerDecisionCard else .rejectTurnAsIncomplete
  | .effectUnknown => .readbackBeforeAnyRetry
  | .unverifiedTextReply => .rejectTurnAsIncomplete

theorem unverified_reply_never_advances :
    decideNextStep .unverifiedTextReply ≠ .advanceToNextNode := by
  decide

theorem advance_requires_qualified_and_readable_artifact
    (r : AgentTurnResult)
    (h : decideNextStep r = .advanceToNextNode) :
    ∃ ev, r = .qualifiedArtifact ev ∧
      ev.artifactExists = true ∧
      ev.schemaValid = true ∧
      ev.readableByDownstream = true := by
  cases r with
  | qualifiedArtifact ev =>
      cases ev with
      | mk a s rd =>
          cases a <;> cases s <;> cases rd <;> simp [decideNextStep, ArtifactEvidence.isQualified] at h
          exact ⟨⟨true, true, true⟩, rfl, rfl, rfl, rfl⟩
  | rejectedForRework b =>
      cases b <;> simp [decideNextStep] at h
  | missingUpstreamInput b =>
      cases b <;> simp [decideNextStep] at h
  | technicalFault n =>
      simp [decideNextStep] at h
  | ownerDecisionRequired b =>
      cases b <;> simp [decideNextStep] at h
  | effectUnknown =>
      simp [decideNextStep] at h
  | unverifiedTextReply =>
      simp [decideNextStep] at h

theorem owner_card_requires_writable_endpoint
    (w : Bool)
    (h : decideNextStep (.ownerDecisionRequired w) = .deliverOwnerDecisionCard) :
    w = true := by
  cases w <;> simp [decideNextStep] at h ⊢

/-! ## 2. Typed Assistance Routing & Parent-Resume Obligation -/

inductive AssistanceRootCause where
  | missingUpstreamBody
  | platformAuthOrEndpointFault
  | missingWorkflowDefinition
  | missingAssetLicense
  | reworkBudgetExceeded
  deriving DecidableEq, Repr

inductive RecoveryOwner where
  | upstreamProducer
  | platformTechOps
  | hrWorkflowAdmin
  | assetProviderOrOwner
  | businessOwnerDecision
  | blindReviewerRetry
  deriving DecidableEq, Repr

structure RepairDispatch where
  owner : RecoveryOwner
  mustRecheckParentOnClose : Bool
  deriving DecidableEq, Repr

def routeAssistance : AssistanceRootCause → RepairDispatch
  | .missingUpstreamBody => ⟨.upstreamProducer, true⟩
  | .platformAuthOrEndpointFault => ⟨.platformTechOps, true⟩
  | .missingWorkflowDefinition => ⟨.hrWorkflowAdmin, true⟩
  | .missingAssetLicense => ⟨.assetProviderOrOwner, true⟩
  | .reworkBudgetExceeded => ⟨.businessOwnerDecision, true⟩

theorem assistance_never_blindly_retries_reviewer (c : AssistanceRootCause) :
    (routeAssistance c).owner ≠ .blindReviewerRetry := by
  cases c <;> decide

theorem every_repair_must_recheck_parent (c : AssistanceRootCause) :
    (routeAssistance c).mustRecheckParentOnClose = true := by
  cases c <;> rfl

/-! ## 3. Writable Human Cockpit Endpoint Static Gate -/

inductive EndpointMode where
  | readOnlyGet
  | readWriteVerified
  deriving DecidableEq, Repr

def validateOwnerCardTarget : EndpointMode → Bool
  | .readOnlyGet => false
  | .readWriteVerified => true

theorem readonly_inbox_rejected_statically :
    validateOwnerCardTarget .readOnlyGet = false := rfl

/-! ## 4. Honest Experiment Closure (14-Day Feedback Deadline) -/

inductive ExperimentReality where
  | positiveFeedback
  | negativeFeedback
  | exposureWithZeroFeedback
  | insufficientExposure
  | platformObservationFailed
  | publishExecutionFailed
  deriving DecidableEq, Repr

inductive ClosureOutcome where
  | closedPositiveEvidence
  | closedNegativeEvidence
  | closedZeroFeedbackHonest
  | closedInsufficientExposure
  | closedObservationFailed
  | failedWithRecoveryObligation
  deriving DecidableEq, Repr

def classifyExperimentClosure : ExperimentReality → ClosureOutcome
  | .positiveFeedback => .closedPositiveEvidence
  | .negativeFeedback => .closedNegativeEvidence
  | .exposureWithZeroFeedback => .closedZeroFeedbackHonest
  | .insufficientExposure => .closedInsufficientExposure
  | .platformObservationFailed => .closedObservationFailed
  | .publishExecutionFailed => .failedWithRecoveryObligation

def isTerminalClosure : ClosureOutcome → Bool
  | .closedPositiveEvidence => true
  | .closedNegativeEvidence => true
  | .closedZeroFeedbackHonest => true
  | .closedInsufficientExposure => true
  | .closedObservationFailed => true
  | .failedWithRecoveryObligation => false

theorem zero_feedback_terminates_honestly :
    isTerminalClosure (classifyExperimentClosure .exposureWithZeroFeedback) = true := rfl

theorem all_non_execution_failure_realities_terminate_honestly
    (r : ExperimentReality)
    (h : r ≠ .publishExecutionFailed) :
    isTerminalClosure (classifyExperimentClosure r) = true := by
  cases r with
  | publishExecutionFailed => exact absurd rfl h
  | _ => rfl

/-! ## 5. Sequence-Preserving Ledger Compaction Invariant (Fixes Module 15 Blind Spot) -/

/-- Strict contiguity invariant matching `readback-ledger.js`:
    consecutive sequence numbers for an attempt must increment by exactly 1. -/
def seqContiguous : List Nat → Prop
  | [] => True
  | [_] => True
  | a :: b :: rest => b = a + 1 ∧ seqContiguous (b :: rest)

/-- Naive compaction that keeps only first and last breaks contiguity whenever
    at least one intermediate sequence number is dropped (last ≥ first + 2). -/
theorem naive_drop_middle_breaks_contiguity (first last : Nat) (h : last ≥ first + 2) :
    ¬ seqContiguous [first, last] := by
  intro hc
  rcases hc with ⟨heq, _⟩
  omega

/-- Re-indexing a kept list of length `k` to `[1, 2, ..., k]` restores strict contiguity. -/
def seqFrom (start : Nat) : Nat → List Nat
  | 0 => []
  | n + 1 => start :: seqFrom (start + 1) n

theorem seqFrom_contiguous (start n : Nat) :
    seqContiguous (seqFrom start n) := by
  induction n generalizing start with
  | zero => trivial
  | succ k ih =>
      cases k with
      | zero => trivial
      | succ m =>
          exact ⟨rfl, ih (start + 1)⟩

/-- Any full contiguous history `[1..n]` remains contiguous when preserved intact
    or when appended with the next sequential event `n + 1`. -/
theorem append_next_preserves_contiguity (start n : Nat) :
    seqFrom start n ++ [start + n] = seqFrom start (n + 1) := by
  induction n generalizing start with
  | zero => simp [seqFrom]
  | succ k ih =>
      simp only [seqFrom, List.cons_append]
      have h := ih (start + 1)
      have hEq : start + 1 + k = start + (k + 1) := by omega
      rw [hEq] at h
      rw [h]
      rfl

theorem full_history_plus_next_is_contiguous (n : Nat) :
    seqContiguous (seqFrom 1 n ++ [n + 1]) := by
  have h : seqFrom 1 n ++ [1 + n] = seqFrom 1 (n + 1) := append_next_preserves_contiguity 1 n
  have hComm : n + 1 = 1 + n := by omega
  rw [hComm, h]
  exact seqFrom_contiguous 1 (n + 1)

end DeliveryAccountability
