/-
Module 23: PersonalThinShellBoundary
Formalizes the architectural boundary between `personal` (thin human interaction & ingress API shell)
and `svc-workflow` (sole workflow orchestration, triage, and state-machine engine).

Core invariants (0 sorry, 0 custom axioms, Lean 4.19 pure core):
  1. `personal` is strictly a thin shell: it may ONLY perform `ingressForward`, `cardRender`,
     and `answerRelay` — never local workflow triage/routing or direct foreign SQLite scanning.
  2. All workflow triage, routing, and state-machine orchestration live exclusively in `svc-workflow`.
  3. All human-facing decision cards rendered by `personal` originate from the single unified
     `svcWorkflowDecisionContract` (`HUMAN_REQUIRED` / `human_gate`).
  4. Adding any new workflow definition requires ZERO code changes in `personal`.
  5. Legitimate thin-shell operations are always permitted without friction.
-/

namespace PersonalThinShellBoundary

inductive Layer where
  | personalShell
  | svcWorkflowEngine
  deriving DecidableEq, Repr

inductive OperationKind where
  | ingressForward
  | cardRender
  | answerRelay
  | workflowTriageOrRouting
  | foreignDbScan
  deriving DecidableEq, Repr

inductive CardSource where
  | svcWorkflowDecisionContract
  | localTriageTable
  | foreignSqliteBypass
  deriving DecidableEq, Repr

structure ShellOperation where
  executor : Layer
  op : OperationKind
  cardSource : CardSource
  deriving Repr

/-- Whether an operation is allowed inside the thin `personal` shell. -/
def isThinShellOp (op : OperationKind) : Bool :=
  match op with
  | .ingressForward => true
  | .cardRender => true
  | .answerRelay => true
  | .workflowTriageOrRouting => false
  | .foreignDbScan => false

/-- Full architectural boundary compliance predicate. -/
def isCompliantOperation (ctx : ShellOperation) : Bool :=
  match ctx.executor with
  | .personalShell =>
      isThinShellOp ctx.op &&
      (match ctx.op with
       | .cardRender => ctx.cardSource == .svcWorkflowDecisionContract
       | _ => true)
  | .svcWorkflowEngine =>
      match ctx.op with
      | .foreignDbScan => false
      | _ => true

/-- Zero-code-change invariant when onboarding a new workflow definition. -/
def zeroPersonalCodeForNewWorkflow (newWorkflowAdded personalCodeChanged : Bool) : Bool :=
  (!newWorkflowAdded) || (!personalCodeChanged)

/-- Theorem 1 (Personal Shell Only Thin Ops):
    Any compliant operation executed in `personalShell` MUST be one of
    `ingressForward`, `cardRender`, or `answerRelay` (never local triage or foreign DB scan). -/
theorem personal_shell_only_thin_ops
    (ctx : ShellOperation)
    (hExec : ctx.executor = .personalShell)
    (hOk : isCompliantOperation ctx = true) :
    ctx.op = .ingressForward ∨ ctx.op = .cardRender ∨ ctx.op = .answerRelay := by
  unfold isCompliantOperation at hOk
  rw [hExec] at hOk
  cases hOp : ctx.op with
  | ingressForward => exact Or.inl rfl
  | cardRender => exact Or.inr (Or.inl rfl)
  | answerRelay => exact Or.inr (Or.inr rfl)
  | workflowTriageOrRouting =>
      rw [hOp] at hOk
      simp [isThinShellOp] at hOk
  | foreignDbScan =>
      rw [hOp] at hOk
      simp [isThinShellOp] at hOk

/-- Theorem 2 (Orchestration Exclusively in svc-workflow):
    Any compliant `workflowTriageOrRouting` operation MUST execute in `svcWorkflowEngine`. -/
theorem orchestration_exclusively_in_svc_workflow
    (ctx : ShellOperation)
    (hOp : ctx.op = .workflowTriageOrRouting)
    (hOk : isCompliantOperation ctx = true) :
    ctx.executor = .svcWorkflowEngine := by
  unfold isCompliantOperation at hOk
  cases hExec : ctx.executor with
  | svcWorkflowEngine => rfl
  | personalShell =>
      rw [hExec, hOp] at hOk
      simp [isThinShellOp] at hOk

/-- Theorem 3 (Single Unified Card Contract):
    Any compliant `cardRender` in `personalShell` MUST draw from `svcWorkflowDecisionContract`. -/
theorem single_unified_card_contract
    (ctx : ShellOperation)
    (hExec : ctx.executor = .personalShell)
    (hOp : ctx.op = .cardRender)
    (hOk : isCompliantOperation ctx = true) :
    ctx.cardSource = .svcWorkflowDecisionContract := by
  unfold isCompliantOperation at hOk
  rw [hExec, hOp] at hOk
  simp [isThinShellOp] at hOk
  exact hOk

/-- Theorem 4 (Zero Personal Code for New Workflow):
    When a new workflow is added (`newWorkflowAdded = true`), compliance strictly requires
    `personalCodeChanged = false`. -/
theorem zero_personal_code_for_new_workflow
    (personalCodeChanged : Bool)
    (hOk : zeroPersonalCodeForNewWorkflow true personalCodeChanged = true) :
    personalCodeChanged = false := by
  unfold zeroPersonalCodeForNewWorkflow at hOk
  cases personalCodeChanged <;> simp at hOk ⊢

/-- Theorem 5 (Thin Shell Operations Always Permitted):
    `ingressForward` and `answerRelay` in `personalShell`, as well as `cardRender` backed by
    `svcWorkflowDecisionContract`, are always compliant. -/
theorem thin_shell_ops_always_permitted (src : CardSource) :
    isCompliantOperation ⟨.personalShell, .ingressForward, src⟩ = true
    ∧ isCompliantOperation ⟨.personalShell, .answerRelay, src⟩ = true
    ∧ isCompliantOperation ⟨.personalShell, .cardRender, .svcWorkflowDecisionContract⟩ = true := by
  unfold isCompliantOperation isThinShellOp
  simp

end PersonalThinShellBoundary
