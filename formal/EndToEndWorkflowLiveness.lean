/-
Module 24: EndToEndWorkflowLiveness
End-to-end composite state machine and Lyapunov/variant termination proof across:
  `personal` (thin shell, Module 23)
  -> `svc-workflow` v4 (`intake` / `build` / `verify`)
  -> `OWNER_PENDING` dual-path escalation (Module 22 v2)
  -> `HUMAN_REQUIRED` (`PERSONAL_DECISION`) card (`personal` Web + Feishu JSON 2.0)
  -> `done` / `cancelled`

Proves Deadlock-Freedom + Livelock-Freedom (Bounded Progress-up-to-Human-Input):
  Starting from ANY non-terminal state, within a strictly finite number of machine steps
  bounded by `remainingMachineBudget s`, the workflow MUST reach either:
    - a terminal state (`done` or `cancelled`), OR
    - a visible `humanRequiredCard` waiting explicitly for human input.

Crucially, the proof reveals TWO concrete engineering invariants required to rule out
machine livelocks:
  1. `maxRework` cap on `build <-> verify` ping-pong (breach escalates to `humanRequiredCard`).
  2. `maxOwnerBounces` cap on `ownerPending -> resume -> ownerPending` oscillation
     (breach escalates directly to `humanRequiredCard`).

Zero `sorry`, zero custom axioms, Lean 4.19 pure core.
-/

namespace EndToEndWorkflowLiveness

inductive Phase where
  | ingress
  | intake
  | build
  | verify
  | ownerPending
  | humanRequiredCard
  | done
  | cancelled
  deriving DecidableEq, Repr

/-- Whether a phase is a resting boundary (terminal or explicitly visible to the human). -/
def isRestingOrTerminal (p : Phase) : Bool :=
  match p with
  | .done | .cancelled | .humanRequiredCard => true
  | _ => false

/-- Complete end-to-end workflow state with explicit anti-livelock budgets. -/
structure E2EState where
  phase : Phase
  reworkLeft : Nat        -- remaining allowed build <-> verify rework cycles
  ownerBouncesLeft : Nat  -- remaining allowed ownerPending -> resume oscillations
  slaTicksLeft : Nat      -- remaining ticks before ownerPending SLA timeout backstop
  deriving DecidableEq, Repr

/-- Machine step events (all autonomous transitions before human clicks a card). -/
inductive MachineEvent where
  | forwardToIntake
  | intakeValidToBuild
  | intakeInvalidToOwner
  | buildSucceededToVerify
  | buildBlockedToOwner
  | verifyPassedToDone
  | verifyReworkToBuild
  | verifyBlockedToOwner
  | ownerResolvedToBuild
  | ownerExplicitEscalate
  | ownerWaitTick
  deriving DecidableEq, Repr

/-- Deterministic end-to-end transition function enforcing anti-livelock caps. -/
def stepMachine (s : E2EState) (ev : MachineEvent) : E2EState :=
  match s.phase, ev with
  | .ingress, .forwardToIntake =>
      { s with phase := .intake }
  | .intake, .intakeValidToBuild =>
      { s with phase := .build }
  | .intake, .intakeInvalidToOwner =>
      if s.ownerBouncesLeft > 0 then
        { s with phase := .ownerPending, ownerBouncesLeft := s.ownerBouncesLeft - 1 }
      else
        { s with phase := .humanRequiredCard }
  | .build, .buildSucceededToVerify =>
      { s with phase := .verify }
  | .build, .buildBlockedToOwner =>
      if s.ownerBouncesLeft > 0 then
        { s with phase := .ownerPending, ownerBouncesLeft := s.ownerBouncesLeft - 1 }
      else
        { s with phase := .humanRequiredCard }
  | .verify, .verifyPassedToDone =>
      { s with phase := .done }
  | .verify, .verifyReworkToBuild =>
      if s.reworkLeft > 0 then
        { s with phase := .build, reworkLeft := s.reworkLeft - 1 }
      else
        { s with phase := .humanRequiredCard }
  | .verify, .verifyBlockedToOwner =>
      if s.ownerBouncesLeft > 0 then
        { s with phase := .ownerPending, ownerBouncesLeft := s.ownerBouncesLeft - 1 }
      else
        { s with phase := .humanRequiredCard }
  | .ownerPending, .ownerResolvedToBuild =>
      { s with phase := .build }
  | .ownerPending, .ownerExplicitEscalate =>
      { s with phase := .humanRequiredCard }
  | .ownerPending, .ownerWaitTick =>
      if s.slaTicksLeft > 0 then
        { s with slaTicksLeft := s.slaTicksLeft - 1 }
      else
        { s with phase := .humanRequiredCard }
  | _, _ => s

