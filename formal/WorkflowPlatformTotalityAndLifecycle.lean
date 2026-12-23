/-
  Module 19: Master Workflow Platform Totality, Full Lifecycle Invariants,
  Cross-Layer Contract Safety, and Global Progress (Liveness).

  Unifies the 6 structural failure families of the multi-agent workflow
  platform into a single machine-checked formal model:
    1. Definition Lifecycle Totality (create vs monotone version_upgrade,
       in-flight instance preservation).
    2. Outbox & Queue Head-of-Line Isolation (dead-lettered entries never
       block later active entries; redelivery clears dead-letter).
    3. Bounded Ledger & Replay-Verified Compaction (strictly below V8
       512 MiB ceiling; failed replay aborts with zero data loss).
    4. Cross-Layer Contract Type Totality (inter_agent string correlation,
       5-source human cockpit conservation).
    5. Exhaustive Node-Visit State x Event Totality & Global Progress
       (terminal absorbing under takeover; strict progress rank decrease
       for every well-formed non-terminal state => deadlock freedom).
    6. Bounded Exponential Backoff Stability.

  Compiled under Lean 4.37.1 with `-DwarningAsError=true`.
  Zero `sorry`, zero custom axioms.
-/

namespace WorkflowPlatformTotality

/-! ## 1. Definition Lifecycle Totality (Create vs Version Upgrade) -/

inductive DefState where
  | absent
  | published (ver : Nat) (inflight : Nat)
  | archived (ver : Nat)
  deriving DecidableEq, Repr

inductive DefRequest where
  | createNew
  | versionUpgrade (targetVer : Nat) (gatePassed : Bool)
  | archive
  deriving DecidableEq, Repr

inductive DefOutcome where
  | accepted (next : DefState)
  | rejected (reason : String)
  deriving DecidableEq, Repr

def stepDefinition (st : DefState) (req : DefRequest) : DefOutcome :=
  match st, req with
  | .absent, .createNew => .accepted (.published 1 0)
  | .absent, .versionUpgrade _ _ => .rejected "base_definition_missing"
  | .absent, .archive => .rejected "not_found"
  | .published _ _, .createNew => .rejected "reuse_existing"
  | .published v inflight, .versionUpgrade targetVer gatePassed =>
      if !gatePassed then .rejected "gate_failed"
      else if targetVer > v then .accepted (.published targetVer inflight)
      else .rejected "non_monotone_version"
  | .published v 0, .archive => .accepted (.archived v)
  | .published _ (_ + 1), .archive => .rejected "inflight_instances_active"
  | .archived _, _ => .rejected "definition_archived"

theorem published_upgrade_monotone_succeeds
    (v inflight targetVer : Nat) (hgt : targetVer > v) :
    stepDefinition (.published v inflight) (.versionUpgrade targetVer true) =
      .accepted (.published targetVer inflight) := by
  simp [stepDefinition, hgt]

theorem published_upgrade_non_monotone_rejected
    (v inflight targetVer : Nat) (hle : ¬ (targetVer > v)) :
    stepDefinition (.published v inflight) (.versionUpgrade targetVer true) =
      .rejected "non_monotone_version" := by
  simp [stepDefinition, hle]

theorem archive_blocked_while_inflight_active (v k : Nat) :
    stepDefinition (.published v (k + 1)) .archive = .rejected "inflight_instances_active" := rfl

/-! ## 2. Outbox Head-of-Line Isolation -/

inductive OutboxStatus where
  | pending
  | deadLettered
  | delivered
  deriving DecidableEq, Repr

structure OutboxEntry where
  id : Nat
  status : OutboxStatus
  deriving DecidableEq, Repr

def hasEarlierPending (earlier : List OutboxEntry) : Bool :=
  earlier.any (fun e => e.status == .pending)

theorem dead_letter_never_blocks_later_entries (id : Nat) (rest : List OutboxEntry) :
    hasEarlierPending (⟨id, .deadLettered⟩ :: rest) = hasEarlierPending rest := by
  simp [hasEarlierPending]

def markDelivered (e : OutboxEntry) : OutboxEntry :=
  { e with status := .delivered }

theorem mark_delivered_clears_dead_letter (id : Nat) :
    (markDelivered ⟨id, .deadLettered⟩).status = .delivered := rfl

/-! ## 3. Bounded Ledger & Replay-Verified Compaction -/

def v8StringCeilingMiB : Nat := 512
def hardFailThresholdMiB : Nat := 400

structure LedgerState where
  sizeMiB : Nat
  intact : Bool
  deriving DecidableEq, Repr

def compactLedger (cur : LedgerState) (compactedSizeMiB : Nat) (replayOk : Bool) : LedgerState :=
  if replayOk && compactedSizeMiB < hardFailThresholdMiB then
    ⟨compactedSizeMiB, true⟩
  else
    cur

theorem verified_compaction_stays_strictly_below_v8_ceiling
    (cur : LedgerState) (sz : Nat) (hlt : sz < hardFailThresholdMiB) :
    (compactLedger cur sz true).sizeMiB < v8StringCeilingMiB := by
  have h1 : compactLedger cur sz true = ⟨sz, true⟩ := by
    simp [compactLedger, hlt]
  rw [h1]
  dsimp [hardFailThresholdMiB, v8StringCeilingMiB] at *
  omega

