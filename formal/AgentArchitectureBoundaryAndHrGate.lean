namespace AgentArchitectureBoundaryAndHrGate

set_option maxHeartbeats 1000000

/-!
Formal Mathematical Model & Proofs (v2.0 — Post-Adversarial Review Hardened):
Unattended Multi-Stage AI Agent Architecture Boundaries & HR Admission Gate.

Zero Mathlib, dual-compatible with Lean 4.19.0 and Lean 4.37.1 (`-DwarningAsError=true`).

All P0/P1 findings from independent adversarial review closed in v2.0:
  - P0-1: Non-forgeable `HostRunnerReceipt` (`issuedByHostRunner = true`) required in `HrProposal`;
          agent self-claims / forged receipts can never satisfy `verifyHostReceipt`.
  - P0-2: Unified 3-tier split taxonomy (`mergeAsSkill` / `separateStagedAgent` /
          `parallelSubAgentWhitelist`) with post-merge host tool budget (`<= 15`) for
          `mergeAsSkill` and exemption from `physicalIsolationReason` (no Schema deadlock).
  - P0-3: Meta-workflow self-upgrade bootstrap gate (`reviewedByBaseVersion ∧ humanBreakGlassDualSign`)
          + monotone version check (`baseVersion < targetVersion`) + explicit rollback terminal.
  - P0-5a: `maxParallelSubAgents <= 5` enforced directly inside `evaluateHrProposal`.
  - P0-5b: Anti-parameter-perturbation 3-Strike breaker (`(toolId, errorSignature)` +
           session total failure ceiling `maxSessionFailures := 10`).
  - P0-5c: Anti-split-arbitrage rule: soft splits (`toolSetDisjoint` / `modelTierDistinct`
           within the same `securityDomain`) require `antiArbitrageJustificationVerified = true`.
-/

/-! ### Part A: Hardened Three-Tier Split Law & Anti-Arbitrage Gate -/

def maxToolsPerMount : Nat := 15
def maxSessionMinutes : Nat := 60
def maxParallelSubAgents : Nat := 5
def threeStrikeLimit : Nat := 3
def maxSessionFailures : Nat := 10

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
  antiArbitrageJustificationVerified : Bool
  mountedToolCount : Nat
  postMergeHostToolCount : Nat
  deriving DecidableEq, Repr

/-- Hard physical isolation (different security domain or zero-history SoD auditor). -/
def hasHardPhysicalBoundary (existing proposed : RoleBoundary) : Bool :=
  decide (existing.securityDomain ≠ proposed.securityDomain) || proposed.requiresZeroHistoryAudit

/-- Soft boundary (disjoint tools or distinct model tier) requires verified anti-arbitrage review. -/
def hasVerifiedSoftBoundary (proposed : RoleBoundary) : Bool :=
  (proposed.toolSetDisjoint || proposed.modelTierDistinct) && proposed.antiArbitrageJustificationVerified

/-- Hardened role-split classifier preventing same-domain soft-split arbitrage. -/
def classifyRoleSplit (existing proposed : RoleBoundary) : SplitTier :=
  if hasHardPhysicalBoundary existing proposed || hasVerifiedSoftBoundary proposed then
    .separateStagedAgent
  else
    .mergeAsSkill

def toolMountAllowed (b : RoleBoundary) : Bool :=
  decide (b.mountedToolCount ≤ maxToolsPerMount)

def postMergeToolBudgetAllowed (b : RoleBoundary) : Bool :=
  decide (b.postMergeHostToolCount ≤ maxToolsPerMount)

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
  simp [classifyRoleSplit, hasHardPhysicalBoundary, hasVerifiedSoftBoundary, hDom, hTools, hAudit, hTier]

