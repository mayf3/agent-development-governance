/-
  Module 21: Token Budget, Session Context Rotation & Wake Amplification Bounds
  Target: Lean 4.19.0+ (pure core, zero external dependencies)
  Purpose: Formally lock the 4 runtime invariants preventing LLM quota blowups in dsh-agent-core:
    1. Session context rotation caps N-step token cost at O(N * (C_max + O_max)) instead of O(N^2).
    2. Priority reserve guarantees background cron jobs can never starve core interactive/workflow quota.
    3. Three-tier pre-flight admission guard enforces per-run, per-agent-day, and global-day caps.
    4. Wake-window cap + per-wake budget bounds wake-amplification token burn.
-/

namespace TokenBudgetAndSessionBound

/-- 1. Linear cumulative token bound under session compaction/rotation ceiling C_max + O_max. -/
def cumulativeTokens : Nat -> (Nat -> Nat) -> (Nat -> Nat) -> Nat
  | 0, _, _ => 0
  | n + 1, ctx, out => cumulativeTokens n ctx out + (ctx n + out n)

theorem context_rotation_linear_bound
    (n cMax oMax : Nat)
    (ctx out : Nat -> Nat)
    (hCtx : forall i, i < n -> ctx i <= cMax)
    (hOut : forall i, i < n -> out i <= oMax) :
    cumulativeTokens n ctx out <= n * (cMax + oMax) := by
  induction n with
  | zero =>
    simp [cumulativeTokens]
  | succ k ih =>
    simp only [cumulativeTokens]
    have hkCtx : ctx k <= cMax := hCtx k (Nat.lt_succ_self k)
    have hkOut : out k <= oMax := hOut k (Nat.lt_succ_self k)
    have ih' : cumulativeTokens k ctx out <= k * (cMax + oMax) :=
      ih (fun i hi => hCtx i (Nat.lt_succ_of_lt hi))
         (fun i hi => hOut i (Nat.lt_succ_of_lt hi))
    have hStep : ctx k + out k <= cMax + oMax := Nat.add_le_add hkCtx hkOut
    have hMul : (k + 1) * (cMax + oMax) = k * (cMax + oMax) + (cMax + oMax) :=
      Nat.succ_mul k (cMax + oMax)
    rw [hMul]
    exact Nat.add_le_add ih' hStep

/-- 2. Priority reserve non-starvation: cron cap Q_cron with R_core + Q_cron <= Q_total. -/
structure QuotaPartition where
  qTotal : Nat
  rCore : Nat
  qCron : Nat
  hValid : rCore + qCron <= qTotal

def admitCron (qp : QuotaPartition) (cronUsed req : Nat) : Bool :=
  decide (cronUsed + req <= qp.qCron)

theorem priority_reserve_non_starvation
    (qp : QuotaPartition) (cronUsed req : Nat)
    (hAdmit : admitCron qp cronUsed req = true) :
    qp.rCore <= qp.qTotal - (cronUsed + req) := by
  simp [admitCron] at hAdmit
  have hPart := qp.hValid
  omega

/-- 3. Three-tier pre-flight admission guard (per-run, per-agent-day, global-day). -/
structure BudgetLimits where
  maxRunTokens : Nat
  maxAgentDayTokens : Nat
  maxGlobalDayTokens : Nat

structure BudgetUsage where
  runTokens : Nat
  agentDayTokens : Nat
  globalDayTokens : Nat

def admitCall (lim : BudgetLimits) (u : BudgetUsage) (est : Nat) : Bool :=
  decide (u.runTokens + est <= lim.maxRunTokens) &&
  decide (u.agentDayTokens + est <= lim.maxAgentDayTokens) &&
  decide (u.globalDayTokens + est <= lim.maxGlobalDayTokens)

theorem three_tier_admission_sound
    (lim : BudgetLimits) (u : BudgetUsage) (est : Nat)
    (hOk : admitCall lim u est = true) :
    u.runTokens + est <= lim.maxRunTokens /\
      u.agentDayTokens + est <= lim.maxAgentDayTokens /\
      u.globalDayTokens + est <= lim.maxGlobalDayTokens := by
  simp [admitCall] at hOk
  exact ⟨hOk.1.1, hOk.1.2, hOk.2⟩

theorem over_budget_rejected
    (lim : BudgetLimits) (u : BudgetUsage) (est : Nat)
    (hOver : lim.maxAgentDayTokens < u.agentDayTokens + est) :
    admitCall lim u est = false := by
  simp [admitCall]
  intro _ hAgent
  omega

/-- 4. Wake-amplification bound: at most W_max wakes per window, each capped at B_wake. -/
theorem wake_amplification_bound
    (wakes wMax bWake : Nat)
    (wakeCost : Nat -> Nat)
    (hWakes : wakes <= wMax)
    (hEach : forall i, i < wakes -> wakeCost i <= bWake) :
    cumulativeTokens wakes wakeCost (fun _ => 0) <= wMax * bWake := by
  have hLin := context_rotation_linear_bound wakes bWake 0 wakeCost (fun _ => 0)
    hEach (fun _ _ => Nat.le_refl 0)
  simp only [Nat.add_zero] at hLin
  have hMono : wakes * bWake <= wMax * bWake := Nat.mul_le_mul_right bWake hWakes
  exact Nat.le_trans hLin hMono

end TokenBudgetAndSessionBound
