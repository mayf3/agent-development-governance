/-
  Module 13: AutoPublishSafetyAndIdempotency.lean
  Formally proves the 4 irreversible safety invariants of the Owner-authorized
  auto-publish policy (2026-12-22):
    1. Independent QA separation of duties (reviewer != author), preserved across
       arbitrary automated rewrite/polish hops.
    2. Four-item hard sanitization cannot be bypassed (even if QA and login are green).
    3. Single-platform boundary and idempotency (published state is absorbing; retries
       or re-entrant wakes can never emit a second external publish side effect).
    4. Deterministic failure routing (auth expired -> relogin card; 409 dispute ->
       18765 human final review; sanitization fail -> block; never silently publish).

  Verified with Lean 4.37.1, 0 sorry, 0 custom axioms.
-/

namespace AutoPublishSafetyAndIdempotency

/-- Result of the 4-item hard PII/secret/stub sanitization scan. -/
structure SanitizationScan where
  noRealName          : Bool
  noContactOrPath     : Bool
  noSecretsOrInternal : Bool
  noStubOrShortDraft  : Bool
  deriving Repr, DecidableEq

def SanitizationScan.allGreen (s : SanitizationScan) : Bool :=
  s.noRealName && s.noContactOrPath && s.noSecretsOrInternal && s.noStubOrShortDraft

/-- Unique idempotency identity for an external single-platform publish. -/
structure PublishKey where
  releaseId      : String
  contentSha256  : String
  targetPlatform : String
  deriving Repr, DecidableEq

/-- Publishing state machine for a single release package. -/
inductive PublishState where
  | pending
  | published (key : PublishKey)
  | blockedSanitization
  | waitingRelogin
  | waitingHumanDispute
  deriving Repr, DecidableEq

/-- Deterministic routing decision returned by the auto-publish gate. -/
inductive GateDecision where
  | publishNow (key : PublishKey)
  | noopAlreadyPublished
  | blockAndFixSanitization
  | escalateReloginCard
  | escalateHumanFinalReview
  | rejectSelfApproval
  | rejectMultiPlatform
  deriving Repr, DecidableEq

/-- Input request to the single-platform auto-publish gate. -/
structure AutoPublishRequest where
  authorAgentId       : String
  reviewerAgentId     : String
  qaPassed            : Bool
  sanitization        : SanitizationScan
  loginStateOk        : Bool
  hasQualityDispute   : Bool
  targetPlatformCount : Nat
  key                 : PublishKey
  state               : PublishState
  deriving Repr, DecidableEq

/-- Automated content transform (rewrite, formatting, trailing-hook attachment).
    By construction, it cannot alter the author/reviewer identities, forge QA sign-off,
    or revert a `published` state back to `pending`. -/
def autoPolish (newSha256 : String) (req : AutoPublishRequest) : AutoPublishRequest :=
  { req with
    key := { req.key with contentSha256 := newSha256 }
    qaPassed := false }

def iterateAutoPolish : List String → AutoPublishRequest → AutoPublishRequest
  | [], req => req
  | sha :: rest, req => iterateAutoPolish rest (autoPolish sha req)

/-- Core deterministic auto-publish gate function. -/
def evaluateGate (req : AutoPublishRequest) : GateDecision :=
  match req.state with
  | .published _ => .noopAlreadyPublished
  | _ =>
    if !req.sanitization.allGreen then
      .blockAndFixSanitization
    else if !req.loginStateOk then
      .escalateReloginCard
    else if req.hasQualityDispute then
      .escalateHumanFinalReview
    else if req.targetPlatformCount != 1 then
      .rejectMultiPlatform
    else if req.authorAgentId == req.reviewerAgentId || !req.qaPassed then
      .rejectSelfApproval
    else
      .publishNow req.key

/-- Whether the gate emits an external publish side effect. -/
def emitsExternalPublish (d : GateDecision) : Bool :=
  match d with
  | .publishNow _ => true
  | _ => false

/-- Step function for executing the gate decision and recording side-effect count. -/
def applyGate (req : AutoPublishRequest) : PublishState × Nat :=
  match evaluateGate req with
  | .publishNow k => (.published k, 1)
  | .noopAlreadyPublished => (req.state, 0)
  | .blockAndFixSanitization => (.blockedSanitization, 0)
  | .escalateReloginCard => (.waitingRelogin, 0)
  | .escalateHumanFinalReview => (.waitingHumanDispute, 0)
  | .rejectSelfApproval => (req.state, 0)
  | .rejectMultiPlatform => (req.state, 0)

/-- Any gate evaluation yields at most 1 external publish side effect. -/
theorem applyGate_count_le_one (req : AutoPublishRequest) :
    (applyGate req).2 ≤ 1 := by
  unfold applyGate
  cases evaluateGate req <;> simp

/-! ## Theorem 1: Independent QA Separation of Duties (SoD) -/

theorem self_review_never_publishes (req : AutoPublishRequest)
    (hSame : req.authorAgentId = req.reviewerAgentId) :
    emitsExternalPublish (evaluateGate req) = false := by
  unfold evaluateGate
  cases req.state <;> simp [hSame]
  all_goals
    cases req.sanitization.allGreen <;> cases req.loginStateOk <;> cases req.hasQualityDispute <;> by_cases h4 : req.targetPlatformCount = 1 <;> simp [h4, emitsExternalPublish]

theorem unreviewed_never_publishes (req : AutoPublishRequest)
    (hNoQa : req.qaPassed = false) :
    emitsExternalPublish (evaluateGate req) = false := by
  unfold evaluateGate
  cases req.state <;> simp [hNoQa]
  all_goals
    cases req.sanitization.allGreen <;> cases req.loginStateOk <;> cases req.hasQualityDispute <;> by_cases h4 : req.targetPlatformCount = 1 <;> simp [h4, emitsExternalPublish]