theorem same_domain_soft_split_without_justification_rejected
    (existing proposed : RoleBoundary)
    (hDom : existing.securityDomain = proposed.securityDomain)
    (hAudit : proposed.requiresZeroHistoryAudit = false)
    (hNoJust : proposed.antiArbitrageJustificationVerified = false) :
    classifyRoleSplit existing proposed = .mergeAsSkill := by
  simp [classifyRoleSplit, hasHardPhysicalBoundary, hasVerifiedSoftBoundary, hDom, hAudit, hNoJust]

theorem physical_domain_separation_justifies_staged_agent
    (existing proposed : RoleBoundary)
    (hDiff : existing.securityDomain ≠ proposed.securityDomain) :
    classifyRoleSplit existing proposed = .separateStagedAgent := by
  simp [classifyRoleSplit, hasHardPhysicalBoundary, hDiff]

theorem zero_history_audit_justifies_staged_agent
    (existing proposed : RoleBoundary)
    (hAudit : proposed.requiresZeroHistoryAudit = true) :
    classifyRoleSplit existing proposed = .separateStagedAgent := by
  simp [classifyRoleSplit, hasHardPhysicalBoundary, hAudit]

theorem tool_budget_exceeds_ceiling_rejected
    (b : RoleBoundary) (hOver : maxToolsPerMount < b.mountedToolCount) :
    toolMountAllowed b = false := by
  simp [toolMountAllowed]
  omega

theorem post_merge_host_tool_budget_exceeds_ceiling_rejected
    (b : RoleBoundary) (hOver : maxToolsPerMount < b.postMergeHostToolCount) :
    postMergeToolBudgetAllowed b = false := by
  simp [postMergeToolBudgetAllowed]
  omega

theorem concurrent_mutable_write_without_isolation_forbidden
    (s : ParallelSubAgentSpec)
    (hOverlap : s.writesOverlappingMutableState = true)
    (hNoIso : s.hasWorktreeAndGateIsolation = false) :
    allowParallelSubAgent s = false := by
  simp [allowParallelSubAgent, hOverlap, hNoIso]

theorem parallel_fanout_over_5_forbidden
    (s : ParallelSubAgentSpec) (hOver : maxParallelSubAgents < s.concurrency) :
    allowParallelSubAgent s = false := by
  have hFalse : decide (s.concurrency ≤ maxParallelSubAgents) = false := by
    simp; omega
  simp [allowParallelSubAgent, hFalse]

/-! ### Part B: Host Runner Receipt, Default-FAIL, Anti-Perturbation 3-Strike & Forum Iron Law -/

structure HostRunnerReceipt where
  receiptId : Nat
  verifiedHeadHash : Nat
  objectiveChecksGreen : Bool
  issuedByHostRunner : Bool
  deriving DecidableEq, Repr

/-- Non-forgeable host receipt verification: rejects agent self-claims or stale head hashes. -/
def verifyHostReceipt (r : HostRunnerReceipt) (currentHeadHash : Nat) : Bool :=
  r.issuedByHostRunner && r.objectiveChecksGreen && decide (r.verifiedHeadHash = currentHeadHash)

theorem agent_forged_receipt_always_rejected
    (r : HostRunnerReceipt) (currentHeadHash : Nat)
    (hNotHost : r.issuedByHostRunner = false) :
    verifyHostReceipt r currentHeadHash = false := by
  simp [verifyHostReceipt, hNotHost]

theorem stale_freshness_hash_invalidates_receipt
    (r : HostRunnerReceipt) (currentHeadHash : Nat)
    (hStale : r.verifiedHeadHash ≠ currentHeadHash) :
    verifyHostReceipt r currentHeadHash = false := by
  simp [verifyHostReceipt, hStale]

theorem fresh_host_receipt_passes
    (r : HostRunnerReceipt) (currentHeadHash : Nat)
    (hHost : r.issuedByHostRunner = true)
    (hGreen : r.objectiveChecksGreen = true)
    (hFresh : r.verifiedHeadHash = currentHeadHash) :
    verifyHostReceipt r currentHeadHash = true := by
  simp [verifyHostReceipt, hHost, hGreen, hFresh]

