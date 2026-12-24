namespace AgentArchitectureBoundaryAndHrGate

set_option maxHeartbeats 1000000

/-!
Formal Mathematical Model & Proofs: Unattended Multi-Stage AI Agent Architecture Boundaries
and HR New-Role / New-Workflow Admission Gate (v1.0 — Dec 2026 Empirical Consensus).

Zero Mathlib, dual-compatible with Lean 4.19.0 and Lean 4.37.1 (`-DwarningAsError=true`).

Covers:
  Part A: Three-Tier Split Law (Skill vs Staged Agent vs Whitelisted Parallel Sub-Agent)
          & Anti-Pseudo-Multi-Agent Proofs + Tool-Mount Ceiling (<= 15)
  Part B: Four Silent-Failure Guardrails (Default-FAIL, Freshness Hash, 3-Strike
          Fingerprint Circuit Breaker, Negative Knowledge Preservation across Clean
          Sessions, 60-Min Reliability Horizon, and Forum Read-Only Event Sink Law)
  Part C: Unified Deterministic HR Admission Gate (`evaluateHrProposal`) & Soundness
          Theorem (`hr_admitted_implies_full_compliance`)
-/

/-! ### Part A: Three-Tier Split Law & Tool-Mount Budget -/

def maxToolsPerMount : Nat := 15
def maxSessionMinutes : Nat := 60
def maxParallelSubAgents : Nat := 5
def threeStrikeLimit : Nat := 3

inductive SplitTier where
  | mergeAsSkill
  | separateStagedAgent
  | parallelSubAgentWhitelist
  deriving DecidableEq, Repr

structure RoleBoundary where
  securityDomain : Nat
  toolSetDisjoint : Bool
  requiresZeroHistoryAudit : Bool
  modelTierDistinct : Bool
  mountedToolCount : Nat
  deriving DecidableEq, Repr

/-- Deterministic three-tier classification comparing an existing role against a proposed role. -/
def classifyRoleSplit (existing proposed : RoleBoundary) : SplitTier :=
  if existing.securityDomain ≠ proposed.securityDomain
     || proposed.toolSetDisjoint
     || proposed.requiresZeroHistoryAudit
     || proposed.modelTierDistinct then
    .separateStagedAgent
  else
    .mergeAsSkill

def toolMountAllowed (b : RoleBoundary) : Bool :=
  decide (b.mountedToolCount ≤ maxToolsPerMount)

structure ParallelSubAgentSpec where
  isReadOnlyCollection : Bool
  isZeroHistoryAuditor : Bool
  isHeterogeneousTiered : Bool
  writesOverlappingMutableState : Bool
  hasWorktreeAndGateIsolation : Bool
  concurrency : Nat
  deriving DecidableEq, Repr

def allowParallelSubAgent (s : ParallelSubAgentSpec) : Bool :=
  let onWhitelist := s.isReadOnlyCollection || s.isZeroHistoryAuditor || s.isHeterogeneousTiered
  let writeSafe := (!s.writesOverlappingMutableState) || s.hasWorktreeAndGateIsolation
  let fanoutSafe := decide (s.concurrency ≤ maxParallelSubAgents)
  onWhitelist && writeSafe && fanoutSafe

theorem same_domain_overlap_must_merge_as_skill
    (existing proposed : RoleBoundary)
    (hDom : existing.securityDomain = proposed.securityDomain)
    (hTools : proposed.toolSetDisjoint = false)
    (hAudit : proposed.requiresZeroHistoryAudit = false)
    (hTier : proposed.modelTierDistinct = false) :
    classifyRoleSplit existing proposed = .mergeAsSkill := by
  simp [classifyRoleSplit, hDom, hTools, hAudit, hTier]

theorem physical_domain_separation_justifies_staged_agent
    (existing proposed : RoleBoundary)
    (hDiff : existing.securityDomain ≠ proposed.securityDomain) :
    classifyRoleSplit existing proposed = .separateStagedAgent := by
  simp [classifyRoleSplit, hDiff]

theorem zero_history_audit_justifies_staged_agent
    (existing proposed : RoleBoundary)
    (hAudit : proposed.requiresZeroHistoryAudit = true) :
    classifyRoleSplit existing proposed = .separateStagedAgent := by
  simp [classifyRoleSplit, hAudit]

theorem tool_budget_exceeds_ceiling_rejected
    (b : RoleBoundary) (hOver : maxToolsPerMount < b.mountedToolCount) :
    toolMountAllowed b = false := by
  simp [toolMountAllowed]
  omega

