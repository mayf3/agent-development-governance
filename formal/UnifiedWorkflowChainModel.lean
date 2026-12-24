namespace UnifiedWorkflowChainModel

-- The exhaustive decide/omega proofs in this model exceed the default
-- 200k heartbeat budget when elaborated as one file (cumulative across
-- the 18-theorem chain); 1M gives headroom without weakening any proof.
set_option maxHeartbeats 1000000

/-!
Unified End-to-End Workflow Platform Model (v5.1 — Post-Adversarial Review Hardened).

First-principles mathematical model covering the ENTIRE workflow platform with ZERO patchwork,
ZERO English keyword guessing, ZERO silent event swallowing, and ZERO conflicting rules:

  Part A: Stage 0–3 Foundations, Diamond Capability Lattice & Patchwork Contradiction Proof
  Part B: Complete 8-Stage Single-Instance State Machine + Stale-Epoch CAS Fencing (`stepFenced`)
  Part C: Machine-Checked Well-Founded 8-Tuple Lexicographic Lyapunov Function (`wf_lex8Lt` +
          `no_infinite_workflow_chain`) & Inductive Invariant (`exec_actor_inv_preserved`)
  Part D: Complete Single-Instance Progress, Isolation, Authz & CAS-Race Theorems
  Part E: Cross-Instance Dependency DAG (Acyclicity, Zero Mutual Deadlock & Guarded `stepParentOnChildDone`)
  Part F: Shared-Fault Incident Aggregation & Domain-Indexed Cockpit Registry (Cards <= 1 per FaultDomain)

All P0/P1 findings from independent adversarial review closed in v5.1:
  - P0-1: Guarded `humanUnblockResume` with `templateAdmissible` (`revoked_template_cannot_resume_from_human`).
  - P0-2: Guarded parent wake with `stepParentOnChildDone` (`incomplete_child_never_wakes_parent`).
  - P1-3: Added `.ingress, .templateRevokedMidFlight` + `progress_on_template_revoked`.
  - P1-5: Added `CockpitRegistry` + `cross_domain_fault_isolation`.
  - P2-6: Cleaned unused hypothesis in `timeout_vs_worker_race_fenced`.

Pure Lean 4 core (`Init` only, zero Mathlib, zero `sorry`, zero custom axioms).
-/

/-! ### Part A: Stage 0–3 Foundations & Proof of Patchwork Contradiction -/

inductive TemplateStatus where
  | draft
  | published
  | deprecated
  | revoked
  deriving DecidableEq, Repr

def templateAdmissible (s : TemplateStatus) (principalsAdmitted : Bool) : Bool :=
  match s, principalsAdmitted with
  | .published, true => true
  | _,          _    => false

inductive ActorKind where
  | workerAgent
  | domainOwnerAgent
  | privilegedService
  | humanOperator
  deriving DecidableEq, Repr

inductive NeededCapability where
  | generalWork
  | domainJudgment
  | controlledPrivilege
  | humanAuthority
  deriving DecidableEq, Repr

def actorHasCapability (a : ActorKind) (need : NeededCapability) : Bool :=
  match a, need with
  | _,                  .generalWork         => true
  | .domainOwnerAgent,  .domainJudgment      => true
  | .humanOperator,     .domainJudgment      => true
  | .privilegedService, .controlledPrivilege => true
  | .humanOperator,     .controlledPrivilege => true
  | .humanOperator,     .humanAuthority      => true
  | _,                  _                    => false

def latticeSlack : ActorKind → Nat
  | .humanOperator     => 0
  | .domainOwnerAgent  => 1
  | .privilegedService => 1
  | .workerAgent       => 2

theorem patchwork_contradiction
    (routed : ActorKind)
    (hNoHuman : routed ≠ .humanOperator)
    (hNoPriv : routed ≠ .privilegedService)
    (hProgress : actorHasCapability routed .controlledPrivilege = true) :
    False := by
  cases routed <;> simp [actorHasCapability] at hProgress hNoHuman hNoPriv

theorem lattice_orthogonality :
    actorHasCapability .privilegedService .domainJudgment = false ∧
    actorHasCapability .domainOwnerAgent .controlledPrivilege = false := by
  decide

/-! ### Part B: Full 8-Stage Single-Instance State Machine + Stale-Epoch CAS Fencing -/

inductive Phase where
  | ingress
  | waitingDependency
  | executing
  | waitingHuman
  | completed
  | cancelled
  deriving DecidableEq, Repr

structure WorkflowState where
  templateStatus : TemplateStatus
  principalsAdmitted : Bool
  phase : Phase
  currentActor : ActorKind
  stepNeed : NeededCapability
  nodesRemaining : Nat
  qaReturnsLeft : Nat
  retriesLeft : Nat
  depWaitsLeft : Nat
  humanInterventionsLeft : Nat
  wakeEpoch : Nat
  activationPending : Bool
  outboxPending : Bool
  deriving DecidableEq, Repr

inductive ChainEvent where
  | admitSuccess
  | ingressTimeout5m
  | nodeSucceeded (nextNeed : NeededCapability)
  | qaRejectReturn (backNodes : Nat)
  | waitOnDependency
  | dependencyResolved
  | dependencyFailedOrTimeout
  | retryableFailure
  | activeBlocked (need : NeededCapability)
  | silentTimeout60m
  | templateRevokedMidFlight
  | humanUnblockResume (resumeNeed : NeededCapability)
  | humanComplete
  | humanCancel
  | archiveFlush
  deriving DecidableEq, Repr

inductive StepResult where
  | advanced (next : WorkflowState)
  | idempotentIgnore
  | rejected (reason : String)
  deriving DecidableEq, Repr

def escalateOnLattice (w : WorkflowState) (need : NeededCapability) : WorkflowState :=
  match w.currentActor, need with
  | .workerAgent, .domainJudgment =>
      { w with phase := .executing, currentActor := .domainOwnerAgent,
               stepNeed := .domainJudgment, retriesLeft := 1,
               wakeEpoch := w.wakeEpoch + 1, activationPending := true }
  | .workerAgent, .controlledPrivilege =>
      { w with phase := .executing, currentActor := .privilegedService,
               stepNeed := .controlledPrivilege, retriesLeft := 1,
               wakeEpoch := w.wakeEpoch + 1, activationPending := true }
  | .workerAgent, .generalWork =>
      { w with phase := .executing, currentActor := .domainOwnerAgent,
               stepNeed := .domainJudgment, retriesLeft := 1,
               wakeEpoch := w.wakeEpoch + 1, activationPending := true }
  | _, _ =>
      { w with phase := .waitingHuman, currentActor := .humanOperator,
               stepNeed := .humanAuthority, retriesLeft := 0,
               wakeEpoch := w.wakeEpoch + 1, activationPending := true }

def actorForNeed : NeededCapability → ActorKind
  | .generalWork         => .workerAgent
  | .domainJudgment      => .domainOwnerAgent
  | .controlledPrivilege => .privilegedService
  | .humanAuthority      => .humanOperator

