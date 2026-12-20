/-!
# Governance Closure, Assistance Liveness, Separation of Duties & Config Conservation (V1)

Formal Lean 4.37.1 verification closing four operational blind spots observed in live
multi-agent governance runs (2026-12-20):
1. Assistance-case anti-starvation (meta-workflow liveness even if HR/resolver stays offline).
2. Separation of duties (no writer self-approval) and bounded non-transitive delegation.
3. Cross-service contract fingerprint alignment (preventing silent HTTP 422 schema drift)
   and canonical skill-branch references (preventing stale pinned-SHA drift).
4. AGENTS.md compression semantic conservation (line count <= 150 AND zero loss of
   required safety invariants across local file + shared skill union).

Zero `sorry`, zero custom axioms.
-/

namespace GovernanceClosureAndSoD

/-! ## 1. Assistance-Case Anti-Starvation (Meta-Workflow Liveness) -/

inductive AssistanceStatus where
  | openCase
  | resolved
  | escalatedToHuman
  deriving DecidableEq, Repr

structure AssistanceCase where
  status : AssistanceStatus
  elapsedHours : Nat
  slaHours : Nat
  slaPos : slaHours > 0

def stepAssistance (c : AssistanceCase) (resolverResponded : Bool) : AssistanceCase :=
  match c.status with
  | .resolved => c
  | .escalatedToHuman => c
  | .openCase =>
      if resolverResponded then
        { c with status := .resolved }
      else if c.elapsedHours + 1 >= c.slaHours then
        { c with status := .escalatedToHuman, elapsedHours := c.elapsedHours + 1 }
      else
        { c with elapsedHours := c.elapsedHours + 1 }

/-- Remaining SLA budget before forced human escalation. -/
def assistancePotential (c : AssistanceCase) : Nat :=
  match c.status with
  | .openCase => c.slaHours - c.elapsedHours
  | .resolved => 0
  | .escalatedToHuman => 0

/-- Stepping an open assistance case without resolver response strictly decreases
    its remaining SLA budget (when not yet past SLA). -/
theorem offline_step_decreases_potential (c : AssistanceCase)
    (hopen : c.status = .openCase)
    (hunder : c.elapsedHours < c.slaHours) :
    assistancePotential (stepAssistance c false) < assistancePotential c := by
  by_cases hge : c.elapsedHours + 1 >= c.slaHours
  · simp [stepAssistance, assistancePotential, hopen, hge]
    omega
  · simp [stepAssistance, assistancePotential, hopen, hge]
    omega

/-- If an open assistance case reaches or exceeds SLA without resolver response,
    the very next watchdog tick forces escalation to `escalatedToHuman`. -/
theorem offline_resolver_forces_human_escalation (c : AssistanceCase)
    (hopen : c.status = .openCase)
    (hge : c.elapsedHours + 1 >= c.slaHours) :
    (stepAssistance c false).status = .escalatedToHuman := by
  simp [stepAssistance, hopen, hge]

/-- Repeated offline watchdog steps for `n` ticks. -/
def stepOfflineN : Nat → AssistanceCase → AssistanceCase
  | 0, c => c
  | n + 1, c => stepOfflineN n (stepAssistance c false)

theorem escalated_is_absorbing (c : AssistanceCase) (n : Nat)
    (hesc : c.status = .escalatedToHuman) :
    (stepOfflineN n c).status = .escalatedToHuman := by
  induction n generalizing c with
  | zero => exact hesc
  | succ k ih =>
      unfold stepOfflineN
      apply ih
      simp [stepAssistance, hesc]

theorem resolved_is_absorbing (c : AssistanceCase) (n : Nat)
    (hres : c.status = .resolved) :
    (stepOfflineN n c).status = .resolved := by
  induction n generalizing c with
  | zero => exact hres
  | succ k ih =>
      unfold stepOfflineN
      apply ih
      simp [stepAssistance, hres]

/-- Bounded-wait liveness: after at most `(c.slaHours - c.elapsedHours) + 1` offline ticks,
    NO assistance case can remain stuck in `openCase` — it is guaranteed to be resolved
    or escalated to human even if HR stays permanently offline. -/