theorem concurrent_mutable_write_without_isolation_forbidden
    (s : ParallelSubAgentSpec)
    (hOverlap : s.writesOverlappingMutableState = true)
    (hNoIso : s.hasWorktreeAndGateIsolation = false) :
    allowParallelSubAgent s = false := by
  simp [allowParallelSubAgent, hOverlap, hNoIso]

/-! ### Part B: Four Silent-Failure Guardrails & Forum Iron Law -/

inductive PassWriter where
  | agentSelfClaim
  | deterministicHostRunner
  deriving DecidableEq, Repr

structure AcceptanceLedger where
  passes : Bool
  verifiedHeadHash : Nat
  deriving DecidableEq, Repr

def initialAcceptanceLedger : AcceptanceLedger :=
  { passes := false, verifiedHeadHash := 0 }

/-- Default-FAIL write gate: ONLY deterministicHostRunner with green objective checks may set passes=true. -/
def recordAcceptance
    (ledger : AcceptanceLedger)
    (writer : PassWriter)
    (objectiveChecksGreen : Bool)
    (commitHash : Nat) : AcceptanceLedger :=
  match writer with
  | .agentSelfClaim => ledger
  | .deterministicHostRunner =>
      if objectiveChecksGreen then
        { passes := true, verifiedHeadHash := commitHash }
      else
        { passes := false, verifiedHeadHash := commitHash }

/-- Freshness Hash gate: stale verifiedHeadHash immediately invalidates a prior pass. -/
def isEffectivelyPassed (ledger : AcceptanceLedger) (currentHeadHash : Nat) : Bool :=
  ledger.passes && decide (ledger.verifiedHeadHash = currentHeadHash)

theorem agent_self_claim_never_flips_passes
    (objectiveChecksGreen : Bool) (commitHash : Nat) :
    (recordAcceptance initialAcceptanceLedger .agentSelfClaim objectiveChecksGreen commitHash).passes = false := by
  rfl

theorem stale_freshness_hash_invalidates_pass
    (ledger : AcceptanceLedger) (currentHeadHash : Nat)
    (hStale : ledger.verifiedHeadHash ≠ currentHeadHash) :
    isEffectivelyPassed ledger currentHeadHash = false := by
  simp [isEffectivelyPassed, hStale]

theorem fresh_host_pass_is_effective
    (ledger : AcceptanceLedger) (commitHash : Nat) :
    isEffectivelyPassed (recordAcceptance ledger .deterministicHostRunner true commitHash) commitHash = true := by
  simp [recordAcceptance, isEffectivelyPassed]

/-- 3-Strike Fingerprint Circuit Breaker & Negative Knowledge Ledger. -/
structure ToolFingerprint where
  toolId : Nat
  canonicalArgsHash : Nat
  deriving DecidableEq, Repr

structure HarnessRuntimeState where
  contextTokensUsed : Nat
  sessionMinutesElapsed : Nat
  lastFailedFingerprint : Option ToolFingerprint
  consecutiveSameFailures : Nat
  breakerTripped : Bool
  negativeKnowledge : List ToolFingerprint
  deriving DecidableEq, Repr

def recordToolFailure (st : HarnessRuntimeState) (fp : ToolFingerprint) : HarnessRuntimeState :=
  let nextStrikes :=
    if st.lastFailedFingerprint = some fp then
      st.consecutiveSameFailures + 1
    else
      1
  let nextTripped := st.breakerTripped || decide (threeStrikeLimit ≤ nextStrikes)
  let nextNeg := if fp ∈ st.negativeKnowledge then st.negativeKnowledge else fp :: st.negativeKnowledge
  { st with
    lastFailedFingerprint := some fp,
    consecutiveSameFailures := nextStrikes,
    breakerTripped := nextTripped,
    negativeKnowledge := nextNeg }

def canInvokeTool (st : HarnessRuntimeState) (fp : ToolFingerprint) : Bool :=
  (!st.breakerTripped) && !(decide (fp ∈ st.negativeKnowledge))

/-- Clean-session handoff: destroys conversation context, preserves negative knowledge ledger. -/
def handoffToCleanSession (st : HarnessRuntimeState) : HarnessRuntimeState :=
  { st with
    contextTokensUsed := 0,
    sessionMinutesElapsed := 0 }

def requiresCleanSessionHandoff (st : HarnessRuntimeState) : Bool :=
  decide (maxSessionMinutes < st.sessionMinutesElapsed)