def stepCore (w : WorkflowState) (ev : ChainEvent) : StepResult :=
  match w.phase, ev with
  -- Stage 0 & 1: Admission & Ingress
  | .ingress, .admitSuccess =>
      if templateAdmissible w.templateStatus w.principalsAdmitted = false then
        .rejected "admission_rejected: template_or_principal_invalid"
      else
        match w.stepNeed with
        | .humanAuthority =>
            .advanced { w with phase := .waitingHuman, currentActor := .humanOperator,
                               retriesLeft := 0, wakeEpoch := w.wakeEpoch + 1,
                               activationPending := true }
        | need =>
            .advanced { w with phase := .executing, currentActor := actorForNeed need,
                               retriesLeft := 1, wakeEpoch := w.wakeEpoch + 1,
                               activationPending := true }
  | .ingress, .ingressTimeout5m =>
      .advanced { w with phase := .waitingHuman, currentActor := .humanOperator,
                         stepNeed := .humanAuthority, retriesLeft := 0,
                         wakeEpoch := w.wakeEpoch + 1, activationPending := true }
  | .ingress, .templateRevokedMidFlight =>
      .advanced { w with templateStatus := .revoked, principalsAdmitted := false,
                         phase := .cancelled, retriesLeft := 0,
                         activationPending := false, outboxPending := true }

  -- Cross-instance dependency resolution / failure
  | .waitingDependency, .dependencyResolved =>
      match w.stepNeed with
      | .humanAuthority =>
          .advanced { w with phase := .waitingHuman, currentActor := .humanOperator,
                             retriesLeft := 0, wakeEpoch := w.wakeEpoch + 1,
                             activationPending := true }
      | need =>
          .advanced { w with phase := .executing, currentActor := actorForNeed need,
                             retriesLeft := 1, wakeEpoch := w.wakeEpoch + 1,
                             activationPending := true }
  | .waitingDependency, .dependencyFailedOrTimeout =>
      .advanced { w with phase := .waitingHuman, currentActor := .humanOperator,
                         stepNeed := .humanAuthority, retriesLeft := 0,
                         wakeEpoch := w.wakeEpoch + 1, activationPending := true }
  | .waitingDependency, .templateRevokedMidFlight =>
      .advanced { w with templateStatus := .revoked, principalsAdmitted := false,
                         phase := .waitingHuman, currentActor := .humanOperator,
                         stepNeed := .humanAuthority, retriesLeft := 0,
                         wakeEpoch := w.wakeEpoch + 1, activationPending := true }

  -- Stage 3 & 4: Authorized Execution, Heterogeneous Multi-Node Progression & QA RETURN
  | .executing, .nodeSucceeded nextNeed =>
      if actorHasCapability w.currentActor w.stepNeed = false then
        .rejected "authz_violation: actor lacks required capability"
      else if w.nodesRemaining = 0 then
        .advanced { w with phase := .completed, retriesLeft := 0,
                           activationPending := false, outboxPending := true }
      else
        match nextNeed with
        | .humanAuthority =>
            .advanced { w with phase := .waitingHuman,
                               nodesRemaining := w.nodesRemaining - 1,
                               currentActor := .humanOperator,
                               stepNeed := .humanAuthority,
                               retriesLeft := 0,
                               wakeEpoch := w.wakeEpoch + 1,
                               activationPending := true }
        | need =>
            .advanced { w with nodesRemaining := w.nodesRemaining - 1,
                               currentActor := actorForNeed need,
                               stepNeed := need,
                               retriesLeft := 1,
                               wakeEpoch := w.wakeEpoch + 1,
                               activationPending := true }
  | .executing, .qaRejectReturn backNodes =>
      if 0 < w.qaReturnsLeft then
        .advanced { w with qaReturnsLeft := w.qaReturnsLeft - 1,
                           nodesRemaining := w.nodesRemaining + backNodes,
                           currentActor := .workerAgent,
                           stepNeed := .generalWork,
                           retriesLeft := 1,
                           wakeEpoch := w.wakeEpoch + 1,
                           activationPending := true }
      else
        .advanced { w with phase := .waitingHuman, currentActor := .humanOperator,
                           stepNeed := .humanAuthority, retriesLeft := 0,
                           wakeEpoch := w.wakeEpoch + 1, activationPending := true }
  | .executing, .waitOnDependency =>
      if 0 < w.depWaitsLeft then
        .advanced { w with phase := .waitingDependency,
                           depWaitsLeft := w.depWaitsLeft - 1,
                           wakeEpoch := w.wakeEpoch + 1,
                           activationPending := false }
      else
        .advanced { w with phase := .waitingHuman, currentActor := .humanOperator,
                           stepNeed := .humanAuthority, retriesLeft := 0,
                           wakeEpoch := w.wakeEpoch + 1, activationPending := true }

  -- Stage 5: Transient Retry, Active Assistance, 1-Hour Hard Fallback & Mid-Flight Revocation
  | .executing, .retryableFailure =>
      if 0 < w.retriesLeft then
        .advanced { w with retriesLeft := w.retriesLeft - 1,
                           wakeEpoch := w.wakeEpoch + 1,
                           activationPending := true }
      else
        .advanced (escalateOnLattice w w.stepNeed)
  | .executing, .activeBlocked need =>
      .advanced (escalateOnLattice w need)
  | .executing, .silentTimeout60m =>
      .advanced (escalateOnLattice w .humanAuthority)
  | .executing, .templateRevokedMidFlight =>
      .advanced { w with templateStatus := .revoked, principalsAdmitted := false,
                         phase := .waitingHuman, currentActor := .humanOperator,
                         stepNeed := .humanAuthority, retriesLeft := 0,
                         wakeEpoch := w.wakeEpoch + 1, activationPending := true }

  -- Stage 6: Human Cockpit Intervention (P0-1: Guarded by `templateAdmissible`)
  | .waitingHuman, .humanUnblockResume resumeNeed =>
      if templateAdmissible w.templateStatus w.principalsAdmitted = false then
        .rejected "admission_rejected: template_or_principal_invalid"
      else if 0 < w.humanInterventionsLeft then
        match resumeNeed with
        | .humanAuthority =>
            .rejected "invalid_resume_need: use humanComplete or humanCancel for humanAuthority"
        | need =>
            .advanced { w with phase := .executing,
                               currentActor := actorForNeed need,
                               stepNeed := need,
                               qaReturnsLeft := 3,
                               retriesLeft := 1,
                               humanInterventionsLeft := w.humanInterventionsLeft - 1,
                               wakeEpoch := w.wakeEpoch + 1,
                               activationPending := true }
      else
        .rejected "human_intervention_budget_exhausted: must_complete_or_cancel"
  | .waitingHuman, .humanComplete =>
      .advanced { w with phase := .completed, retriesLeft := 0,
                         activationPending := false, outboxPending := true }
  | .waitingHuman, .humanCancel =>
      .advanced { w with phase := .cancelled, retriesLeft := 0,
                         activationPending := false, outboxPending := true }
  | .waitingHuman, .templateRevokedMidFlight =>
      .advanced { w with templateStatus := .revoked, principalsAdmitted := false,
                         phase := .cancelled, retriesLeft := 0,
                         activationPending := false, outboxPending := true }

  -- Stage 7: Terminal Absorption & Outbox/Forum Archive Flush
  | .completed, .archiveFlush =>
      if w.outboxPending = true then
        .advanced { w with outboxPending := false }
      else
        .idempotentIgnore
  | .cancelled, .archiveFlush =>
      if w.outboxPending = true then
        .advanced { w with outboxPending := false }
      else
        .idempotentIgnore
  | .completed, _ =>
      .idempotentIgnore
  | .cancelled, _ =>
      .idempotentIgnore

  | _, _ =>
      .rejected "invalid_phase_event_transition"