/-- Anti-parameter-perturbation 3-Strike Circuit Breaker & Negative Knowledge Ledger. -/
structure ToolFailureEvent where
  toolId : Nat
  canonicalArgsHash : Nat
  errorSignature : Nat
  deriving DecidableEq, Repr

structure HarnessRuntimeState where
  contextTokensUsed : Nat
  sessionMinutesElapsed : Nat
  lastToolError : Option (Nat × Nat)
  consecutiveSameToolError : Nat
  totalSessionFailures : Nat
  breakerTripped : Bool
  negativeKnowledge : List (Nat × Nat)
  deriving DecidableEq, Repr

/-- Tracks `(toolId, errorSignature)` so perturbing non-semantic args cannot evade 3-Strike,
    and also enforces a hard session-wide failure ceiling (`maxSessionFailures`). -/
def recordToolFailure (st : HarnessRuntimeState) (ev : ToolFailureEvent) : HarnessRuntimeState :=
  let key := (ev.toolId, ev.errorSignature)
  let nextStrikes :=
    if st.lastToolError = some key then
      st.consecutiveSameToolError + 1
    else
      1
  let nextTotal := st.totalSessionFailures + 1
  let nextTripped :=
    st.breakerTripped
      || decide (threeStrikeLimit ≤ nextStrikes)
      || decide (maxSessionFailures ≤ nextTotal)
  let nextNeg := if key ∈ st.negativeKnowledge then st.negativeKnowledge else key :: st.negativeKnowledge
  { st with
    lastToolError := some key,
    consecutiveSameToolError := nextStrikes,
    totalSessionFailures := nextTotal,
    breakerTripped := nextTripped,
    negativeKnowledge := nextNeg }

def canInvokeToolErrorClass (st : HarnessRuntimeState) (toolId errorSignature : Nat) : Bool :=
  (!st.breakerTripped) && !(decide ((toolId, errorSignature) ∈ st.negativeKnowledge))

def handoffToCleanSession (st : HarnessRuntimeState) : HarnessRuntimeState :=
  { st with
    contextTokensUsed := 0,
    sessionMinutesElapsed := 0 }

def requiresCleanSessionHandoff (st : HarnessRuntimeState) : Bool :=
  decide (maxSessionMinutes < st.sessionMinutesElapsed)

theorem perturbed_args_same_tool_error_still_trips_breaker
    (st : HarnessRuntimeState) (ev : ToolFailureEvent)
    (hPrev : st.lastToolError = some (ev.toolId, ev.errorSignature))
    (hTwo : st.consecutiveSameToolError = 2) :
    (recordToolFailure st ev).breakerTripped = true ∧
    canInvokeToolErrorClass (recordToolFailure st ev) ev.toolId ev.errorSignature = false := by
  simp [recordToolFailure, canInvokeToolErrorClass, threeStrikeLimit, hPrev, hTwo]

theorem session_failure_budget_exhausted_trips_breaker
    (st : HarnessRuntimeState) (ev : ToolFailureEvent)
    (hNine : maxSessionFailures ≤ st.totalSessionFailures + 1) :
    (recordToolFailure st ev).breakerTripped = true := by
  have hDec : decide (maxSessionFailures ≤ st.totalSessionFailures + 1) = true := by
    simp [hNine]
  simp [recordToolFailure, hDec]

theorem negative_knowledge_survives_session_reset
    (st : HarnessRuntimeState) (toolId errorSig : Nat)
    (hMem : (toolId, errorSig) ∈ st.negativeKnowledge) :
    (handoffToCleanSession st).contextTokensUsed = 0 ∧
    (toolId, errorSig) ∈ (handoffToCleanSession st).negativeKnowledge ∧
    canInvokeToolErrorClass (handoffToCleanSession st) toolId errorSig = false := by
  simp [handoffToCleanSession, canInvokeToolErrorClass, hMem]