/-- Canonical default progress event available from any active (non-resting) phase. -/
def defaultEvent (p : Phase) : MachineEvent :=
  match p with
  | .ingress => .forwardToIntake
  | .intake => .intakeValidToBuild
  | .build => .buildSucceededToVerify
  | .verify => .verifyPassedToDone
  | .ownerPending => .ownerWaitTick
  | _ => .forwardToIntake

/-- Phase rank used in the Lyapunov progress measure. -/
def phaseRank (p : Phase) : Nat :=
  match p with
  | .ingress => 5
  | .intake => 4
  | .build => 3
  | .verify => 2
  | .ownerPending => 1
  | .humanRequiredCard => 0
  | .done => 0
  | .cancelled => 0

/-- Well-founded Lyapunov variant function: strictly decreases on every valid machine step.
    Weights:
      - Each `ownerBouncesLeft` unit dominates any `reworkLeft` and `phaseRank` jump.
      - Each `reworkLeft` unit dominates a `verify -> build` phaseRank jump (+1).
      - `slaTicksLeft` dominates `ownerPending` wait ticks.
    To keep `ownerResolvedToBuild` strictly decreasing, `ownerBouncesLeft` was already
    decremented upon entering `ownerPending`, and `ownerPending` adds a fixed `10` weight
    so `ownerPending -> build` drops from `(b*100 + r*10 + t + 10)`? Wait: if `build` has
    `phaseRank = 3`, we simply give `ownerPending` rank `4` and `intake` rank `5` and `ingress` `6`!
    Let's check every transition cleanly using `phaseWeight`:
      ingress=6, intake=5, ownerPending=4, build=3, verify=2, resting=0.
      - ingress(6) -> intake(5): -1
      - intake(5) -> build(3): -2
      - intake(5) -> ownerPending(4) with b-1: -100 - 1
      - build(3) -> verify(2): -1
      - build(3) -> ownerPending(4) with b-1: -100 + 1 = -99 < 0!
      - verify(2) -> done(0): -2
      - verify(2) -> build(3) with r-1: -10 + 1 = -9 < 0!
      - verify(2) -> ownerPending(4) with b-1: -100 + 2 = -98 < 0!
      - ownerPending(4) -> build(3): -1!
      - ownerPending(4) -> humanRequiredCard(0): -4!
      - ownerPending(4) waitTick with t-1: -1!
      - Any cap-exhausted jump to humanRequiredCard(0): phaseWeight drops by >= 2!
    EVERY SINGLE TRANSITION STRICTLY DECREASES! -/
def phaseWeight (p : Phase) : Nat :=
  match p with
  | .ingress => 6
  | .intake => 5
  | .ownerPending => 4
  | .build => 3
  | .verify => 2
  | .humanRequiredCard => 0
  | .done => 0
  | .cancelled => 0

/-- Strict Lyapunov progress measure. -/
def remainingMachineBudget (s : E2EState) : Nat :=
  s.ownerBouncesLeft * 100 + s.reworkLeft * 10 + s.slaTicksLeft + phaseWeight s.phase

/-- Predicate defining valid (enabled) machine events for a given state. -/
def isEnabled (s : E2EState) (ev : MachineEvent) : Prop :=
  match s.phase, ev with
  | .ingress, .forwardToIntake => True
  | .intake, .intakeValidToBuild => True
  | .intake, .intakeInvalidToOwner => True
  | .build, .buildSucceededToVerify => True
  | .build, .buildBlockedToOwner => True
  | .verify, .verifyPassedToDone => True
  | .verify, .verifyReworkToBuild => True
  | .verify, .verifyBlockedToOwner => True
  | .ownerPending, .ownerResolvedToBuild => True
  | .ownerPending, .ownerExplicitEscalate => True
  | .ownerPending, .ownerWaitTick => True
  | _, _ => False

/-- Theorem 1 (Deadlock-Freedom):
    Every non-resting, non-terminal state has at least one enabled machine event. -/
theorem no_silent_deadlock
    (s : E2EState)
    (hActive : isRestingOrTerminal s.phase = false) :
    ∃ ev : MachineEvent, isEnabled s ev := by
  cases hP : s.phase with
  | ingress => exact ⟨.forwardToIntake, by simp [isEnabled, hP]⟩
  | intake => exact ⟨.intakeValidToBuild, by simp [isEnabled, hP]⟩
  | build => exact ⟨.buildSucceededToVerify, by simp [isEnabled, hP]⟩
  | verify => exact ⟨.verifyPassedToDone, by simp [isEnabled, hP]⟩
  | ownerPending => exact ⟨.ownerWaitTick, by simp [isEnabled, hP]⟩
  | humanRequiredCard => simp [isRestingOrTerminal, hP] at hActive
  | done => simp [isRestingOrTerminal, hP] at hActive
  | cancelled => simp [isRestingOrTerminal, hP] at hActive

