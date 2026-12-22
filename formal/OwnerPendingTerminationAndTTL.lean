namespace OwnerPendingTerminationAndTTL

/-!
Module 12: Bounded Liveness & Zero-Human-Noise Routing for `OWNER_PENDING` Assistance Cases.

Proves three core theorems:
1. `escalation_only_is_absorbing`: Logging an escalation without a state transition leaves
   `OWNER_PENDING` as an absorbing state forever (explaining 20h+ frozen queues).
2. `bounded_owner_pending_exit`: Adding tiered reassignment (t > tReassign) + deterministic
   TTL exit (t > tMax) guarantees every `OWNER_PENDING` case exits in bounded time.
3. `internal_fault_never_routes_to_human`: Internal engineering/workflow faults
   (`missingUpstreamInput`, `staleDefinitionOrSuperseded`, `domainArbiterResolvable`)
   NEVER escalate to a human inbox; only `humanOnlyPolicyOrAuth` may notify a human,
   and even that transitions to `deferred` after `tMax` so no queue blocks indefinitely.
-/

inductive CaseState where
  | openCase
  | ownerPending
  | reassignedToArbiter
  | returnedToUpstream
  | superseded
  | resolved
  | deferred
  deriving DecidableEq, Repr

inductive FaultClass where
  | missingUpstreamInput
  | staleDefinitionOrSuperseded
  | domainArbiterResolvable
  | humanOnlyPolicyOrAuth
  deriving DecidableEq, Repr

inductive NotifyTarget where
  | none
  | domainArbiter
  | humanInbox
  deriving DecidableEq, Repr

/-! ### Part 1: Why the current "log-escalation-only" patrol hangs forever -/

def logEscalationOnlyStep (st : CaseState) : CaseState :=
  match st with
  | .ownerPending => .ownerPending
  | other => other

def iterateStep (f : CaseState → CaseState) : Nat → CaseState → CaseState
  | 0, st => st
  | n + 1, st => iterateStep f n (f st)

theorem escalation_only_is_absorbing (n : Nat) :
    iterateStep logEscalationOnlyStep n .ownerPending = .ownerPending := by
  induction n with
  | zero => rfl
  | succ k ih =>
    simp [iterateStep, logEscalationOnlyStep, ih]

/-! ### Part 2: Tiered SLA + Deterministic TTL Exit (Bounded Liveness) -/

def deterministicExit (fc : FaultClass) : CaseState :=
  match fc with
  | .missingUpstreamInput => .returnedToUpstream
  | .staleDefinitionOrSuperseded => .superseded
  | .domainArbiterResolvable => .returnedToUpstream
  | .humanOnlyPolicyOrAuth => .deferred

def governedStep (tReassign tMax age : Nat) (fc : FaultClass) (st : CaseState) : CaseState :=
  match st with
  | .ownerPending =>
      if tMax < age then
        deterministicExit fc
      else if tReassign < age then
        match fc with
        | .humanOnlyPolicyOrAuth => .ownerPending
        | _ => .reassignedToArbiter
      else
        .ownerPending
  | .reassignedToArbiter =>
      if tMax < age then
        deterministicExit fc
      else
        .reassignedToArbiter
  | other => other

theorem deterministic_exit_leaves_owner_pending (fc : FaultClass) :
    deterministicExit fc ≠ .ownerPending := by
  cases fc <;> decide

theorem bounded_owner_pending_exit (tReassign tMax age : Nat) (fc : FaultClass)
    (hOver : tMax < age) :
    governedStep tReassign tMax age fc .ownerPending ≠ .ownerPending := by
  unfold governedStep
  simp [hOver]
  exact deterministic_exit_leaves_owner_pending fc

theorem internal_fault_exits_at_reassign (tReassign tMax age : Nat) (fc : FaultClass)
    (hNotHuman : fc ≠ .humanOnlyPolicyOrAuth)
    (hReassign : tReassign < age) :
    governedStep tReassign tMax age fc .ownerPending ≠ .ownerPending := by
  unfold governedStep
  by_cases hMax : tMax < age
  · simp [hMax]
    exact deterministic_exit_leaves_owner_pending fc
  · cases fc with
    | missingUpstreamInput => simp [hMax, hReassign]
    | staleDefinitionOrSuperseded => simp [hMax, hReassign]
    | domainArbiterResolvable => simp [hMax, hReassign]
    | humanOnlyPolicyOrAuth => exact False.elim (hNotHuman rfl)

/-! ### Part 3: Zero-Human-Noise Routing Guarantee -/

def routeNotification (fc : FaultClass) (tReassign age : Nat) : NotifyTarget :=
  if age ≤ tReassign then
    .none
  else
    match fc with
    | .humanOnlyPolicyOrAuth => .humanInbox
    | _ => .domainArbiter

theorem internal_fault_never_routes_to_human (fc : FaultClass) (tReassign age : Nat)
    (hNotHuman : fc ≠ .humanOnlyPolicyOrAuth) :
    routeNotification fc tReassign age ≠ .humanInbox := by
  unfold routeNotification
  split
  · decide
  · cases fc with
    | missingUpstreamInput => decide
    | staleDefinitionOrSuperseded => decide
    | domainArbiterResolvable => decide
    | humanOnlyPolicyOrAuth => exact False.elim (hNotHuman rfl)

theorem human_only_fault_defers_past_ttl (tReassign tMax age : Nat)
    (hOver : tMax < age) :
    governedStep tReassign tMax age .humanOnlyPolicyOrAuth .ownerPending = .deferred := by
  unfold governedStep
  simp [hOver, deterministicExit]

#print axioms escalation_only_is_absorbing
#print axioms bounded_owner_pending_exit
#print axioms internal_fault_exits_at_reassign
#print axioms internal_fault_never_routes_to_human
#print axioms human_only_fault_defers_past_ttl

end OwnerPendingTerminationAndTTL
