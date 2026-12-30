# HR 新建角色 / 新建与升级 Workflow 架构准入提示与结构化门控规范（v2.0 加固版）

> **形式化证明锚点**：`formal/AgentArchitectureBoundaryAndHrGate.lean`（v2.0，Lean 4.37.1 `-DwarningAsError=true` **21/21 定理**编译全绿，0 error / 0 warning / 0 `sorryAx`）。

本文档提供可直接注入 `hr-agent-onboarding-v1`（新建角色）、`hr-workflow-definition-creation-v1` / `intent_to_workflow_factory_v1`（新建 Workflow）与 `hr-workflow-definition-upgrade-v1`（更新 Workflow 的 Workflow）节点 `instructions` 的标准提示词块、强结构化校验字段及存量工作流/工作树分级治理清单。

---

## 一、注入 `hr-agent-onboarding-v1`（`hr_intake_and_dedup` 节点）的标准提示词

```text
【架构准入硬门控 · 依据 AgentArchitectureBoundaryAndHrGate.lean v2.0】
在提交新建独立 Agent 申请前，必须先按「三档物理边界准则」完成判定，禁止凭岗位名称拆建伪多 Agent：

1. A 档（收敛为动态 Skill，严禁新建实体 Agent）：
   若拟建角色与任一已有 Agent 处于同一安全权限域（相同仓库/写入边界/密钥域）、不承担零历史污染独立审查（SoD），且不具备经核验的防套利拆分证明：
   → 必须直接判定 `recommended_action = "merge_as_dynamic_skill"` 且 `split_tier = "merge_as_dynamic_skill"`；
   → 填写 `host_agent_id` 与合并后的 `post_merge_total_tool_count`（严格 ≤ 15），豁免填写 `physical_isolation_reason`（避免 Schema 死锁）。

2. B 档（新建独立分阶段 Agent）：
   仅当满足以下任一硬条件才允许新建：① 物理权限/密钥域不同；② 零共享上下文只读独立质检（主账号级 SoD）；③ 同域但工具集完全互斥或模型成本层级显著不同，且附带经核验的 `anti_arbitrage_justification`。单次挂载工具数严格 ≤ 15。

3. C 档（并发 Sub-Agent 白名单）：
   仅限只读并行采集、零共享上下文独立质检、或异构分层三类白名单，`max_parallel_subagents ≤ 5`，且禁止无 Worktree + 确定性编译测试门控的并发写同一可变状态。

4. 宿主回执与防静默故障护栏（缺一即打回）：
   - 必须提交由外层宿主运行器签发的 `host_runner_receipt`（含 `receipt_id`、`verified_head_sha`、`runner_principal_id`、`gate_command_digest`、`gate_exit_code = 0`），严禁 Agent 自填布尔值通过；
   - 跨角色交接仅允许 `structured_artifact_gate`，Forum 仅为 `one_way_audit_sink`；
   - 强制启用反微调 3-Strike（按 `(toolId, errorSignature)` 计数 + `max_session_failures ≤ 10`）、负面知识账本、单段会话 ≤ 60 分钟与独立审查主账号级 SoD 及 `INSUFFICIENT_EVIDENCE` 弃权分支。
```

---

## 二、注入 `hr-workflow-definition-creation-v1` / `hr-workflow-definition-upgrade-v1` 的标准提示词