theorem assistance_case_bounded_wait (n : Nat) (c : AssistanceCase)
    (hbound : c.slaHours - c.elapsedHours + 1 <= n) :
    (stepOfflineN n c).status ≠ .openCase := by
  induction n generalizing c with
  | zero => omega
  | succ k ih =>
      unfold stepOfflineN
      cases hst : c.status with
      | resolved =>
          have h1 : (stepAssistance c false).status = .resolved := by
            simp [stepAssistance, hst]
          rw [resolved_is_absorbing _ k h1]
          decide
      | escalatedToHuman =>
          have h1 : (stepAssistance c false).status = .escalatedToHuman := by
            simp [stepAssistance, hst]
          rw [escalated_is_absorbing _ k h1]
          decide
      | openCase =>
          by_cases hge : c.elapsedHours + 1 >= c.slaHours
          · have h1 : (stepAssistance c false).status = .escalatedToHuman :=
              offline_resolver_forces_human_escalation c hst hge
            rw [escalated_is_absorbing _ k h1]
            decide
          · apply ih
            simp [stepAssistance, hst, hge]
            omega

/-! ## 2. Separation of Duties & Bounded Non-Transitive Delegation -/

abbrev ActorId := Nat
abbrev ScopeId := Nat

structure DelegationGrant where
  delegator : ActorId
  delegatee : ActorId
  scope : ScopeId
  hopDepth : Nat
  active : Bool

def maxDelegationHops : Nat := 1

def validDelegation (g : DelegationGrant) (targetScope : ScopeId) : Prop :=
  g.active = true ∧ g.scope = targetScope ∧ g.hopDepth <= maxDelegationHops

/-- Attempting to re-delegate a grant that is already at max hop depth (1) is rejected. -/
theorem delegation_is_non_transitive (g : DelegationGrant) (targetScope : ScopeId)
    (hAtLimit : g.hopDepth = maxDelegationHops) :
    ¬ validDelegation { g with hopDepth := g.hopDepth + 1 } targetScope := by
  intro ⟨_, _, hle⟩
  simp only [maxDelegationHops] at hAtLimit hle
  omega

structure GovernanceClosureRecord where
  ticketScope : ScopeId
  owner : ActorId
  effectiveAuthor : ActorId
  reviewer : ActorId
  delegation : Option DelegationGrant

def closureAdmitted (r : GovernanceClosureRecord) : Prop :=
  r.effectiveAuthor ≠ r.reviewer ∧
  (r.effectiveAuthor = r.owner ∨
    ∃ g, r.delegation = some g ∧
         g.delegator = r.owner ∧
         g.delegatee = r.effectiveAuthor ∧
         validDelegation g r.ticketScope)

/-- No writer self-approval: any admitted governance closure strictly separates
    the effective author from the reviewer/approver. -/
theorem no_self_approval (r : GovernanceClosureRecord) (hadm : closureAdmitted r) :
    r.effectiveAuthor ≠ r.reviewer :=
  hadm.1

/-- Even when acting under valid delegation, the delegatee cannot self-approve,
    and the delegation grant must be active, scope-matched, and within hop bound 1. -/
theorem delegated_closure_enforces_scope_and_sod (r : GovernanceClosureRecord)
    (hadm : closureAdmitted r)
    (hnotOwner : r.effectiveAuthor ≠ r.owner) :
    r.effectiveAuthor ≠ r.reviewer ∧
    ∃ g, r.delegation = some g ∧
         g.delegator = r.owner ∧
         g.delegatee = r.effectiveAuthor ∧
         g.active = true ∧
         g.scope = r.ticketScope ∧
         g.hopDepth <= 1 := by
  rcases hadm with ⟨hneq, hown | ⟨g, hdeg, hdel, hdee, hact, hsc, hhop⟩⟩
  · exact False.elim (hnotOwner hown)
  · exact ⟨hneq, g, hdeg, hdel, hdee, hact, hsc, hhop⟩