theorem three_strike_fingerprint_trips_breaker
    (st : HarnessRuntimeState) (fp : ToolFingerprint)
    (hPrev : st.lastFailedFingerprint = some fp)
    (hTwo : st.consecutiveSameFailures = 2) :
    (recordToolFailure st fp).breakerTripped = true ∧
    canInvokeTool (recordToolFailure st fp) fp = false := by
  simp [recordToolFailure, canInvokeTool, threeStrikeLimit, hPrev, hTwo]

theorem negative_knowledge_survives_session_reset
    (st : HarnessRuntimeState) (fp : ToolFingerprint)
    (hMem : fp ∈ st.negativeKnowledge) :
    (handoffToCleanSession st).contextTokensUsed = 0 ∧
    fp ∈ (handoffToCleanSession st).negativeKnowledge ∧
    canInvokeTool (handoffToCleanSession st) fp = false := by
  simp [handoffToCleanSession, canInvokeTool, hMem]

theorem horizon_exceeded_forces_clean_handoff
    (st : HarnessRuntimeState) (hOver : maxSessionMinutes < st.sessionMinutesElapsed) :
    requiresCleanSessionHandoff st = true := by
  simp [requiresCleanSessionHandoff]
  omega

/-- Forum Iron Law: one-way audit event sink only; never an inter-agent coordination channel. -/
inductive ForumAccess where
  | oneWayAuditSink
  | agentReadForCoordination
  | agentFreeChatReply
  deriving DecidableEq, Repr

def forumAccessAllowed (mode : ForumAccess) : Bool :=
  match mode with
  | .oneWayAuditSink => true
  | .agentReadForCoordination => false
  | .agentFreeChatReply => false

theorem forum_coordination_forbidden :
    forumAccessAllowed .agentReadForCoordination = false ∧
    forumAccessAllowed .agentFreeChatReply = false := by
  exact ⟨rfl, rfl⟩

/-! ### Part C: Unified HR New-Role / New-Workflow Admission Gate -/

inductive HandoffChannel where
  | structuredArtifactGate
  | freeNaturalLanguageChat
  | sharedForumBoard
  deriving DecidableEq, Repr

inductive ProposalKind where
  | newRole
  | newWorkflow
  deriving DecidableEq, Repr

structure HrProposal where
  kind : ProposalKind
  existingNearestRole : RoleBoundary
  proposedRole : RoleBoundary
  handoffChannel : HandoffChannel
  defaultFailHostGate : Bool
  freshnessHashBound : Bool
  threeStrikeBreaker : Bool
  negativeKnowledgeLedger : Bool
  declaredSessionHorizonMinutes : Nat
  auditorReadOnly : Bool
  auditorAllowsAbstain : Bool
  forumMode : ForumAccess
  deriving DecidableEq, Repr

inductive HrGateDecision where
  | admit
  | rejectMergeAsDynamicSkill
  | rejectToolMountExceeds15
  | rejectFreeChatOrForumForbidden
  | rejectMissingMandatoryHarness
  | rejectSoDOrAbstainViolation
  deriving DecidableEq, Repr

def evaluateHrProposal (p : HrProposal) : HrGateDecision :=
  if p.kind = .newRole && classifyRoleSplit p.existingNearestRole p.proposedRole = .mergeAsSkill then
    .rejectMergeAsDynamicSkill
  else if !toolMountAllowed p.proposedRole then
    .rejectToolMountExceeds15
  else if p.handoffChannel ≠ .structuredArtifactGate || !forumAccessAllowed p.forumMode then
    .rejectFreeChatOrForumForbidden
  else if !(p.defaultFailHostGate
            && p.freshnessHashBound
            && p.threeStrikeBreaker
            && p.negativeKnowledgeLedger
            && decide (p.declaredSessionHorizonMinutes ≤ maxSessionMinutes)) then
    .rejectMissingMandatoryHarness
  else if !(p.auditorReadOnly && p.auditorAllowsAbstain) then
    .rejectSoDOrAbstainViolation
  else
    .admit

theorem same_domain_proposal_redirected_to_dynamic_skill
    (p : HrProposal)
    (hNew : p.kind = .newRole)
    (hDom : p.existingNearestRole.securityDomain = p.proposedRole.securityDomain)
    (hTools : p.proposedRole.toolSetDisjoint = false)
    (hAudit : p.proposedRole.requiresZeroHistoryAudit = false)
    (hTier : p.proposedRole.modelTierDistinct = false) :
    evaluateHrProposal p = .rejectMergeAsDynamicSkill := by
  have hMerge : classifyRoleSplit p.existingNearestRole p.proposedRole = .mergeAsSkill :=
    same_domain_overlap_must_merge_as_skill p.existingNearestRole p.proposedRole hDom hTools hAudit hTier
  simp [evaluateHrProposal, hNew, hMerge]

