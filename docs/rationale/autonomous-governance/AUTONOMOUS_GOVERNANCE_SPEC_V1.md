# Autonomous Governance and Self-Optimization Specification (v1.0)

> **Scope**: `svc-workflow` + `agent-core` + HR L0–L4 Governance Hierarchy + Local Workbench Suite (`18900`, `17231`, `18770`, `8776`, `8300`, `8795`)
> **Companion LaTeX Source**: `docs/rationale/autonomous-governance/autonomous_governance_spec.tex`
> **Executable Verifier**: `tools/governance/verify_governance_patch.py`
> **SSOT Manifest**: `tools/governance/governance-ssot.json`

## 1. Two-Timescale Hybrid Dynamical System

We model unattended self-governance as a coupled two-timescale discrete-time hybrid dynamical system $\mathcal{S} = (\mathcal{X}, \Theta, \mathcal{U}, \mathcal{O}, \mathcal{D}, \mathcal{F}, \mathcal{C})$:

- **Fast-loop operational state** $x_t = (I_t, \tau_t, A_t, E_t, W_t, H_t) \in \mathcal{X}$:
  - $I_t$: active workflow instance node distribution;
  - $\tau_t \in \mathbb{R}_{\ge 0}^{|I_t|}$: per-instance node dwell time (aging);
  - $A_t$: open assistance cases (`OWNER_PENDING`, `HUMAN_REQUIRED`);
  - $E_t \in \mathbb{N}^m$: sliding-window workbench HTTP `4xx`/`5xx` error counts (e.g., `18770` `401`);
  - $W_t \in \mathbb{N}^p$: real workbench landing counts (`17231` articles, `18770` `PACKAGED` releases, `8776` podcasts);
  - $H_t \in \{0,1\}^q$: L0 infrastructure health vector (`svc-workflow`, `agent-core`, upstream proxy port `12000`, shared credential TTL $> 48\text{h}$).
- **Slow-loop configuration state** $\theta_k = (G_k, P_k, S_k, J_k) \in \Theta$:
  - $G_k$: published workflow DAG definitions;
  - $P_k$: canonical hash-named primary workspaces (`workspace-oc_<hash>/AGENTS.md` resolved via `primary-workspaces.json`);
  - $S_k$: `openclaw-skills` skill set;
  - $J_k$: `scheduler/jobs.json` scheduled jobs.

## 2. Hard Safety Invariants ($\mathcal{C}$)

Every admissible configuration $\theta_k$ and transition $\Delta\theta_k$ must satisfy:

1. **Domain Ownership ($\mathcal{I}_1$)**: $\text{actor}(\Delta\theta_k) \in \text{Owner}(\text{scope}(\Delta\theta_k))$ and zero cross-domain proxy transitions.
2. **Contract Hygiene ($\mathcal{I}_2$)**: For all agents $a$, `AGENTS.md <= 150` lines, `MEMORY.md <= 150` lines, `SOUL.md <= 80` lines.
3. **Human Publication Gate ($\mathcal{I}_3$)**: External publishing is strictly forbidden unless `Gate_18770(release) == APPROVED`.
4. **DAG Integrity & Rollback Anchor ($\mathcal{I}_4$)**: `ValidDAG(G_{k+1}) == true` and a clean rollback snapshot of $\theta_k$ exists prior to apply.

## 3. Mutually Exclusive Attribution Router ($\mathcal{D}$)

$$\mathcal{D}(y_t) = \begin{cases}
\text{CIRCUIT\_OPEN}, & H_t \ne \mathbf{1} \text{ (L0 fault — zero false governance)} \\
\text{GOV\_TICKET}, & H_t = \mathbf{1} \land (\text{Drift} \lor \text{DefBug} \lor \text{AuthGap}) \\
\text{DEBUG\_TICKET}, & H_t = \mathbf{1} \land \text{RuntimeOrCodeFault} \\
\text{HUMAN\_GATE}, & H_t = \mathbf{1} \land \text{ValueOrExtApproval} \\
\text{NO\_OP}, & \text{otherwise}
\end{cases}$$

## 4. Lyapunov Potential & Gated Commit Protocol

Define the discrete well-founded Lyapunov potential $V: \mathcal{X} \times \Theta \to \mathbb{Z}_{\ge 0}$:
$$V(x_t, \theta_k) = w_s N_{\text{stall}}(x_t) + w_e N_{\text{err}}(x_t) + w_d N_{\text{drift}}(\theta_k) + w_g N_{\text{unlanded}}(x_t), \quad w_s=3, w_e=2, w_d=2, w_g=3.$$

For each root-cause signature $\sigma \in \Sigma$ ($|\Sigma| < \infty$), maintain a failure counter $c_k(\sigma) \in \{0, \dots, K_{\max}\}$ ($K_{\max} = 2$). A candidate patch $\Delta\theta_k$ is committed iff $\Phi_{\text{static}}(\theta_k + \Delta\theta_k) \land \Phi_{\text{canary}} \land (V_{\text{post}} < V_k)$, resetting $c_{k+1}(\sigma) = 0$; otherwise $\theta_{k+1} = \theta_k$ (automatic rollback) and $c_{k+1}(\sigma) = c_k(\sigma) + 1$. When $c_{k+1}(\sigma) = K_{\max}$, $\sigma$ transitions to `TRIPPED` and escalates to `HUMAN_GATE`.

## 5. Formal Theorems (Verified Programmatically in `tests/test_autonomous_governance.py`)

- **Theorem 1 (Safety Invariance)**: By induction on $k$, $(\theta_0, x_0) \in \mathcal{C} \implies \forall k \ge 0,\; (\theta_k, x_t) \in \mathcal{C}$.
- **Theorem 2 (L0 Fault Isolation)**: $H_t \ne \mathbf{1} \implies \lambda_{\text{gov}}(t) \equiv 0$.
- **Theorem 3 (Finite-Time Termination & Non-Oscillation)**: Under stationary disturbances, the lexicographic potential $\Psi_k = \big(V_k, \sum_{\sigma \in \Sigma} (K_{\max} - c_k(\sigma))\big)$ strictly decreases at every step, guaranteeing termination in at most $K_{\text{total}} \le K_{\max}(V_0 + |\Sigma|)$ actions with zero infinite oscillation.
- **Theorem 4 (Timescale Separation & Race-Free Convergence)**: Enforcing $T_{\text{cool}} \ge T_{\text{window}} + \Delta_{\text{flush}}$ ($\Delta_{\text{flush}} \ge 60\text{s}$), domain-level mutual exclusion locks, and per-round quota $B_{\max} \le 2$ prevents cross-version sample pollution and concurrent write races.
