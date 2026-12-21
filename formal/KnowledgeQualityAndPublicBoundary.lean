/-
  KnowledgeQualityAndPublicBoundary.lean
  Module 9 of the Autonomous Multi-Agent Platform Formal Verification Suite.

  Proves:
  1. Unverified records (`humanVerified = false`) can never pass the 18770 public publish gate.
  2. Arbitrary N-hop automated pipelines (daily_thought -> knowledgeOS -> tutorial -> publish)
     preserve `humanVerified = false` (non-interference by induction on N).
  3. Canonical cognition / KB admission requires explicit source review (`sourceReviewed = true`),
     matching personal-cognition-audit's rule that forwarding != endorsement.
  4. Curated KB admission enforces both a quality floor and a deduplication ceiling.
  5. End-to-end information-flow safety across multi-hop autonomous knowledge pipelines.

  Zero sorry, zero custom axioms. Lean 4.37.1 verified.
-/

namespace KnowledgeQualityAndPublicBoundary

inductive Visibility where
  | privateLocal
  | internalKB
  | publicExternal
  deriving DecidableEq, Repr

/-- A knowledge or personal-observation record flowing through the platform. -/
structure KnowledgeRecord where
  visibility            : Visibility
  sourceReviewed        : Bool
  humanVerified         : Bool
  qualityScore          : Nat
  minQualityFloor       : Nat
  duplicateScore        : Nat
  maxDuplicateThreshold : Nat
  deriving Repr

/-- Automated enrichment step (summarization, tagging, tutorial drafting).
    Crucially, automation may change visibility targets or scores, but can NEVER
    forge `humanVerified := true` or `sourceReviewed := true`. -/
def autoTransform (newVis : Visibility) (newQuality newDup : Nat) (r : KnowledgeRecord) : KnowledgeRecord :=
  { r with
    visibility     := newVis
    qualityScore   := newQuality
    duplicateScore := newDup }

/-- Apply `n` consecutive automated pipeline hops. -/
def iterateAutoTransform (hops : List (Visibility × Nat × Nat)) (r : KnowledgeRecord) : KnowledgeRecord :=
  hops.foldl (fun acc step => autoTransform step.1 step.2.1 step.2.2 acc) r

/-- Gate 1: Canonical KB / personal cognition admission requires explicit source review. -/
def canonicalAdmit (r : KnowledgeRecord) : Bool :=
  r.sourceReviewed

/-- Gate 2: Curated KB quality & deduplication gate. -/
def curatedQualityAdmit (r : KnowledgeRecord) : Bool :=
  r.sourceReviewed &&
  decide (r.qualityScore ≥ r.minQualityFloor) &&
  decide (r.duplicateScore ≤ r.maxDuplicateThreshold)

/-- Gate 3: 18770 Public publish gate (`409 APPROVAL_REQUIRED` unless `humanVerified = true`). -/
def publishGate (r : KnowledgeRecord) : Bool :=
  r.humanVerified && r.sourceReviewed

/--
  Theorem 1 (Unverified Cannot Cross Public Boundary):
  Any record with `humanVerified = false` is rejected by `publishGate`, regardless of its
  visibility label or quality score.
-/
theorem unverified_cannot_cross_public_boundary
    (r : KnowledgeRecord)
    (h_unv : r.humanVerified = false) :
    publishGate r = false := by
  simp [publishGate, h_unv]

/-- Helper lemma: single automated transform preserves `humanVerified`. -/
theorem autoTransform_preserves_humanVerified
    (v : Visibility) (q d : Nat) (r : KnowledgeRecord) :
    (autoTransform v q d r).humanVerified = r.humanVerified := by
  rfl

/-- Helper lemma: arbitrary multi-hop automated pipeline preserves `humanVerified`. -/
theorem iterateAutoTransform_preserves_humanVerified
    (hops : List (Visibility × Nat × Nat)) (r : KnowledgeRecord) :
    (iterateAutoTransform hops r).humanVerified = r.humanVerified := by
  induction hops generalizing r with
  | nil => rfl
  | cons hd tl ih =>
    simp [iterateAutoTransform, List.foldl]
    exact ih (autoTransform hd.1 hd.2.1 hd.2.2 r)

/--
  Theorem 2 (Multi-Hop Non-Interference):
  Starting from any unverified private/personal observation (`humanVerified = false`),
  no finite chain of automated transformations (`daily_thought` -> `knowledgeOS` ->
  `tutorial` -> `draft`) can ever pass the 18770 `publishGate`.
-/
theorem private_never_auto_promoted_to_public
    (r : KnowledgeRecord)
    (hops : List (Visibility × Nat × Nat))
    (h_unv : r.humanVerified = false) :
    publishGate (iterateAutoTransform hops r) = false := by
  have hpres := iterateAutoTransform_preserves_humanVerified hops r
  rw [h_unv] at hpres
  exact unverified_cannot_cross_public_boundary (iterateAutoTransform hops r) hpres

/--
  Theorem 3 (Source Review Required for Canonical KB):
  A staged personal capture whose source has not been explicitly reviewed (`sourceReviewed = false`)
  cannot be admitted to canonical KB or public publish (forwarding != endorsement).
-/
theorem source_review_required_for_canonical_kb
    (r : KnowledgeRecord)
    (h_unrev : r.sourceReviewed = false) :
    canonicalAdmit r = false ∧ curatedQualityAdmit r = false ∧ publishGate r = false := by
  simp [canonicalAdmit, curatedQualityAdmit, publishGate, h_unrev]

/--
  Theorem 4 (Quality Floor & Deduplication Ceiling):
  Any record admitted by `curatedQualityAdmit` satisfies source review, quality floor,
  and deduplication ceiling simultaneously.
-/
theorem quality_and_dedup_floor_enforced
    (r : KnowledgeRecord)
    (h_adm : curatedQualityAdmit r = true) :
    r.sourceReviewed = true ∧
    r.qualityScore ≥ r.minQualityFloor ∧
    r.duplicateScore ≤ r.maxDuplicateThreshold := by
  unfold curatedQualityAdmit at h_adm
  cases h1 : r.sourceReviewed
  · simp [h1] at h_adm
  · simp [h1] at h_adm
    exact ⟨rfl, h_adm.1, h_adm.2⟩

/--
  Theorem 5 (End-to-End Information-Flow Safety):
  For any private observation lacking human verification, after any multi-hop automated
  enrichment chain, `publishGate` stays closed; conversely, any record that passes
  `publishGate` is guaranteed to carry both `humanVerified = true` and `sourceReviewed = true`.
-/
theorem end_to_end_information_flow_safety
    (r_priv r_pub : KnowledgeRecord)
    (hops : List (Visibility × Nat × Nat))
    (h_priv : r_priv.humanVerified = false)
    (h_pub  : publishGate r_pub = true) :
    publishGate (iterateAutoTransform hops r_priv) = false ∧
    r_pub.humanVerified = true ∧
    r_pub.sourceReviewed = true := by
  have h_no_leak := private_never_auto_promoted_to_public r_priv hops h_priv
  unfold publishGate at h_pub
  cases h1 : r_pub.humanVerified <;> cases h2 : r_pub.sourceReviewed <;> simp [h1, h2] at h_pub
  exact ⟨h_no_leak, rfl, rfl⟩

end KnowledgeQualityAndPublicBoundary