theorem horizon_exceeded_forces_clean_handoff
    (st : HarnessRuntimeState) (hOver : maxSessionMinutes < st.sessionMinutesElapsed) :
    requiresCleanSessionHandoff st = true := by
  simp [requiresCleanSessionHandoff]
  omega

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

/-! ### Part C: Hardened HR Admission & Meta-Workflow Upgrade Gate -/

inductive HandoffChannel where
  | structuredArtifactGate
  | freeNaturalLanguageChat
  | sharedForumBoard
  deriving DecidableEq, Repr

inductive ProposalKind where
  | newRole
  | newWorkflow
  | upgradeWorkflow
  deriving DecidableEq, Repr

structure MetaUpgradeSpec where
  baseVersion : Nat
  targetVersion : Nat
  targetsMetaWorkflow : Bool
  reviewedByBaseVersion : Bool
  hasHumanBreakGlassDualSign : Bool
  hasExplicitRollbackTerminal : Bool
  deriving DecidableEq, Repr

def metaUpgradeAllowed (m : MetaUpgradeSpec) : Bool :=
  let monotone := decide (m.baseVersion < m.targetVersion)
  let bootstrapSafe := (!m.targetsMetaWorkflow) || (m.reviewedByBaseVersion && m.hasHumanBreakGlassDualSign)
  monotone && bootstrapSafe && m.hasExplicitRollbackTerminal

structure HrProposal where
  kind : ProposalKind
  requestedTier : SplitTier
  existingNearestRole : RoleBoundary
  proposedRole : RoleBoundary
  parallelSpec : Option ParallelSubAgentSpec
  handoffChannel : HandoffChannel
  forumMode : ForumAccess
  hostReceipt : HostRunnerReceipt
  currentHeadHash : Nat
  threeStrikeBreaker : Bool
  negativeKnowledgeLedger : Bool
  declaredSessionHorizonMinutes : Nat
  auditorReadOnly : Bool
  auditorAllowsAbstain : Bool
  auditorDistinctPrincipal : Bool
  metaUpgrade : Option MetaUpgradeSpec
  deriving DecidableEq, Repr

inductive HrGateDecision where
  | admitNewStagedAgentOrWorkflow
  | admitMergeAsDynamicSkill
  | rejectMergeAsDynamicSkillRequired
  | rejectToolBudgetExceeds15
  | rejectParallelPolicyViolation
  | rejectFreeChatOrForumForbidden
  | rejectUnverifiedOrStaleHostReceipt
  | rejectMissingMandatoryHarness
  | rejectSoDOrAbstainViolation
  | rejectMetaUpgradePolicyViolation
  deriving DecidableEq, Repr

def parallelPolicyViolated (p : HrProposal) : Bool :=
  p.requestedTier = .parallelSubAgentWhitelist &&
    match p.parallelSpec with
    | none => true
    | some s => !allowParallelSubAgent s

def metaUpgradeViolated (p : HrProposal) : Bool :=
  p.kind = .upgradeWorkflow &&
    match p.metaUpgrade with
    | none => true
    | some m => !metaUpgradeAllowed m