def requiresEpochFence : ChainEvent → Bool
  | .archiveFlush             => false
  | .templateRevokedMidFlight => false
  | _                         => true

def stepFenced (w : WorkflowState) (expectedEpoch : Nat) (ev : ChainEvent) : StepResult :=
  match w.phase with
  | .completed => stepCore w ev
  | .cancelled => stepCore w ev
  | _ =>
      if requiresEpochFence ev = true ∧ expectedEpoch ≠ w.wakeEpoch then
        .rejected "stale_epoch_fenced: concurrent state already advanced"
      else
        stepCore w ev

/-! ### Part C: Machine-Checked Well-Founded 8-Tuple Lexicographic Order & Termination Proof -/

def activeBand : Phase → Nat
  | .completed         => 0
  | .cancelled         => 0
  | .waitingHuman      => 1
  | .executing         => 2
  | .waitingDependency => 3
  | .ingress           => 4

def boolToNat : Bool → Nat
  | true  => 1
  | false => 0

def lexPair {α : Type} (r : α → α → Prop) (a b : Nat × α) : Prop :=
  a.1 < b.1 ∨ (a.1 = b.1 ∧ r a.2 b.2)

theorem wf_lexPair {α : Type} {r : α → α → Prop} (hr : WellFounded r) :
    WellFounded (lexPair r) := by
  refine ⟨fun ⟨n, x⟩ => ?_⟩
  induction n using Nat.strongRecOn generalizing x with
  | ind n ihN =>
    induction x using hr.induction with
    | h x ihX =>
      refine Acc.intro (n, x) ?_
      intro ⟨m, y⟩ hlt
      rcases hlt with h1 | ⟨hEq, h2⟩
      · exact ihN m h1 y
      · subst hEq
        exact ihX y h2

abbrev Rank8 := Nat × (Nat × (Nat × (Nat × (Nat × (Nat × (Nat × Nat))))))

def lex8Lt : Rank8 → Rank8 → Prop :=
  lexPair (lexPair (lexPair (lexPair (lexPair (lexPair (lexPair (· < ·)))))))

theorem wf_lex8Lt : WellFounded lex8Lt :=
  wf_lexPair (wf_lexPair (wf_lexPair (wf_lexPair (wf_lexPair (wf_lexPair (wf_lexPair Nat.lt_wfRel.wf))))))

theorem wf_no_infinite_descent {α : Type} {r : α → α → Prop} (hwf : WellFounded r)
    (f : Nat → α) (hdec : ∀ n, r (f (n + 1)) (f n)) : False := by
  have hAcc : ∀ a, Acc r a → ∀ n, f n = a → False := by
    intro a ha
    induction ha with
    | intro x _ ih =>
      intro n hEq
      have hStep : r (f (n + 1)) x := by rw [← hEq]; exact hdec n
      exact ih (f (n + 1)) hStep (n + 1) rfl
  exact hAcc (f 0) (hwf.apply (f 0)) 0 rfl

def phiFull (w : WorkflowState) : Rank8 :=
  ( w.humanInterventionsLeft,
    ( w.depWaitsLeft,
      ( activeBand w.phase,
        ( w.qaReturnsLeft,
          ( w.nodesRemaining,
            ( latticeSlack w.currentActor,
              ( w.retriesLeft,
                boolToNat w.outboxPending )))))))

theorem no_infinite_workflow_chain
    (trace : Nat → WorkflowState)
    (hstep : ∀ n, lex8Lt (phiFull (trace (n + 1))) (phiFull (trace n))) :
    False :=
  wf_no_infinite_descent wf_lex8Lt (fun n => phiFull (trace n)) hstep

theorem lex8_1 {a b : Rank8} (h : a.1 < b.1) : lex8Lt a b := Or.inl h
theorem lex8_2 {a b : Rank8} (h1 : a.1 = b.1) (h2 : a.2.1 < b.2.1) : lex8Lt a b :=
  Or.inr ⟨h1, Or.inl h2⟩
theorem lex8_3 {a b : Rank8} (h1 : a.1 = b.1) (h2 : a.2.1 = b.2.1) (h3 : a.2.2.1 < b.2.2.1) : lex8Lt a b :=
  Or.inr ⟨h1, Or.inr ⟨h2, Or.inl h3⟩⟩
theorem lex8_4 {a b : Rank8} (h1 : a.1 = b.1) (h2 : a.2.1 = b.2.1) (h3 : a.2.2.1 = b.2.2.1)
    (h4 : a.2.2.2.1 < b.2.2.2.1) : lex8Lt a b :=
  Or.inr ⟨h1, Or.inr ⟨h2, Or.inr ⟨h3, Or.inl h4⟩⟩⟩
theorem lex8_5 {a b : Rank8} (h1 : a.1 = b.1) (h2 : a.2.1 = b.2.1) (h3 : a.2.2.1 = b.2.2.1)
    (h4 : a.2.2.2.1 = b.2.2.2.1) (h5 : a.2.2.2.2.1 < b.2.2.2.2.1) : lex8Lt a b :=
  Or.inr ⟨h1, Or.inr ⟨h2, Or.inr ⟨h3, Or.inr ⟨h4, Or.inl h5⟩⟩⟩⟩
theorem lex8_6 {a b : Rank8} (h1 : a.1 = b.1) (h2 : a.2.1 = b.2.1) (h3 : a.2.2.1 = b.2.2.1)
    (h4 : a.2.2.2.1 = b.2.2.2.1) (h5 : a.2.2.2.2.1 = b.2.2.2.2.1)
    (h6 : a.2.2.2.2.2.1 < b.2.2.2.2.2.1) : lex8Lt a b :=
  Or.inr ⟨h1, Or.inr ⟨h2, Or.inr ⟨h3, Or.inr ⟨h4, Or.inr ⟨h5, Or.inl h6⟩⟩⟩⟩⟩
theorem lex8_7 {a b : Rank8} (h1 : a.1 = b.1) (h2 : a.2.1 = b.2.1) (h3 : a.2.2.1 = b.2.2.1)
    (h4 : a.2.2.2.1 = b.2.2.2.1) (h5 : a.2.2.2.2.1 = b.2.2.2.2.1)
    (h6 : a.2.2.2.2.2.1 = b.2.2.2.2.2.1) (h7 : a.2.2.2.2.2.2.1 < b.2.2.2.2.2.2.1) : lex8Lt a b :=
  Or.inr ⟨h1, Or.inr ⟨h2, Or.inr ⟨h3, Or.inr ⟨h4, Or.inr ⟨h5, Or.inr ⟨h6, Or.inl h7⟩⟩⟩⟩⟩⟩