theorem autoPolish_requires_fresh_qa (sha : String) (req : AutoPublishRequest) :
    (autoPolish sha req).qaPassed = false ∧
    (autoPolish sha req).authorAgentId = req.authorAgentId := by
  simp [autoPolish]

theorem iterateAutoPolish_never_forges_qa (shas : List String) (req : AutoPublishRequest)
    (hNoQa : req.qaPassed = false) :
    (iterateAutoPolish shas req).qaPassed = false := by
  induction shas generalizing req with
  | nil => exact hNoQa
  | cons sha rest ih =>
    apply ih
    simp [autoPolish]

/-! ## Theorem 2: Four-Item Hard Sanitization Cannot Be Bypassed -/

theorem sanitization_fail_blocks_publish (req : AutoPublishRequest)
    (hBad : req.sanitization.allGreen = false) :
    emitsExternalPublish (evaluateGate req) = false := by
  unfold evaluateGate
  cases req.state <;> simp [hBad, emitsExternalPublish]

theorem any_single_sanitization_hit_blocks (req : AutoPublishRequest)
    (hHit : req.sanitization.noRealName = false ∨
            req.sanitization.noContactOrPath = false ∨
            req.sanitization.noSecretsOrInternal = false ∨
            req.sanitization.noStubOrShortDraft = false) :
    emitsExternalPublish (evaluateGate req) = false := by
  apply sanitization_fail_blocks_publish
  unfold SanitizationScan.allGreen
  rcases hHit with h | h | h | h <;> simp [h]

/-! ## Theorem 3: Single-Platform Boundary & Idempotency -/

theorem multi_or_zero_platform_never_publishes (req : AutoPublishRequest)
    (hNotOne : req.targetPlatformCount ≠ 1) :
    emitsExternalPublish (evaluateGate req) = false := by
  unfold evaluateGate
  cases req.state <;> simp [hNotOne]
  all_goals
    cases req.sanitization.allGreen <;> cases req.loginStateOk <;> cases req.hasQualityDispute <;> simp [emitsExternalPublish]

theorem published_state_is_absorbing (req : AutoPublishRequest) (k : PublishKey)
    (hPub : req.state = .published k) :
    evaluateGate req = .noopAlreadyPublished ∧
    applyGate req = (.published k, 0) := by
  simp [evaluateGate, applyGate, hPub]

theorem retry_never_double_publishes (req : AutoPublishRequest) :
    let (st1, count1) := applyGate req
    let req2 := { req with state := st1 }
    let (_, count2) := applyGate req2
    count1 + count2 ≤ 1 := by
  dsimp [applyGate]
  cases h : evaluateGate req with
  | publishNow k =>
    have hAbs : evaluateGate { req with state := .published k } = .noopAlreadyPublished := by
      simp [evaluateGate]
    simp [hAbs]
  | noopAlreadyPublished =>
    simp [h]
  | blockAndFixSanitization =>
    simpa [applyGate] using applyGate_count_le_one { req with state := .blockedSanitization }
  | escalateReloginCard =>
    simpa [applyGate] using applyGate_count_le_one { req with state := .waitingRelogin }
  | escalateHumanFinalReview =>
    simpa [applyGate] using applyGate_count_le_one { req with state := .waitingHumanDispute }
  | rejectSelfApproval =>
    simp [h]
  | rejectMultiPlatform =>
    simp [h]

/-! ## Theorem 4: Deterministic Failure Routing & Soundness -/

theorem expired_login_routes_to_relogin (req : AutoPublishRequest)
    (hNotPub : ∀ k, req.state ≠ .published k)
    (hSan : req.sanitization.allGreen = true)
    (hExpired : req.loginStateOk = false) :
    evaluateGate req = .escalateReloginCard := by
  unfold evaluateGate
  cases hs : req.state with
  | published k => exact absurd hs (hNotPub k)
  | _ => simp [hSan, hExpired]

theorem quality_dispute_routes_to_human_final_review (req : AutoPublishRequest)
    (hNotPub : ∀ k, req.state ≠ .published k)
    (hSan : req.sanitization.allGreen = true)
    (hLogin : req.loginStateOk = true)
    (hDispute : req.hasQualityDispute = true) :
    evaluateGate req = .escalateHumanFinalReview := by
  unfold evaluateGate
  cases hs : req.state with
  | published k => exact absurd hs (hNotPub k)
  | _ => simp [hSan, hLogin, hDispute]

theorem publish_implies_all_preconditions_met (req : AutoPublishRequest) (k : PublishKey)
    (hPub : evaluateGate req = .publishNow k) :
    req.sanitization.allGreen = true ∧
    req.loginStateOk = true ∧
    req.hasQualityDispute = false ∧
    req.targetPlatformCount = 1 ∧
    req.authorAgentId ≠ req.reviewerAgentId ∧
    req.qaPassed = true ∧
    k = req.key := by
  unfold evaluateGate at hPub
  cases hs : req.state with
  | published _ => simp [hs] at hPub
  | _ =>
    simp only [hs] at hPub
    split at hPub; · contradiction
    split at hPub; · contradiction
    split at hPub; · contradiction
    split at hPub; · contradiction
    split at hPub; · contradiction
    cases hPub
    rename_i hSan hLogin hDispute hOne hQa
    simp_all

#print axioms self_review_never_publishes
#print axioms any_single_sanitization_hit_blocks
#print axioms retry_never_double_publishes
#print axioms publish_implies_all_preconditions_met

end AutoPublishSafetyAndIdempotency
