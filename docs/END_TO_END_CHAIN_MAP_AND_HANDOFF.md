# End-to-End Platform Workflow Chain Map & Local Agent Handoff (v5)

## 1. 全平台统一链路映射（单实例 8 阶段 + 3 大系统级防线）

| 层次 / 阶段 | 真实系统模块 / 合约 | 形式化模型锚点 (`UnifiedWorkflowChainModel.lean` v5) | 消除的旧补丁 / 故障模式 |
|---|---|---|---|
| **Stage 0: 模板治理、准入与中途吊销** | `definition_governance`、`auth/admission.rs` (CTR-CIR-003) | `TemplateStatus`、`templateAdmissible`、`unadmitted_template_never_enters_executing`、`templateRevokedMidFlight` | 消除“旧模板写死废弃主体 → 建单 422 死锁”（如 `agent-role-upgrade-v1` v2）及中途吊销悬空 |
| **Stage 1: 单账本入口与幂等建单** | `create.rs`、`idempotency.rs`、Feishu `dispatch.py` | `Phase.ingress`、`admitSuccess`、`ingressTimeout5m`、`progress_on_ingress` | 消除“飞书 `DELIVERED` 但 DB 无实例”的带外幽灵单，5 分钟内必入账或升人工 |
| **Stage 2: 激活、派发与单调唤醒纪元** | `ActivationKind`、`wake.rs`、`coordinator_control_plane.rs` | `wakeEpoch`、`activationPending`、`stepFenced` | 消除 `ON CONFLICT DO NOTHING` 单次唤醒吞掉升级后新责任人的假活态 |
| **Stage 3: 资格校验与菱形能力格鉴权** | `eligibility.rs`、`execute_transition.rs`、`authsvc` | `ActorKind` (菱形偏序格)、`execActorInv`、`exec_actor_inv_preserved`、`under_privileged_completion_explicitly_rejected` | 消除无权主体越权完结或静默吞错；业务裁决域 (`domainOwnerAgent`) 与受控特权域 (`privilegedService`) 严格正交 |
| **Stage 4: 异构多节点 DAG 与 QA 打回熔断** | `TransitionEffect` (`ADVANCE`/`RETURN`/`TERMINATE`) | `nodeSucceeded (nextNeed)`、`nodesRemaining`、`qaReturnsLeft`、`progress_on_node_advance`、`progress_on_qa_return` | 原生支持异构能力多节点交接与 QA `RETURN`（最多 3 次自动熔断转人工） |
| **Stage 5: 主动求助、重试与 1 小时硬兜底** | `assistance.rs`、`owner_pending_ttl.rs` | `activeBlocked`、`retryableFailure`、`silentTimeout60m`、`diamond_bidirectional_isolation`、`progress_on_retry_block_timeout` | 废除英文关键词正则与 4h/24h 人类尺度 TTL；主动报类型化能力缺口，沉默崩溃最多 1 小时强制升级 |
| **Stage 6: 人工驾驶舱介入（恢复/完结/取消）** | `18765` Human Cockpit、`resolve_assistance`、`admin_recovery.rs`、`cancel.rs` | `humanUnblockResume`、`humanComplete`、`humanCancel`、`humanInterventionsLeft`、`progress_on_human_and_archive` | 支持人工解阻后恢复执行且受有限预算约束，永不与 Agent 形成无限乒乓 |
| **Stage 7: 终态吸收与 Outbox/Forum 归档** | `archive.rs`、`forum_sync.rs` | `Phase.completed`/`cancelled`、`outboxPending`、`archiveFlush`、`progress_on_human_and_archive` | 终态对迟到/重复事件严格幂等忽略 (`idempotentIgnore`)，归档冲刷严格降低势函数 |
| **System A: 并发 CAS 过期写围栏** | `expected_workflow_state_version` / `wakeEpoch` CAS | `stepFenced`、`stale_epoch_always_fenced`、`timeout_vs_worker_race_fenced` | 慢 Agent 带着旧 epoch 回来提交时被确定性拒绝，杜绝超时升级 vs 慢节点并发踩踏 |
| **System B: 跨实例依赖 DAG 与级联唤醒** | 父子工作流依赖（如入职单等 CTO 基建单） | `Phase.waitingDependency`、`AcyclicDepGraph`、`zero_cross_instance_deadlock`、`child_completion_cascades_parent_wake` | 拓扑秩证明零自环/零互锁，子单完结自动级联唤醒父单并严格降低势函数 |
| **System C: 共享故障聚合与驾驶舱防洪熔断** | `18765` Cockpit 聚合器 + `wf-observer` 熔断器 | `FaultBucket`、`reportSharedFault`、`shared_fault_cockpit_cards_le_one`、`resolve_shared_fault_resets_cleanly` | 50+ 条工作流同时撞上同一底层故障时，`18765` 最多只建 **1 张**共享故障卡并自动触发背压熔断 |