theorem failed_replay_preserves_original_ledger
    (cur : LedgerState) (sz : Nat) :
    compactLedger cur sz false = cur := by
  simp [compactLedger]

/-! ## 4. Cross-Layer Contract Type Totality & Cockpit Conservation -/

inductive CorrelationValue where
  | nonEmptyString (s : String)
  | emptyString
  | jsonObject
  deriving DecidableEq, Repr

def validInterAgentCorrelation : CorrelationValue → Bool
  | .nonEmptyString _ => true
  | .emptyString => false
  | .jsonObject => false

theorem json_object_correlation_is_invalid :
    validInterAgentCorrelation .jsonObject = false := rfl

theorem string_correlation_is_valid (s : String) :
    validInterAgentCorrelation (.nonEmptyString s) = true := rfl

structure CockpitCounts where
  breaker : Nat
  outboxDlq : Nat
  publishPending : Nat
  waitingForOwner : Nat
  externalWorkerEsc : Nat
  deriving DecidableEq, Repr

def cockpitTotal (c : CockpitCounts) : Nat :=
  c.breaker + c.outboxDlq + c.publishPending + c.waitingForOwner + c.externalWorkerEsc

theorem cockpit_conservation_additive (c : CockpitCounts) (extraEsc : Nat) :
    cockpitTotal { c with externalWorkerEsc := c.externalWorkerEsc + extraEsc } =
      cockpitTotal c + extraEsc := by
  simp [cockpitTotal, Nat.add_assoc]

/-! ## 5. Exhaustive Node-Visit Lifecycle & Global Progress (Deadlock Freedom) -/

inductive VisitState where
  | ready
  | running
  | ownerPending (hasSlaTimer : Bool)
  | escalated (hasProcessor : Bool)
  | settled
  | cancelled
  deriving DecidableEq, Repr

def isTerminal : VisitState → Bool
  | .settled => true
  | .cancelled => true
  | _ => false

def VisitWellFormed : VisitState → Prop
  | .ownerPending hasTimer => hasTimer = true
  | .escalated hasProc => hasProc = true
  | _ => True

def progressRank : VisitState → Nat
  | .ready => 4
  | .running => 3
  | .ownerPending _ => 2
  | .escalated _ => 1
  | .settled => 0
  | .cancelled => 0

def stepTakeover (st : VisitState) : VisitState :=
  if isTerminal st then st else .ownerPending true

theorem settled_is_absorbing_under_takeover :
    stepTakeover .settled = .settled := rfl

theorem cancelled_is_absorbing_under_takeover :
    stepTakeover .cancelled = .cancelled := rfl

def stepProgress (st : VisitState) : VisitState :=
  match st with
  | .ready => .running
  | .running => .ownerPending true
  | .ownerPending true => .escalated true
  | .ownerPending false => .ownerPending false
  | .escalated true => .settled
  | .escalated false => .escalated false
  | .settled => .settled
  | .cancelled => .cancelled

theorem every_well_formed_non_terminal_strictly_advances
    (st : VisitState) (hNonTerm : isTerminal st = false) (hWF : VisitWellFormed st) :
    progressRank (stepProgress st) < progressRank st := by
  cases st with
  | ready => decide
  | running => decide
  | ownerPending hasTimer =>
      dsimp [VisitWellFormed] at hWF
      subst hWF
      decide
  | escalated hasProc =>
      dsimp [VisitWellFormed] at hWF
      subst hWF
      decide
  | settled => simp [isTerminal] at hNonTerm
  | cancelled => simp [isTerminal] at hNonTerm

theorem well_formedness_preserved_by_progress
    (st : VisitState) (hWF : VisitWellFormed st) :
    VisitWellFormed (stepProgress st) := by
  cases st with
  | ready => trivial
  | running => rfl
  | ownerPending hasTimer =>
      dsimp [VisitWellFormed] at hWF
      subst hWF
      rfl
  | escalated hasProc =>
      dsimp [VisitWellFormed] at hWF
      subst hWF
      trivial
  | settled => trivial
  | cancelled => trivial

/-! ## 6. Bounded Exponential Backoff Stability -/

def boundedBackoffMs (baseMs capMs rev : Nat) : Nat :=
  let shift := min rev 5
  min capMs (baseMs * (2 ^ shift))

theorem backoff_never_exceeds_cap (baseMs capMs rev : Nat) :
    boundedBackoffMs baseMs capMs rev ≤ capMs := by
  exact Nat.min_le_left capMs _

theorem backoff_positive_when_inputs_positive
    (baseMs capMs rev : Nat) (hb : 0 < baseMs) (hc : 0 < capMs) :
    0 < boundedBackoffMs baseMs capMs rev := by
  unfold boundedBackoffMs
  apply Nat.lt_min.mpr
  refine ⟨hc, ?_⟩
  have hpow : 0 < 2 ^ (min rev 5) := Nat.pow_pos (by decide)
  exact Nat.mul_pos hb hpow

end WorkflowPlatformTotality