theorem free_chat_or_forum_handoff_always_rejected
    (p : HrProposal)
    (hBad : p.handoffChannel ≠ .structuredArtifactGate ∨ forumAccessAllowed p.forumMode = false) :
    evaluateHrProposal p ≠ .admit := by
  unfold evaluateHrProposal
  split
  · decide
  · split
    · decide
    · rcases hBad with hCh | hFor
      · simp [hCh]
      · simp [hFor]

theorem hr_admitted_implies_full_compliance
    (p : HrProposal)
    (hAdmit : evaluateHrProposal p = .admit) :
    (p.kind = .newRole → classifyRoleSplit p.existingNearestRole p.proposedRole = .separateStagedAgent) ∧
    p.proposedRole.mountedToolCount ≤ maxToolsPerMount ∧
    p.handoffChannel = .structuredArtifactGate ∧
    p.forumMode = .oneWayAuditSink ∧
    p.defaultFailHostGate = true ∧
    p.freshnessHashBound = true ∧
    p.threeStrikeBreaker = true ∧
    p.negativeKnowledgeLedger = true ∧
    p.declaredSessionHorizonMinutes ≤ maxSessionMinutes ∧
    p.auditorReadOnly = true ∧
    p.auditorAllowsAbstain = true := by
  unfold evaluateHrProposal at hAdmit
  split at hAdmit
  · cases hAdmit
  · rename_i hNotMerge
    split at hAdmit
    · cases hAdmit
    · rename_i hToolsOk
      split at hAdmit
      · cases hAdmit
      · rename_i hChanOk
        split at hAdmit
        · cases hAdmit
        · rename_i hHarnessOk
          split at hAdmit
          · cases hAdmit
          · rename_i hAuditOk
            have hToolLe : p.proposedRole.mountedToolCount ≤ maxToolsPerMount := by
              simp [toolMountAllowed] at hToolsOk
              exact hToolsOk
            have hChEq : p.handoffChannel = .structuredArtifactGate := by
              cases hC : p.handoffChannel with
              | structuredArtifactGate => rfl
              | freeNaturalLanguageChat => simp [hC] at hChanOk
              | sharedForumBoard => simp [hC] at hChanOk
            have hForumEq : p.forumMode = .oneWayAuditSink := by
              cases hF : p.forumMode with
              | oneWayAuditSink => rfl
              | agentReadForCoordination => simp [hF, forumAccessAllowed] at hChanOk
              | agentFreeChatReply => simp [hF, forumAccessAllowed] at hChanOk
            have hSplit : p.kind = .newRole →
                classifyRoleSplit p.existingNearestRole p.proposedRole = .separateStagedAgent := by
              intro hNew
              unfold classifyRoleSplit at hNotMerge ⊢
              split at hNotMerge
              · split
                · rfl
                · contradiction
              · simp [hNew] at hNotMerge
            simp at hHarnessOk hAuditOk
            rcases hHarnessOk with ⟨⟨⟨⟨hDF, hFH⟩, h3S⟩, hNK⟩, hHor⟩
            rcases hAuditOk with ⟨hRO, hAbs⟩
            exact ⟨hSplit, hToolLe, hChEq, hForumEq, hDF, hFH, h3S, hNK, hHor, hRO, hAbs⟩

#print axioms same_domain_overlap_must_merge_as_skill
#print axioms physical_domain_separation_justifies_staged_agent
#print axioms zero_history_audit_justifies_staged_agent
#print axioms tool_budget_exceeds_ceiling_rejected
#print axioms concurrent_mutable_write_without_isolation_forbidden
#print axioms agent_self_claim_never_flips_passes
#print axioms stale_freshness_hash_invalidates_pass
#print axioms fresh_host_pass_is_effective
#print axioms three_strike_fingerprint_trips_breaker
#print axioms negative_knowledge_survives_session_reset
#print axioms horizon_exceeded_forces_clean_handoff
#print axioms forum_coordination_forbidden
#print axioms same_domain_proposal_redirected_to_dynamic_skill
#print axioms free_chat_or_forum_handoff_always_rejected
#print axioms hr_admitted_implies_full_compliance

end AgentArchitectureBoundaryAndHrGate