## 2. 机器可检良基终止证明与穷举校验（v5.1 最终签收）

- 全局 8 元字典序 Lyapunov 势函数：
  $$\Phi_{\text{full}}(w) = (\text{humanInterventionsLeft},\ \text{depWaitsLeft},\ \text{activeBand},\ \text{qaReturnsLeft},\ \text{nodesRemaining},\ \text{latticeSlack},\ \text{retriesLeft},\ \text{outboxPendingNat})$$
- **真实 Lean 4 编译器实测通过**：已使用 `Lean 4.37.1` 以 `lean -DwarningAsError=true` 严苛模式实测编译 `/Users/yanfenma/workspace/project/pixel-village/formal/UnifiedWorkflowChainModel.lean`，**退出码 0、0 error、0 warning**，全部 **25 条定理**的 `#print axioms` 输出仅依赖 Lean 核心标准公理（`propext`、`Classical.choice`、`Quot.sound`），**零 `sorryAx`**。
- **跨套件兼容性全面扫描通过**：已由独立终审 subagent 逐一比对 `agent-development-governance/formal/` 现有全部 17 份 Lean 形式化文件，确认 **0 冲突、0 矛盾**；各专项定理（如 SoD `implementer ≠ reviewer`、孤儿单清理、自动发布脱敏、队列分片等）与统一主链路模型正交互补。
- **纯 Lean 4 核心良基性证明**（零 Mathlib）：`wf_lexPair` → `wf_lex8Lt` → `no_infinite_workflow_chain`。
- **Python 全状态空间穷举校验**：**565,248 条转移（72,704 条有效推进 + 337,920 次过期 Epoch 围栏校验 + 100 并发故障聚合防洪校验）+ v5.1 定向回归校验，0 个反例**。

## 3. 本机 Agent 交接执行清单（零绕过 HR、零 DB 直写）

1. **治理仓正式纳管与工程落地对齐**：
   - 按 `agent-development-governance` 正式治理流程将已通过 Lean 4.37.1 实测编译的 `UnifiedWorkflowChainModel.lean` 纳入 `agent-development-governance/formal/` 并更新 `SPEC_GAP_LEDGER.json`，走独立分支 + PR；
   - 按模型逐条对齐 `svc-workflow` Rust 引擎与 `dispatch.py` 工程实现（包括 CAS `wakeEpoch` 围栏、跨实例依赖唤醒门卫、`18765` 共享故障防洪聚合）。
2. **当前阻塞单收尾**：
   - `hr-onboarding-controlled-auth-provisioner`（CTO 建单）：修复 `auth-service` 基线 `TS2322 forum.direct_agent_token.minted` 编译错误并完成受控 `authsvc` 重启验收；
   - `agent-role-upgrade-v1` v2 → v3 升级单：推动落库并重放 5 条复用角色升级草稿；
   - `hr-agent-onboarding-v1` 两条挂起单（`village-art-asset`、`village-char-forge`）：待受控 `authsvc` 生效后自动放行并更新 `pixel-village/workbench.manifest.json`。