/-! ## 3. Contract Fingerprint Alignment & Zero Silent 422 Drift -/

abbrev SchemaFingerprint := Nat

inductive ApiOutcome where
  | accepted2xx
  | rejected422SchemaDrift
  deriving DecidableEq, Repr

def evaluateContractCall (clientFp serverFp : SchemaFingerprint) : ApiOutcome :=
  if clientFp = serverFp then .accepted2xx else .rejected422SchemaDrift

def contractPreflightGate (clientFp serverFp : SchemaFingerprint) : Prop :=
  clientFp = serverFp

/-- Any cross-service call passing the contract fingerprint preflight gate
    cannot fail with HTTP 422 schema drift. -/
theorem contract_preflight_prevents_422 (clientFp serverFp : SchemaFingerprint)
    (hgate : contractPreflightGate clientFp serverFp) :
    evaluateContractCall clientFp serverFp = .accepted2xx ∧
    evaluateContractCall clientFp serverFp ≠ .rejected422SchemaDrift := by
  unfold contractPreflightGate at hgate
  unfold evaluateContractCall
  simp [hgate]

inductive SkillRefMode where
  | canonicalMainBranch
  | pinnedCommitSha (sha : Nat)
  deriving DecidableEq, Repr

def skillRefFreshnessGate (m : SkillRefMode) : Prop :=
  m = .canonicalMainBranch

/-- Passing the skill reference freshness gate guarantees no stale pinned commit SHA. -/
theorem freshness_gate_forbids_pinned_sha (m : SkillRefMode) (sha : Nat)
    (hgate : skillRefFreshnessGate m) :
    m ≠ .pinnedCommitSha sha := by
  unfold skillRefFreshnessGate at hgate
  rw [hgate]
  intro h
  cases h

/-! ## 4. AGENTS.md Compression Semantic Conservation -/

abbrev RuleId := Nat

def hrMaxAgentsMdLines : Nat := 150

structure AgentInstructionState where
  lineCount : Nat
  localRules : List RuleId
  sharedSkillRules : List RuleId

def effectiveRulePresent (s : AgentInstructionState) (r : RuleId) : Prop :=
  r ∈ s.localRules ∨ r ∈ s.sharedSkillRules

def compressionAdmitted (required : List RuleId) (s : AgentInstructionState) : Prop :=
  s.lineCount <= hrMaxAgentsMdLines ∧
  ∀ r, r ∈ required → effectiveRulePresent s r

/-- Any admitted AGENTS.md compression simultaneously enforces the HR L4 <= 150-line
    hygiene bound and guarantees zero loss of required safety invariants across
    (local AGENTS.md ∪ shared SKILL.md). -/
theorem compression_preserves_hygiene_and_invariants
    (required : List RuleId) (s : AgentInstructionState)
    (hadm : compressionAdmitted required s) :
    s.lineCount <= 150 ∧
    ∀ r, r ∈ required → (r ∈ s.localRules ∨ r ∈ s.sharedSkillRules) :=
  hadm

/-- Moving a rule from local AGENTS.md into the referenced shared SKILL.md
    strictly preserves its presence in the effective rule union. -/
theorem offloading_rule_to_shared_skill_preserves_semantics
    (s : AgentInstructionState) (r : RuleId)
    (hInShared : r ∈ s.sharedSkillRules) :
    effectiveRulePresent { s with localRules := s.localRules.filter (· != r) } r := by
  unfold effectiveRulePresent
  right
  exact hInShared

#print axioms offline_step_decreases_potential
#print axioms offline_resolver_forces_human_escalation
#print axioms assistance_case_bounded_wait
#print axioms delegation_is_non_transitive
#print axioms no_self_approval
#print axioms delegated_closure_enforces_scope_and_sod
#print axioms contract_preflight_prevents_422
#print axioms freshness_gate_forbids_pinned_sha
#print axioms compression_preserves_hygiene_and_invariants
#print axioms offloading_rule_to_shared_skill_preserves_semantics

end GovernanceClosureAndSoD