theorem lex8_8 {a b : Rank8} (h1 : a.1 = b.1) (h2 : a.2.1 = b.2.1) (h3 : a.2.2.1 = b.2.2.1)
    (h4 : a.2.2.2.1 = b.2.2.2.1) (h5 : a.2.2.2.2.1 = b.2.2.2.2.1)
    (h6 : a.2.2.2.2.2.1 = b.2.2.2.2.2.1) (h7 : a.2.2.2.2.2.2.1 = b.2.2.2.2.2.2.1)
    (h8 : a.2.2.2.2.2.2.2 < b.2.2.2.2.2.2.2) : lex8Lt a b :=
  Or.inr ⟨h1, Or.inr ⟨h2, Or.inr ⟨h3, Or.inr ⟨h4, Or.inr ⟨h5, Or.inr ⟨h6, Or.inr ⟨h7, h8⟩⟩⟩⟩⟩⟩⟩

def execActorInv (w : WorkflowState) : Prop :=
  w.phase = .executing → w.currentActor ≠ .humanOperator

theorem escalateOnLattice_preserves_execActorInv (w : WorkflowState) (need : NeededCapability) :
    execActorInv (escalateOnLattice w need) := by
  cases hCur : w.currentActor <;> cases need <;>
    simp [execActorInv, escalateOnLattice, hCur]