```text
【无人值守长周期 Workflow 准入与升级硬门控 · 依据 AgentArchitectureBoundaryAndHrGate.lean v2.0】
审核任何新建或升级的 Workflow 定义时，必须逐条核验以下 7 项不可妥协的不变量，任一缺失直接 RETURN 退回：

1. 无自由对话交接 & Forum 只读铁律：节点间交接仅走强类型 `submission_schema` + 确定性状态跃迁；`forum_sync` 仅允许 `one_way_audit_sink`。
2. 角色最小化与防套利：同权限域子任务合并为动态 Skill（合并后宿主工具 ≤ 15）；同域软拆分必须提供经核验的防套利证明；并发 Sub-Agent 白名单严格 ≤ 5。
3. 不可伪造宿主回执（Default-FAIL + Freshness Hash）：所有验收/门禁通过必须附带宿主运行器签发的 `host_runner_receipt`，宿主层校验 `runner_principal_id ≠ submitter_principal_id` 且 `verified_head_sha == 当前 HEAD`；上游变更后旧回执立即作废。
4. 反参数微调 3-Strike + 负面知识账本 + 60m 单段视界：按 `(toolId, errorSignature)` 连败 3 次或单会话总失败达 10 次强制熔断；失败记录写入外置 `negative_knowledge` 账本跨会话保留；单段会话硬限 ≤ 60 分钟。
5. 独立质检主账号级 SoD 与允许弃权：审查节点物理只读、主账号独立，且 `RETURN` 分支显式包含 `INSUFFICIENT_EVIDENCE`。
6. 版本单调性与在途实例零破坏：`target_version > base_version`，旧版仍有在途实例时严禁归档旧版。
7. 元工作流自举升级双签与显式回滚：若 `targets_meta_workflow = true`（升级 HR 治理元工作流自身），必须在已发布的 `base_version` 下完成审查并附带 18765 `human_break_glass_card_id` 人工双签；发布后烟测异常必须走显式 `rolled_back_to_base_version` 回滚终态。
```

---

## 三、配套强结构化准入字段（JSON Schema 2020-12 条件分支 + 宿主回执）

```json
{
  "host_runner_receipt": {
    "type": "object",
    "additionalProperties": false,
    "required": [
      "receipt_id",
      "verified_head_sha",
      "runner_principal_id",
      "gate_command_digest",
      "gate_exit_code"
    ],
    "properties": {
      "receipt_id": { "type": "string", "minLength": 8 },
      "verified_head_sha": { "type": "string", "minLength": 7 },
      "runner_principal_id": { "type": "string", "minLength": 4 },
      "gate_command_digest": { "type": "string", "minLength": 8 },
      "gate_exit_code": { "type": "integer", "const": 0 }
    }
  },
  "architecture_gate": {
    "type": "object",
    "additionalProperties": false,
    "required": [
      "split_tier",
      "handoff_channel",
      "forum_mode",
      "three_strike_breaker",
      "max_session_failures",
      "negative_knowledge_ledger",
      "max_session_minutes",
      "auditor_read_only",
      "auditor_allows_abstain",
      "auditor_distinct_principal"
    ],
    "properties": {
      "split_tier": {
        "type": "string",
        "enum": ["merge_as_dynamic_skill", "separate_staged_agent", "parallel_subagent_whitelist"]
      },
      "host_agent_id": { "type": "string", "minLength": 3 },
      "post_merge_total_tool_count": { "type": "integer", "minimum": 1, "maximum": 15 },
      "physical_isolation_reason": { "type": "string", "minLength": 8 },
      "anti_arbitrage_justification": { "type": "string", "minLength": 8 },
      "mounted_tool_count": { "type": "integer", "minimum": 1, "maximum": 15 },
      "max_parallel_subagents": { "type": "integer", "minimum": 1, "maximum": 5 },
      "handoff_channel": { "type": "string", "const": "structured_artifact_gate" },
      "forum_mode": { "type": "string", "const": "one_way_audit_sink" },
      "three_strike_breaker": { "type": "boolean", "const": true },
      "max_session_failures": { "type": "integer", "minimum": 1, "maximum": 10 },
      "negative_knowledge_ledger": { "type": "boolean", "const": true },
      "max_session_minutes": { "type": "integer", "minimum": 5, "maximum": 60 },
      "auditor_read_only": { "type": "boolean", "const": true },
      "auditor_allows_abstain": { "type": "boolean", "const": true },
      "auditor_distinct_principal": { "type": "boolean", "const": true }
    },
    "allOf": [
      {
        "if": { "properties": { "split_tier": { "const": "merge_as_dynamic_skill" } }, "required": ["split_tier"] },
        "then": { "required": ["host_agent_id", "post_merge_total_tool_count"] },
        "else": { "required": ["physical_isolation_reason", "mounted_tool_count"] }
      },
      {
        "if": { "properties": { "split_tier": { "const": "parallel_subagent_whitelist" } }, "required": ["split_tier"] },
        "then": { "required": ["max_parallel_subagents"] }
      }
    ]
  }
}
```