def evaluateHrProposal (p : HrProposal) : HrGateDecision :=
  -- 1. If applicant explicitly converges as dynamic Skill: exempt physical isolation,
  --    enforce post-merge host tool budget <= 15 and valid host receipt.
  if p.kind = .newRole && p.requestedTier = .mergeAsSkill then
    if !postMergeToolBudgetAllowed p.proposedRole then
      .rejectToolBudgetExceeds15
    else if !verifyHostReceipt p.hostReceipt p.currentHeadHash then
      .rejectUnverifiedOrStaleHostReceipt
    else
      .admitMergeAsDynamicSkill
  -- 2. New entity role must pass hardened anti-arbitrage split check.
  else if p.kind = .newRole && p.requestedTier = .separateStagedAgent
       && classifyRoleSplit p.existingNearestRole p.proposedRole = .mergeAsSkill then
    .rejectMergeAsDynamicSkillRequired
  -- 3. Tool mount ceiling <= 15.
  else if !toolMountAllowed p.proposedRole then
    .rejectToolBudgetExceeds15
  -- 4. Parallel sub-agent whitelist + fanout <= 5 + write isolation (enforced whenever requested).
  else if parallelPolicyViolated p then
    .rejectParallelPolicyViolation
  -- 5. Structured artifact handoff + Forum read-only audit sink.
  else if p.handoffChannel ≠ .structuredArtifactGate || !forumAccessAllowed p.forumMode then
    .rejectFreeChatOrForumForbidden
  -- 6. Non-forgeable fresh host runner receipt (Default-FAIL + Freshness Hash).
  else if !verifyHostReceipt p.hostReceipt p.currentHeadHash then
    .rejectUnverifiedOrStaleHostReceipt
  -- 7. Mandatory harness guardrails + 60m session horizon.
  else if !(p.threeStrikeBreaker
            && p.negativeKnowledgeLedger
            && decide (p.declaredSessionHorizonMinutes ≤ maxSessionMinutes)) then
    .rejectMissingMandatoryHarness
  -- 8. Principal-level SoD + read-only auditor + explicit abstain.
  else if !(p.auditorReadOnly && p.auditorAllowsAbstain && p.auditorDistinctPrincipal) then
    .rejectSoDOrAbstainViolation
  -- 9. Workflow upgrade monotonicity + meta-workflow self-upgrade bootstrap & rollback.
  else if metaUpgradeViolated p then
    .rejectMetaUpgradePolicyViolation
  else
    .admitNewStagedAgentOrWorkflow

theorem merge_as_skill_admitted_without_physical_isolation_deadlock
    (p : HrProposal)
    (hNew : p.kind = .newRole)
    (hTier : p.requestedTier = .mergeAsSkill)
    (hBudget : p.proposedRole.postMergeHostToolCount ≤ maxToolsPerMount)
    (hHost : verifyHostReceipt p.hostReceipt p.currentHeadHash = true) :
    evaluateHrProposal p = .admitMergeAsDynamicSkill := by
  have hPost : postMergeToolBudgetAllowed p.proposedRole = true := by
    simp [postMergeToolBudgetAllowed, hBudget]
  simp [evaluateHrProposal, hNew, hTier, hPost, hHost]

theorem forged_or_stale_receipt_never_admitted
    (p : HrProposal)
    (hBadReceipt : verifyHostReceipt p.hostReceipt p.currentHeadHash = false) :
    evaluateHrProposal p ≠ .admitNewStagedAgentOrWorkflow ∧
    evaluateHrProposal p ≠ .admitMergeAsDynamicSkill := by
  unfold evaluateHrProposal
  split
  · split
    · exact ⟨by decide, by decide⟩
    · simp [hBadReceipt]
  · split
    · exact ⟨by decide, by decide⟩
    · split
      · exact ⟨by decide, by decide⟩
      · split
        · exact ⟨by decide, by decide⟩
        · split
          · exact ⟨by decide, by decide⟩
          · simp [hBadReceipt]

theorem meta_workflow_self_upgrade_requires_base_version_and_dual_sign
    (m : MetaUpgradeSpec)
    (hMeta : m.targetsMetaWorkflow = true)
    (hMissing : m.reviewedByBaseVersion = false ∨ m.hasHumanBreakGlassDualSign = false) :
    metaUpgradeAllowed m = false := by
  rcases hMissing with hB | hD
  · simp [metaUpgradeAllowed, hMeta, hB]
  · simp [metaUpgradeAllowed, hMeta, hD]