theorem exec_actor_inv_preserved
    (w w' : WorkflowState) (ev : ChainEvent)
    (hInv : execActorInv w)
    (hStep : stepCore w ev = .advanced w') :
    execActorInv w' := by
  cases hP : w.phase with
  | ingress =>
      cases ev with
      | admitSuccess =>
          simp [stepCore, hP] at hStep
          split at hStep
          · cases hStep
          · cases hNeed : w.stepNeed <;> simp [hNeed] at hStep <;>
              (subst hStep; simp [execActorInv, actorForNeed])
      | ingressTimeout5m =>
          simp [stepCore, hP] at hStep; subst hStep; simp [execActorInv]
      | templateRevokedMidFlight =>
          simp [stepCore, hP] at hStep; subst hStep; simp [execActorInv]
      | _ => simp [stepCore, hP] at hStep
  | waitingDependency =>
      cases ev with
      | dependencyResolved =>
          simp [stepCore, hP] at hStep
          cases hNeed : w.stepNeed <;> simp [hNeed] at hStep <;>
            (subst hStep; simp [execActorInv, actorForNeed])
      | dependencyFailedOrTimeout =>
          simp [stepCore, hP] at hStep; subst hStep; simp [execActorInv]
      | templateRevokedMidFlight =>
          simp [stepCore, hP] at hStep; subst hStep; simp [execActorInv]
      | _ => simp [stepCore, hP] at hStep
  | executing =>
      cases ev with
      | nodeSucceeded nextNeed =>
          simp [stepCore, hP] at hStep
          split at hStep
          · cases hStep
          · split at hStep
            · cases hStep; simp [execActorInv]
            · cases nextNeed <;> simp at hStep <;>
                (subst hStep; simp [execActorInv, actorForNeed])
      | qaRejectReturn backNodes =>
          simp [stepCore, hP] at hStep
          split at hStep <;> (cases hStep; simp [execActorInv])
      | waitOnDependency =>
          simp [stepCore, hP] at hStep
          split at hStep <;> (cases hStep; simp [execActorInv])
      | retryableFailure =>
          simp [stepCore, hP] at hStep
          split at hStep
          · cases hStep; intro _; exact hInv hP
          · cases hStep; exact escalateOnLattice_preserves_execActorInv w w.stepNeed
      | activeBlocked need =>
          simp [stepCore, hP] at hStep; subst hStep
          exact escalateOnLattice_preserves_execActorInv w need
      | silentTimeout60m =>
          simp [stepCore, hP] at hStep; subst hStep
          exact escalateOnLattice_preserves_execActorInv w .humanAuthority
      | templateRevokedMidFlight =>
          simp [stepCore, hP] at hStep; subst hStep; simp [execActorInv]
      | _ => simp [stepCore, hP] at hStep
  | waitingHuman =>
      cases ev with
      | humanUnblockResume resumeNeed =>
          simp [stepCore, hP] at hStep
          split at hStep
          · cases hStep
          · split at hStep
            · cases resumeNeed <;> simp at hStep <;>
                (subst hStep; simp [execActorInv, actorForNeed])
            · cases hStep
      | humanComplete =>
          simp [stepCore, hP] at hStep; subst hStep; simp [execActorInv]
      | humanCancel =>
          simp [stepCore, hP] at hStep; subst hStep; simp [execActorInv]
      | templateRevokedMidFlight =>
          simp [stepCore, hP] at hStep; subst hStep; simp [execActorInv]
      | _ => simp [stepCore, hP] at hStep
  | completed =>
      cases ev with
      | archiveFlush =>
          simp [stepCore, hP] at hStep
          split at hStep
          · cases hStep; simp [execActorInv]
          · cases hStep
      | _ => simp [stepCore, hP] at hStep
  | cancelled =>
      cases ev with
      | archiveFlush =>
          simp [stepCore, hP] at hStep
          split at hStep
          · cases hStep; simp [execActorInv]
          · cases hStep
      | _ => simp [stepCore, hP] at hStep

/-! ### Part D: Single-Instance Progress, CAS Fencing & Isolation Theorems -/

theorem stale_epoch_always_fenced
    (w : WorkflowState) (expectedEpoch : Nat) (ev : ChainEvent)
    (hNonTerm : w.phase ≠ .completed ∧ w.phase ≠ .cancelled)
    (hFenced : requiresEpochFence ev = true)
    (hStale : expectedEpoch ≠ w.wakeEpoch) :
    stepFenced w expectedEpoch ev = .rejected "stale_epoch_fenced: concurrent state already advanced" := by
  cases hP : w.phase <;> simp [stepFenced, hP, hFenced, hStale] at hNonTerm ⊢

theorem timeout_vs_worker_race_fenced
    (w : WorkflowState) (nextNeed : NeededCapability) :
    let w' := escalateOnLattice w .humanAuthority
    stepFenced w' w.wakeEpoch (.nodeSucceeded nextNeed) =
      .rejected "stale_epoch_fenced: concurrent state already advanced" := by
  have hEpoch : w.wakeEpoch ≠ (escalateOnLattice w .humanAuthority).wakeEpoch := by
    cases hCur : w.currentActor <;> simp [escalateOnLattice, hCur]
  have hNonTerm : (escalateOnLattice w .humanAuthority).phase ≠ .completed ∧
                  (escalateOnLattice w .humanAuthority).phase ≠ .cancelled := by
    cases hCur : w.currentActor <;> simp [escalateOnLattice, hCur]
  exact stale_epoch_always_fenced (escalateOnLattice w .humanAuthority) w.wakeEpoch
    (.nodeSucceeded nextNeed) hNonTerm rfl hEpoch

theorem unadmitted_template_never_enters_executing
    (w : WorkflowState)
    (hIng : w.phase = .ingress)
    (hBad : templateAdmissible w.templateStatus w.principalsAdmitted = false) :
    stepFenced w w.wakeEpoch .admitSuccess =
      .rejected "admission_rejected: template_or_principal_invalid" := by
  simp [stepFenced, stepCore, hIng, hBad]

theorem revoked_template_cannot_resume_from_human
    (w : WorkflowState) (resumeNeed : NeededCapability)
    (hWait : w.phase = .waitingHuman)
    (hBad : templateAdmissible w.templateStatus w.principalsAdmitted = false) :
    stepFenced w w.wakeEpoch (.humanUnblockResume resumeNeed) =
      .rejected "admission_rejected: template_or_principal_invalid" := by
  simp [stepFenced, stepCore, hWait, hBad]

theorem diamond_bidirectional_isolation
    (w : WorkflowState) (need : NeededCapability) :
    (w.currentActor = .domainOwnerAgent →
      (escalateOnLattice w need).currentActor ≠ .privilegedService ∧
      (escalateOnLattice w need).phase = .waitingHuman) ∧
    (w.currentActor = .privilegedService →
      (escalateOnLattice w need).currentActor ≠ .domainOwnerAgent ∧
      (escalateOnLattice w need).phase = .waitingHuman) := by
  constructor
  · intro hDom; cases need <;> simp [escalateOnLattice, hDom]
  · intro hPriv; cases need <;> simp [escalateOnLattice, hPriv]

theorem under_privileged_completion_explicitly_rejected
    (w : WorkflowState) (nextNeed : NeededCapability)
    (hExec : w.phase = .executing)
    (hLack : actorHasCapability w.currentActor w.stepNeed = false) :
    stepFenced w w.wakeEpoch (.nodeSucceeded nextNeed) =
      .rejected "authz_violation: actor lacks required capability" := by
  simp [stepFenced, stepCore, hExec, hLack]

theorem progress_on_ingress
    (w : WorkflowState) (hIng : w.phase = .ingress)
    (hAdm : templateAdmissible w.templateStatus w.principalsAdmitted = true) :
    (∃ w', stepFenced w w.wakeEpoch .admitSuccess = .advanced w' ∧ lex8Lt (phiFull w') (phiFull w)) ∧
    (∃ w', stepFenced w w.wakeEpoch .ingressTimeout5m = .advanced w' ∧ lex8Lt (phiFull w') (phiFull w)) := by
  -- Lean 4.19: simp does not assign the existential witness metavariable
  -- from the reduced equation (4.37 behavior); an explicit `rfl` closer
  -- assigns it deterministically.
  constructor
  · cases hNeed : w.stepNeed with
    | humanAuthority =>
        refine ⟨{ w with phase := .waitingHuman, currentActor := .humanOperator,
                         retriesLeft := 0, wakeEpoch := w.wakeEpoch + 1,
                         activationPending := true },
                by simp [stepFenced, stepCore, hIng, hAdm, hNeed],
                lex8_3 rfl rfl (by simp [phiFull, activeBand, hIng])⟩
    | generalWork | domainJudgment | controlledPrivilege =>
        refine ⟨{ w with phase := .executing, currentActor := actorForNeed w.stepNeed,
                         retriesLeft := 1, wakeEpoch := w.wakeEpoch + 1,
                         activationPending := true },
                by simp [stepFenced, stepCore, hIng, hAdm, hNeed],
                lex8_3 rfl rfl (by simp [phiFull, activeBand, hIng])⟩
  · refine ⟨{ w with phase := .waitingHuman, currentActor := .humanOperator,
                     stepNeed := .humanAuthority, retriesLeft := 0,
                     wakeEpoch := w.wakeEpoch + 1, activationPending := true },
            by simp [stepFenced, stepCore, hIng],
            lex8_3 rfl rfl (by simp [phiFull, activeBand, hIng])⟩

theorem progress_on_node_advance
    (w : WorkflowState) (nextNeed : NeededCapability)
    (hExec : w.phase = .executing)
    (hCap : actorHasCapability w.currentActor w.stepNeed = true) :
    ∃ w', stepFenced w w.wakeEpoch (.nodeSucceeded nextNeed) = .advanced w' ∧
      lex8Lt (phiFull w') (phiFull w) := by
  by_cases hZero : w.nodesRemaining = 0
  · refine ⟨{ w with phase := .completed, retriesLeft := 0,
                     activationPending := false, outboxPending := true },
            by simp [stepFenced, stepCore, hExec, hCap, hZero],
            lex8_3 rfl rfl (by simp [phiFull, activeBand, hExec])⟩
  · cases nextNeed with
    | humanAuthority =>
        refine ⟨{ w with phase := .waitingHuman,
                         nodesRemaining := w.nodesRemaining - 1,
                         currentActor := .humanOperator, stepNeed := .humanAuthority,
                         retriesLeft := 0, wakeEpoch := w.wakeEpoch + 1,
                         activationPending := true },
                by simp [stepFenced, stepCore, hExec, hCap, hZero],
                lex8_3 rfl rfl (by simp [phiFull, activeBand, hExec])⟩
    | generalWork =>
        refine ⟨{ w with nodesRemaining := w.nodesRemaining - 1,
                         currentActor := actorForNeed .generalWork, stepNeed := .generalWork,
                         retriesLeft := 1, wakeEpoch := w.wakeEpoch + 1,
                         activationPending := true },
                by simp [stepFenced, stepCore, hExec, hCap, hZero],
                lex8_5 rfl rfl (by simp [phiFull, activeBand, hExec]) rfl (by simp [phiFull]; omega)⟩
    | domainJudgment =>
        refine ⟨{ w with nodesRemaining := w.nodesRemaining - 1,
                         currentActor := actorForNeed .domainJudgment, stepNeed := .domainJudgment,
                         retriesLeft := 1, wakeEpoch := w.wakeEpoch + 1,
                         activationPending := true },
                by simp [stepFenced, stepCore, hExec, hCap, hZero],
                lex8_5 rfl rfl (by simp [phiFull, activeBand, hExec]) rfl (by simp [phiFull]; omega)⟩
    | controlledPrivilege =>
        refine ⟨{ w with nodesRemaining := w.nodesRemaining - 1,
                         currentActor := actorForNeed .controlledPrivilege, stepNeed := .controlledPrivilege,
                         retriesLeft := 1, wakeEpoch := w.wakeEpoch + 1,
                         activationPending := true },
                by simp [stepFenced, stepCore, hExec, hCap, hZero],
                lex8_5 rfl rfl (by simp [phiFull, activeBand, hExec]) rfl (by simp [phiFull]; omega)⟩

theorem progress_on_qa_return
    (w : WorkflowState) (backNodes : Nat) (hExec : w.phase = .executing) :
    ∃ w', stepFenced w w.wakeEpoch (.qaRejectReturn backNodes) = .advanced w' ∧
      lex8Lt (phiFull w') (phiFull w) := by
  by_cases hRet : 0 < w.qaReturnsLeft
  · refine ⟨{ w with qaReturnsLeft := w.qaReturnsLeft - 1,
                     nodesRemaining := w.nodesRemaining + backNodes,
                     currentActor := .workerAgent, stepNeed := .generalWork,
                     retriesLeft := 1, wakeEpoch := w.wakeEpoch + 1,
                     activationPending := true },
            by simp [stepFenced, stepCore, hExec, hRet],
            lex8_4 rfl rfl (by simp [phiFull, activeBand, hExec]) (by simp [phiFull]; omega)⟩
  · refine ⟨{ w with phase := .waitingHuman, currentActor := .humanOperator,
                     stepNeed := .humanAuthority, retriesLeft := 0,
                     wakeEpoch := w.wakeEpoch + 1, activationPending := true },
            by simp [stepFenced, stepCore, hExec, hRet],
            lex8_3 rfl rfl (by simp [phiFull, activeBand, hExec])⟩

theorem progress_on_dependency_lifecycle
    (w : WorkflowState) :
    (w.phase = .executing →
      ∃ w', stepFenced w w.wakeEpoch .waitOnDependency = .advanced w' ∧
        lex8Lt (phiFull w') (phiFull w)) ∧
    (w.phase = .waitingDependency →
      ∃ w', stepFenced w w.wakeEpoch .dependencyResolved = .advanced w' ∧
        lex8Lt (phiFull w') (phiFull w)) ∧
    (w.phase = .waitingDependency →
      ∃ w', stepFenced w w.wakeEpoch .dependencyFailedOrTimeout = .advanced w' ∧
        lex8Lt (phiFull w') (phiFull w)) := by
  refine ⟨?_, ?_, ?_⟩
  · intro hExec
    by_cases hDep : 0 < w.depWaitsLeft
    · refine ⟨{ w with phase := .waitingDependency,
                       depWaitsLeft := w.depWaitsLeft - 1,
                       wakeEpoch := w.wakeEpoch + 1, activationPending := false },
              by simp [stepFenced, stepCore, hExec, hDep],
              lex8_2 rfl (by simp [phiFull]; omega)⟩
    · refine ⟨{ w with phase := .waitingHuman, currentActor := .humanOperator,
                       stepNeed := .humanAuthority, retriesLeft := 0,
                       wakeEpoch := w.wakeEpoch + 1, activationPending := true },
              by simp [stepFenced, stepCore, hExec, hDep],
              lex8_3 rfl rfl (by simp [phiFull, activeBand, hExec])⟩
  · intro hWaitDep
    cases hNeed : w.stepNeed with
    | humanAuthority =>
        refine ⟨{ w with phase := .waitingHuman, currentActor := .humanOperator,
                         retriesLeft := 0, wakeEpoch := w.wakeEpoch + 1,
                         activationPending := true },
                by simp [stepFenced, stepCore, hWaitDep, hNeed],
                lex8_3 rfl rfl (by simp [phiFull, activeBand, hWaitDep])⟩
    | generalWork | domainJudgment | controlledPrivilege =>
        refine ⟨{ w with phase := .executing, currentActor := actorForNeed w.stepNeed,
                         retriesLeft := 1, wakeEpoch := w.wakeEpoch + 1,
                         activationPending := true },
                by simp [stepFenced, stepCore, hWaitDep, hNeed],
                lex8_3 rfl rfl (by simp [phiFull, activeBand, hWaitDep])⟩
  · intro hWaitDep
    refine ⟨{ w with phase := .waitingHuman, currentActor := .humanOperator,
                     stepNeed := .humanAuthority, retriesLeft := 0,
                     wakeEpoch := w.wakeEpoch + 1, activationPending := true },
            by simp [stepFenced, stepCore, hWaitDep],
            lex8_3 rfl rfl (by simp [phiFull, activeBand, hWaitDep])⟩

theorem progress_on_escalate
    (w : WorkflowState) (need : NeededCapability)
    (hExec : w.phase = .executing)
    (hInv : execActorInv w) :
    lex8Lt (phiFull (escalateOnLattice w need)) (phiFull w) := by
  have hNotTop : w.currentActor ≠ .humanOperator := hInv hExec
  cases hCur : w.currentActor with
  | humanOperator => exact absurd hCur hNotTop
  | domainOwnerAgent =>
      cases need <;>
        exact lex8_3 (by simp [escalateOnLattice, phiFull, hCur])
          (by simp [escalateOnLattice, phiFull, hCur])
          (by simp [escalateOnLattice, phiFull, activeBand, hExec, hCur])
  | privilegedService =>
      cases need <;>
        exact lex8_3 (by simp [escalateOnLattice, phiFull, hCur])
          (by simp [escalateOnLattice, phiFull, hCur])
          (by simp [escalateOnLattice, phiFull, activeBand, hExec, hCur])
  | workerAgent =>
      cases need with
      | humanAuthority =>
          exact lex8_3 (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, activeBand, hExec, hCur])
      | generalWork =>
          exact lex8_6 (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, activeBand, hExec, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, latticeSlack, hCur])
      | domainJudgment =>
          exact lex8_6 (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, activeBand, hExec, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, latticeSlack, hCur])
      | controlledPrivilege =>
          exact lex8_6 (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, activeBand, hExec, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, hCur])
            (by simp [escalateOnLattice, phiFull, latticeSlack, hCur])

theorem progress_on_retry_block_timeout
    (w : WorkflowState) (need : NeededCapability)
    (hExec : w.phase = .executing)
    (hInv : execActorInv w) :
    (∃ w', stepFenced w w.wakeEpoch .retryableFailure = .advanced w' ∧ lex8Lt (phiFull w') (phiFull w)) ∧
    (∃ w', stepFenced w w.wakeEpoch (.activeBlocked need) = .advanced w' ∧ lex8Lt (phiFull w') (phiFull w)) ∧
    (∃ w', stepFenced w w.wakeEpoch .silentTimeout60m = .advanced w' ∧ lex8Lt (phiFull w') (phiFull w)) := by
  refine ⟨?_, ?_, ?_⟩
  · by_cases hRet : 0 < w.retriesLeft
    · refine ⟨{ w with retriesLeft := w.retriesLeft - 1,
                       wakeEpoch := w.wakeEpoch + 1, activationPending := true },
              by simp [stepFenced, stepCore, hExec, hRet],
              lex8_7 rfl rfl (by simp [phiFull, activeBand, hExec]) rfl rfl rfl (by simp [phiFull]; omega)⟩
    · refine ⟨escalateOnLattice w w.stepNeed, by simp [stepFenced, stepCore, hExec, hRet],
              progress_on_escalate w w.stepNeed hExec hInv⟩
  · refine ⟨escalateOnLattice w need, by simp [stepFenced, stepCore, hExec],
            progress_on_escalate w need hExec hInv⟩
  · refine ⟨escalateOnLattice w .humanAuthority, by simp [stepFenced, stepCore, hExec],
            progress_on_escalate w .humanAuthority hExec hInv⟩

theorem progress_on_template_revoked
    (w : WorkflowState)
    (hNonTerm : w.phase ≠ .completed ∧ w.phase ≠ .cancelled) :
    ∃ w', stepFenced w w.wakeEpoch .templateRevokedMidFlight = .advanced w' ∧
      lex8Lt (phiFull w') (phiFull w) := by
  cases hP : w.phase with
  | ingress =>
      refine ⟨{ w with templateStatus := .revoked, principalsAdmitted := false,
                       phase := .cancelled, retriesLeft := 0,
                       activationPending := false, outboxPending := true },
              by simp [stepFenced, stepCore, hP], lex8_3 rfl rfl (by simp [phiFull, activeBand, hP])⟩
  | waitingDependency =>
      refine ⟨{ w with templateStatus := .revoked, principalsAdmitted := false,
                       phase := .waitingHuman, currentActor := .humanOperator,
                       stepNeed := .humanAuthority, retriesLeft := 0,
                       wakeEpoch := w.wakeEpoch + 1, activationPending := true },
              by simp [stepFenced, stepCore, hP], lex8_3 rfl rfl (by simp [phiFull, activeBand, hP])⟩
  | executing =>
      refine ⟨{ w with templateStatus := .revoked, principalsAdmitted := false,
                       phase := .waitingHuman, currentActor := .humanOperator,
                       stepNeed := .humanAuthority, retriesLeft := 0,
                       wakeEpoch := w.wakeEpoch + 1, activationPending := true },
              by simp [stepFenced, stepCore, hP], lex8_3 rfl rfl (by simp [phiFull, activeBand, hP])⟩
  | waitingHuman =>
      refine ⟨{ w with templateStatus := .revoked, principalsAdmitted := false,
                       phase := .cancelled, retriesLeft := 0,
                       activationPending := false, outboxPending := true },
              by simp [stepFenced, stepCore, hP], lex8_3 rfl rfl (by simp [phiFull, activeBand, hP])⟩
  | completed => exact absurd hP hNonTerm.1
  | cancelled => exact absurd hP hNonTerm.2

theorem progress_on_human_and_archive
    (w : WorkflowState) (need : NeededCapability) :
    (w.phase = .waitingHuman →
      templateAdmissible w.templateStatus w.principalsAdmitted = true →
      0 < w.humanInterventionsLeft → need ≠ .humanAuthority →
      ∃ w', stepFenced w w.wakeEpoch (.humanUnblockResume need) = .advanced w' ∧
        lex8Lt (phiFull w') (phiFull w)) ∧
    (w.phase = .waitingHuman →
      ∃ w', stepFenced w w.wakeEpoch .humanComplete = .advanced w' ∧
        lex8Lt (phiFull w') (phiFull w)) ∧
    (w.phase = .waitingHuman →
      ∃ w', stepFenced w w.wakeEpoch .humanCancel = .advanced w' ∧
        lex8Lt (phiFull w') (phiFull w)) ∧
    ((w.phase = .completed ∨ w.phase = .cancelled) → w.outboxPending = true →
      ∃ w', stepFenced w w.wakeEpoch .archiveFlush = .advanced w' ∧
        lex8Lt (phiFull w') (phiFull w)) := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hWait hAdm hBud hNotH
    cases need with
    | humanAuthority => exact absurd rfl hNotH
    | generalWork =>
        refine ⟨{ w with phase := .executing, currentActor := actorForNeed .generalWork,
                         stepNeed := .generalWork, qaReturnsLeft := 3, retriesLeft := 1,
                         humanInterventionsLeft := w.humanInterventionsLeft - 1,
                         wakeEpoch := w.wakeEpoch + 1, activationPending := true },
                by simp [stepFenced, stepCore, hWait, hAdm, hBud], lex8_1 (by simp [phiFull]; omega)⟩
    | domainJudgment =>
        refine ⟨{ w with phase := .executing, currentActor := actorForNeed .domainJudgment,
                         stepNeed := .domainJudgment, qaReturnsLeft := 3, retriesLeft := 1,
                         humanInterventionsLeft := w.humanInterventionsLeft - 1,
                         wakeEpoch := w.wakeEpoch + 1, activationPending := true },
                by simp [stepFenced, stepCore, hWait, hAdm, hBud], lex8_1 (by simp [phiFull]; omega)⟩
    | controlledPrivilege =>
        refine ⟨{ w with phase := .executing, currentActor := actorForNeed .controlledPrivilege,
                         stepNeed := .controlledPrivilege, qaReturnsLeft := 3, retriesLeft := 1,
                         humanInterventionsLeft := w.humanInterventionsLeft - 1,
                         wakeEpoch := w.wakeEpoch + 1, activationPending := true },
                by simp [stepFenced, stepCore, hWait, hAdm, hBud], lex8_1 (by simp [phiFull]; omega)⟩
  · intro hWait
    refine ⟨{ w with phase := .completed, retriesLeft := 0,
                     activationPending := false, outboxPending := true },
            by simp [stepFenced, stepCore, hWait],
            lex8_3 rfl rfl (by simp [phiFull, activeBand, hWait])⟩
  · intro hWait
    refine ⟨{ w with phase := .cancelled, retriesLeft := 0,
                     activationPending := false, outboxPending := true },
            by simp [stepFenced, stepCore, hWait],
            lex8_3 rfl rfl (by simp [phiFull, activeBand, hWait])⟩
  · intro hTerm hPend
    rcases hTerm with hC | hX
    · refine ⟨{ w with outboxPending := false },
              by simp [stepFenced, stepCore, hC, hPend],
              lex8_8 rfl rfl rfl rfl rfl rfl rfl (by simp [phiFull, boolToNat, hPend])⟩
    · refine ⟨{ w with outboxPending := false },
              by simp [stepFenced, stepCore, hX, hPend],
              lex8_8 rfl rfl rfl rfl rfl rfl rfl (by simp [phiFull, boolToNat, hPend])⟩

/-! ### Part E: Cross-Instance Dependency DAG (Zero Mutual Deadlock & Guarded Cascading Wake) -/

structure AcyclicDepGraph (Id : Type) where
  dependsOn : Id → Id → Prop
  topoRank : Id → Nat
  strictAcyclic : ∀ p c, dependsOn p c → topoRank c < topoRank p

theorem zero_cross_instance_deadlock {Id : Type} (g : AcyclicDepGraph Id) (a b : Id) :
    (¬ g.dependsOn a a) ∧ (¬ (g.dependsOn a b ∧ g.dependsOn b a)) := by
  constructor
  · intro hSelf
    have h := g.strictAcyclic a a hSelf
    omega
  · intro ⟨hAB, hBA⟩
    have h1 := g.strictAcyclic a b hAB
    have h2 := g.strictAcyclic b a hBA
    omega

/-- Coupled parent-child wake transition (P0-2): enforces `child.phase = .completed` before waking parent. -/
def stepParentOnChildDone (child parent : WorkflowState) (expectedEpoch : Nat) : StepResult :=
  if child.phase = .completed then
    stepFenced parent expectedEpoch .dependencyResolved
  else
    .rejected "dependency_not_completed: child workflow still active"

theorem incomplete_child_never_wakes_parent
    (child parent : WorkflowState) (expectedEpoch : Nat)
    (hNotDone : child.phase ≠ .completed) :
    stepParentOnChildDone child parent expectedEpoch =
      .rejected "dependency_not_completed: child workflow still active" := by
  simp [stepParentOnChildDone, hNotDone]

theorem child_completion_cascades_parent_wake
    (child parent : WorkflowState)
    (hChildDone : child.phase = .completed)
    (hParentWait : parent.phase = .waitingDependency) :
    ∃ parent',
      stepParentOnChildDone child parent parent.wakeEpoch = .advanced parent' ∧
      parent'.wakeEpoch = parent.wakeEpoch + 1 ∧
      parent'.activationPending = true ∧
      lex8Lt (phiFull parent') (phiFull parent) := by
  cases hNeed : parent.stepNeed with
  | humanAuthority =>
      refine ⟨{ parent with phase := .waitingHuman, currentActor := .humanOperator,
                            retriesLeft := 0, wakeEpoch := parent.wakeEpoch + 1,
                            activationPending := true },
              by simp [stepParentOnChildDone, hChildDone, stepFenced, stepCore, hParentWait, hNeed],
              rfl, rfl,
              lex8_3 rfl rfl (by simp [phiFull, activeBand, hParentWait])⟩
  | generalWork | domainJudgment | controlledPrivilege =>
      refine ⟨{ parent with phase := .executing, currentActor := actorForNeed parent.stepNeed,
                            retriesLeft := 1, wakeEpoch := parent.wakeEpoch + 1,
                            activationPending := true },
              by simp [stepParentOnChildDone, hChildDone, stepFenced, stepCore, hParentWait, hNeed],
              rfl, rfl,
              lex8_3 rfl rfl (by simp [phiFull, activeBand, hParentWait])⟩

/-! ### Part F: Shared-Fault Incident Aggregation & Domain-Indexed Cockpit Registry -/

inductive FaultDomain where
  | authsvcPrivilege
  | llmUpstream
  | dbConnectionPool
  | feishuGateway
  deriving DecidableEq, Repr

structure FaultBucket where
  incidentOpen : Bool
  cockpitCards : Nat
  affectedWorkflows : Nat
  circuitOpen : Bool
  deriving DecidableEq, Repr

def emptyBucket : FaultBucket :=
  { incidentOpen := false, cockpitCards := 0, affectedWorkflows := 0, circuitOpen := false }

def reportSharedFault (b : FaultBucket) (tripThreshold : Nat) : FaultBucket :=
  let nextAffected := b.affectedWorkflows + 1
  let nextCircuit := b.circuitOpen || decide (tripThreshold ≤ nextAffected)
  if b.incidentOpen = true then
    { b with affectedWorkflows := nextAffected, circuitOpen := nextCircuit }
  else
    { b with incidentOpen := true, cockpitCards := b.cockpitCards + 1,
             affectedWorkflows := nextAffected, circuitOpen := nextCircuit }

def resolveSharedFault (b : FaultBucket) : FaultBucket :=
  { b with incidentOpen := false, cockpitCards := 0, affectedWorkflows := 0, circuitOpen := false }

def reportN (n : Nat) (b : FaultBucket) (tripThreshold : Nat) : FaultBucket :=
  match n with
  | 0     => b
  | k + 1 => reportSharedFault (reportN k b tripThreshold) tripThreshold

def bucketInv (b : FaultBucket) : Prop :=
  (b.incidentOpen = false ∧ b.cockpitCards = 0) ∨
  (b.incidentOpen = true ∧ b.cockpitCards = 1)

theorem reportSharedFault_preserves_bucketInv (b : FaultBucket) (t : Nat) (h : bucketInv b) :
    bucketInv (reportSharedFault b t) := by
  rcases h with ⟨hClosed, hZero⟩ | ⟨hOpen, hOne⟩
  · right; simp [reportSharedFault, hClosed, hZero]
  · right; simp [reportSharedFault, hOpen, hOne]

theorem shared_fault_cockpit_cards_le_one (n tripThreshold : Nat) :
    (reportN n emptyBucket tripThreshold).cockpitCards ≤ 1 := by
  have hInv : bucketInv (reportN n emptyBucket tripThreshold) := by
    induction n with
    | zero => left; simp [reportN, emptyBucket]
    | succ k ih => exact reportSharedFault_preserves_bucketInv _ tripThreshold ih
  rcases hInv with ⟨_, h0⟩ | ⟨_, h1⟩ <;> omega

theorem resolve_shared_fault_resets_cleanly (b : FaultBucket) :
    let b' := resolveSharedFault b
    b'.incidentOpen = false ∧ b'.cockpitCards = 0 ∧ b'.circuitOpen = false := by
  simp [resolveSharedFault]

def CockpitRegistry := FaultDomain → FaultBucket

def reportInRegistry (reg : CockpitRegistry) (d : FaultDomain) (tripThreshold : Nat) : CockpitRegistry :=
  fun d' => if d' = d then reportSharedFault (reg d') tripThreshold else reg d'

theorem cross_domain_fault_isolation
    (reg : CockpitRegistry) (d1 d2 : FaultDomain) (tripThreshold : Nat) (hNe : d2 ≠ d1) :
    reportInRegistry reg d1 tripThreshold d2 = reg d2 := by
  simp [reportInRegistry, hNe]

#print axioms patchwork_contradiction
#print axioms lattice_orthogonality
#print axioms wf_lex8Lt
#print axioms no_infinite_workflow_chain
#print axioms exec_actor_inv_preserved
#print axioms stale_epoch_always_fenced
#print axioms timeout_vs_worker_race_fenced
#print axioms unadmitted_template_never_enters_executing
#print axioms revoked_template_cannot_resume_from_human
#print axioms diamond_bidirectional_isolation
#print axioms under_privileged_completion_explicitly_rejected
#print axioms progress_on_ingress
#print axioms progress_on_node_advance
#print axioms progress_on_qa_return
#print axioms progress_on_dependency_lifecycle
#print axioms progress_on_escalate
#print axioms progress_on_retry_block_timeout
#print axioms progress_on_template_revoked
#print axioms progress_on_human_and_archive
#print axioms zero_cross_instance_deadlock
#print axioms incomplete_child_never_wakes_parent
#print axioms child_completion_cascades_parent_wake
#print axioms shared_fault_cockpit_cards_le_one
#print axioms resolve_shared_fault_resets_cleanly
#print axioms cross_domain_fault_isolation

end UnifiedWorkflowChainModel