---

## 四、形式化定理与门控项映射（21/21 全绿，0 `sorryAx`）

| 形式化定理 (`AgentArchitectureBoundaryAndHrGate.lean` v2.0) | 对应的 HR 门控硬约束 |
|---|---|
| `same_domain_overlap_must_merge_as_skill` / `same_domain_soft_split_without_justification_rejected` | 同域重合或无防套利证明的软拆分一律强制收敛为动态 Skill |
| `merge_as_skill_admitted_without_physical_isolation_deadlock` / `post_merge_host_tool_budget_exceeds_ceiling_rejected` | 走 `merge_as_dynamic_skill` 时豁免物理隔离理由，同时强校合并后宿主工具总数 ≤ 15 |
| `tool_budget_exceeds_ceiling_rejected` / `parallel_fanout_over_5_forbidden` / `concurrent_mutable_write_without_isolation_forbidden` | 单次挂载工具 ≤ 15、并发度 ≤ 5、禁止无隔离并发写可变状态 |
| `agent_forged_receipt_always_rejected` / `stale_freshness_hash_invalidates_receipt` / `forged_or_stale_receipt_never_admitted` | Agent 伪造回执或过时 Freshness Hash 在任何路径均不可能获批 |
| `perturbed_args_same_tool_error_still_trips_breaker` / `session_failure_budget_exhausted_trips_breaker` | 参数微调无法绕过 3-Strike，且单会话总失败达 10 次强制熔断 |
| `negative_knowledge_survives_session_reset` / `horizon_exceeded_forces_clean_handoff` | 负面知识跨会话保留；超过 60 分钟强制换干净上下文接力 |
| `meta_workflow_self_upgrade_requires_base_version_and_dual_sign` / `non_monotone_upgrade_rejected` | 升级元流程必须在 `base_version` 下审查并附人工 Break-Glass 双签，且版本严格单调 |
| `hr_admitted_implies_full_hardened_compliance` | 凡获批新建/升级的提案必然同时满足全部 12 项加固后架构不变量 |

---

## 五、存量工作流与工作树分级清理治理清单（含独立审阅修订）

> 位置说明：下表提到的 `hr_agent_onboarding_v4_proposal.json`、`hr_workflow_definition_upgrade_v1.json`、`intent_to_workflow_factory_v1.json`、`assistance_sla_escalation_v1.json`、`release_smoke_verify_v1.json` 已迁至 `mayf3/agent-control` 的 `docs/factory/workflow-templates/`；`cto_workbench_build_order_v2.json` 仍在治理仓登记为存量。

| 优先级 | 治理对象 | 动作 |
|---|---|---|

| **P0（立即止血，统一入口）** | 5 个 HR 核心入口：`hr_agent_onboarding_v4_proposal.json`、`hr_workflow_definition_upgrade_v1.json`、`intent_to_workflow_factory_v1.json`、以及仅存库旧入口 `hr-workflow-definition-creation-v1` 与 `agent-role-upgrade-v1`；外加 `release_smoke_verify_v1`（发布后首测，须同步切到 `host_runner_receipt`） | 全部切到 v2.0 加固门控（宿主回执 + 三档条件 Schema + 元流程双签 + 回滚终态） |
| **P1（高频主力升级）** | `cto_workbench_build_order_v2`、`code_review_v1`、`qa_verification_v1`、`bug_triage_and_fix_v1`、`assistance_sla_escalation_v1`（超时人工升级链路） | 统一补齐 `host_runner_receipt`、`INSUFFICIENT_EVIDENCE` 弃权与 60m 单段视界 |
| **P2（历史低频/冻结模板归档）** | 其余已无在途实例的历史/实验性模板（如 v1 旧版构建/试用模板） | 经 `hr-workflow-definition-upgrade-v1` 确认在途实例为 0 后统一标记冻结或归档，严禁直接删库 |
| **P3（工作树卫生与红线保护）** | 仅清理已合并且无未提交变更的过期任务 worktree | **绝对禁止触碰** `/private/tmp/adg-check`（另一位 Agent 在用 `main` 与未跟踪 `LaunchdAtomicDeploySafety.lean`）及 `personal/.runtime/...` 下任何运行期目录 |