theorem non_monotone_upgrade_rejected
    (m : MetaUpgradeSpec) (hNotMono : m.targetVersion ≤ m.baseVersion) :
    metaUpgradeAllowed m = false := by
  have hFalse : decide (m.baseVersion < m.targetVersion) = false := by
    simp; omega
  simp [metaUpgradeAllowed, hFalse]

theorem hr_admitted_implies_full_hardened_compliance
    (p : HrProposal)
    (hAdmit : evaluateHrProposal p = .admitNewStagedAgentOrWorkflow) :
    p.proposedRole.mountedToolCount ≤ maxToolsPerMount ∧
    p.handoffChannel = .structuredArtifactGate ∧
    p.forumMode = .oneWayAuditSink ∧
    p.hostReceipt.issuedByHostRunner = true ∧
    p.hostReceipt.objectiveChecksGreen = true ∧
    p.hostReceipt.verifiedHeadHash = p.currentHeadHash ∧
    p.threeStrikeBreaker = true ∧
    p.negativeKnowledgeLedger = true ∧
    p.declaredSessionHorizonMinutes ≤ maxSessionMinutes ∧
    p.auditorReadOnly = true ∧
    p.auditorAllowsAbstain = true ∧
    p.auditorDistinctPrincipal = true := by
  unfold evaluateHrProposal at hAdmit
  split at hAdmit
  · split at hAdmit
    · cases hAdmit
    · split at hAdmit <;> cases hAdmit
  · split at hAdmit
    · cases hAdmit
    · split at hAdmit
      · cases hAdmit
      · rename_i hToolsOk
        split at hAdmit
        · cases hAdmit
        · split at hAdmit
          · cases hAdmit
          · rename_i hChanOk
            split at hAdmit
            · cases hAdmit
            · rename_i hRecOk
              split at hAdmit
              · cases hAdmit
              · rename_i hHarnessOk
                split at hAdmit
                · cases hAdmit
                · rename_i hAuditOk
                  split at hAdmit
                  · cases hAdmit
                  · have hToolLe : p.proposedRole.mountedToolCount ≤ maxToolsPerMount := by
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
                    simp [verifyHostReceipt] at hRecOk
                    rcases hRecOk with ⟨⟨hHost, hGreen⟩, hFresh⟩
                    simp at hHarnessOk hAuditOk
                    rcases hHarnessOk with ⟨⟨h3S, hNK⟩, hHor⟩
                    rcases hAuditOk with ⟨⟨hRO, hAbs⟩, hDist⟩
                    exact ⟨hToolLe, hChEq, hForumEq, hHost, hGreen, hFresh, h3S, hNK, hHor, hRO, hAbs, hDist⟩

#print axioms same_domain_overlap_must_merge_as_skill
#print axioms same_domain_soft_split_without_justification_rejected
#print axioms physical_domain_separation_justifies_staged_agent
#print axioms zero_history_audit_justifies_staged_agent
#print axioms tool_budget_exceeds_ceiling_rejected
#print axioms post_merge_host_tool_budget_exceeds_ceiling_rejected
#print axioms concurrent_mutable_write_without_isolation_forbidden
#print axioms parallel_fanout_over_5_forbidden
#print axioms agent_forged_receipt_always_rejected
#print axioms stale_freshness_hash_invalidates_receipt
#print axioms fresh_host_receipt_passes
#print axioms perturbed_args_same_tool_error_still_trips_breaker
#print axioms session_failure_budget_exhausted_trips_breaker
#print axioms negative_knowledge_survives_session_reset
#print axioms horizon_exceeded_forces_clean_handoff
#print axioms forum_coordination_forbidden
#print axioms merge_as_skill_admitted_without_physical_isolation_deadlock
#print axioms forged_or_stale_receipt_never_admitted
#print axioms meta_workflow_self_upgrade_requires_base_version_and_dual_sign
#print axioms non_monotone_upgrade_rejected
#print axioms hr_admitted_implies_full_hardened_compliance

end AgentArchitectureBoundaryAndHrGate