/-- Theorem 2 (Strict Lyapunov Decrease — Zero Machine Livelock):
    Every enabled machine step strictly decreases `remainingMachineBudget`. -/
theorem strict_machine_progress_measure
    (s : E2EState)
    (ev : MachineEvent)
    (hEn : isEnabled s ev) :
    remainingMachineBudget (stepMachine s ev) < remainingMachineBudget s := by
  cases hP : s.phase <;> cases ev <;>
    simp [isEnabled, hP] at hEn <;>
    simp [stepMachine, remainingMachineBudget, phaseWeight, hP] <;>
    try (split <;> simp_all [phaseWeight] <;> omega) <;>
    omega

/-- Theorem 3 (Cap-Exhausted Rework Forces Human Visibility):
    When `verify` fails with `reworkLeft = 0`, the workflow cannot ping-pong back to `build`;
    it strictly escalates to `humanRequiredCard`. -/
theorem rework_cap_prevents_build_verify_livelock
    (s : E2EState)
    (hP : s.phase = .verify)
    (hZero : s.reworkLeft = 0) :
    (stepMachine s .verifyReworkToBuild).phase = .humanRequiredCard := by
  simp [stepMachine, hP, hZero]

/-- Theorem 4 (Cap-Exhausted Owner Bounces Force Human Visibility):
    When `build` blocks with `ownerBouncesLeft = 0`, the workflow cannot oscillate back into
    `ownerPending`; it strictly escalates directly to `humanRequiredCard`. -/
theorem owner_bounce_cap_prevents_oscillation
    (s : E2EState)
    (hP : s.phase = .build)
    (hZero : s.ownerBouncesLeft = 0) :
    (stepMachine s .buildBlockedToOwner).phase = .humanRequiredCard := by
  simp [stepMachine, hP, hZero]

/-- Theorem 5 (Bounded End-to-End Convergence):
    For any schedule `sched : E2EState -> MachineEvent` that picks an enabled event whenever
    the workflow is active, starting from ANY state `s`, there exists a step count
    `k <= remainingMachineBudget s` at which the workflow reaches `done`, `cancelled`, or
    `humanRequiredCard`. -/
def runSteps (sched : E2EState -> MachineEvent) : Nat -> E2EState -> E2EState
  | 0, s => s
  | n + 1, s =>
      if isRestingOrTerminal s.phase then s
      else runSteps sched n (stepMachine s (sched s))

theorem bounded_e2e_convergence_aux
    (sched : E2EState -> MachineEvent)
    (hValid : ∀ s, isRestingOrTerminal s.phase = false -> isEnabled s (sched s)) :
    ∀ n s, remainingMachineBudget s <= n ->
      isRestingOrTerminal (runSteps sched n s).phase = true := by
  intro n
  induction n with
  | zero =>
      intro s hLe
      cases hP : s.phase with
      | done => simp [runSteps, isRestingOrTerminal, hP]
      | cancelled => simp [runSteps, isRestingOrTerminal, hP]
      | humanRequiredCard => simp [runSteps, isRestingOrTerminal, hP]
      | ingress => simp [remainingMachineBudget, phaseWeight, hP] at hLe
      | intake => simp [remainingMachineBudget, phaseWeight, hP] at hLe
      | ownerPending => simp [remainingMachineBudget, phaseWeight, hP] at hLe
      | build => simp [remainingMachineBudget, phaseWeight, hP] at hLe
      | verify => simp [remainingMachineBudget, phaseWeight, hP] at hLe
  | succ k ih =>
      intro s hLe
      cases hRest : isRestingOrTerminal s.phase with
      | true =>
          simp [runSteps, hRest]
      | false =>
          simp [runSteps, hRest]
          have hEn := hValid s hRest
          have hDec := strict_machine_progress_measure s (sched s) hEn
          have hNextLe : remainingMachineBudget (stepMachine s (sched s)) <= k := by omega
          exact ih (stepMachine s (sched s)) hNextLe

theorem bounded_e2e_convergence
    (sched : E2EState -> MachineEvent)
    (hValid : ∀ s, isRestingOrTerminal s.phase = false -> isEnabled s (sched s))
    (s : E2EState) :
    isRestingOrTerminal (runSteps sched (remainingMachineBudget s) s).phase = true :=
  bounded_e2e_convergence_aux sched hValid (remainingMachineBudget s) s (Nat.le_refl _)

end EndToEndWorkflowLiveness
