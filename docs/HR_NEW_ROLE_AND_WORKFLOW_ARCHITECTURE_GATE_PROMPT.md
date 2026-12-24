# HR 新建角色 / 新建 Workflow 架构准入提示与结构化门控规范

> **形式化证明锚点**：`formal/AgentArchitectureBoundaryAndHrGate.lean`（Lean 4.37.1 `-DwarningAsError=true` 15/15 定理编译全绿，0 error / 0 warning / 0 `sorryAx`，兼容 Lean 4.19.0）。

本文档提供可直接注入 `hr-agent-onboarding-v1`（新建角色）与 `hr-workflow-definition-creation-v1` / `intent_to_workflow_factory_v1`（新建 Workflow）节点 `instructions` 的标准提示词块及强结构化校验字段，防止同权限域伪多 Agent 膨胀、自由聊天漂移与静默失败。

---

## 一、注入 `hr-agent-onboarding-v1`（`hr_intake_and_dedup` 节点）的标准提示词

```text
【架构准入硬门控 · 依据 AgentArchitectureBoundaryAndHrGate.lean】
在提交新建独立 Agent 申请前，你必须先按「三档物理边界准则」完成判定，禁止凭岗位名称拆建伪多 Agent：

1. 先判是否应合并为动态 Skill（A 档，严禁新建实体 Agent）：
   若拟建角色与任一已有 Agent 满足以下全部条件：
   - 处于同一安全权限域（相同仓库/写入边界/密钥域）
   - 核心工具集重合（非互斥工具域）
   - 不承担零历史污染的独立质量审查（SoD）
   - 不需要显著不同的模型成本/能力等级
   → 必须直接判定 `recommended_action = "merge_as_dynamic_skill"`，拒绝新建独立 Agent，改为向已有同域 Agent 挂载动态 Skill（且单次挂载工具总数严格 ≤ 15）。

2. 仅当满足以下任一物理/信息隔离硬条件，才允许走 B 档新建独立分阶段 Agent：
   - 安全权限或密钥必须物理隔离（如“写代码”与“线上发布密钥”分离）
   - 工具集与知识库/记忆几乎不重合
   - 需要零共享上下文、只读权限的独立质检/审计（SoD）
   - 确定性比例与模型成本等级完全不同

3. 若允许新建，必须同时声明交接与护栏契约（缺一即打回）：
   - 跨角色交接只能走确定性状态机 + 结构化硬产物（PR / Commit SHA / JSON），严禁自由自然语言群聊或通过 Forum 互相协商（Forum 仅为单向只读审计流）。
   - 单次挂载工具数 ≤ 15；单段无人值守会话时长硬限 ≤ 60 分钟。
```

---

## 二、注入 `hr-workflow-definition-creation-v1`（新建 Workflow 模板审核节点）的标准提示词

```text
【无人值守长周期 Workflow 准入硬门控 · 依据 AgentArchitectureBoundaryAndHrGate.lean】
审核任何新提交的 Workflow 定义（或版本升级）时，必须逐条核验以下 6 项不可妥协的不变量，任一缺失直接 RETURN 退回：

1. 无自由对话交接 & Forum 只读铁律：
   - 节点间交接必须通过强类型 `submission_schema` + 确定性状态跃迁，禁止自由对话协商。
   - `forum_sync` 仅允许作为单向审计事件流（`oneWayAuditSink`），禁止任何节点把 Forum 帖子当作协作输入。
2. 角色最小化原则：
   - 同权限域子任务（如前端/后端/美术/配置）必须由同一构建 Agent 挂载不同动态 Skill 完成，禁止拆成多个同域串行或群聊 Agent。
   - 并发 Sub-Agent 仅限只读采集、零共享上下文独立质检、或异构分层三类白名单，并发度 ≤ 5；禁止无 Worktree + 编译单测门控的并发写同一可变状态。
3. Default-FAIL 客观验收：
   - 所有验收条目初始 `passes = false`，只能由外层宿主运行确定性测试/构建/回读断言后写入 `true`，严禁 Agent 自评通过。
4. 新鲜度哈希（Freshness Hash）：
   - 验收绿灯必须绑定源码/数据快照哈希（如 `head_commit_sha`）；上游一旦变更，旧绿灯立即作废。
5. 3-Strike 指纹断路器 + 负面知识账本 + 60 分钟单段视界：
   - 同一 `(tool_name, canonical_args_hash)` 连续失败 3 次强制熔断转阻塞；
   - 失败指纹与原因写入外置 `negative_knowledge` 账本，跨干净会话只读透传；
   - 单次 Agent 会话硬限 ≤ 60 分钟，超时落盘换新上下文接力。
6. 独立质检 SoD 与允许弃权：
   - QA / 审查节点必须物理只读（无业务代码写权限），且 `submission_schema` 必须显式包含 `INSUFFICIENT_EVIDENCE` 弃权分支，不得强迫二选一。
```

---

## 三、配套强结构化准入字段（可直接并入 HR 流程 `submission_schema`）

```json
{
  "architecture_gate": {
    "type": "object",
    "additionalProperties": false,
    "required": [
      "split_tier",
      "physical_isolation_reason",
      "mounted_tool_count",
      "handoff_channel",
      "forum_mode",
      "default_fail_host_gate",
      "freshness_hash_bound",
      "three_strike_breaker",
      "negative_knowledge_ledger",
      "max_session_minutes",
      "auditor_read_only",
      "auditor_allows_abstain"
    ],
    "properties": {
      "split_tier": {
        "type": "string",
        "enum": ["merge_as_dynamic_skill", "separate_staged_agent", "parallel_subagent_whitelist"]
      },
      "physical_isolation_reason": { "type": "string", "minLength": 4 },
      "mounted_tool_count": { "type": "integer", "minimum": 1, "maximum": 15 },
      "handoff_channel": { "type": "string", "const": "structured_artifact_gate" },
      "forum_mode": { "type": "string", "const": "one_way_audit_sink" },
      "default_fail_host_gate": { "type": "boolean", "const": true },
      "freshness_hash_bound": { "type": "boolean", "const": true },
      "three_strike_breaker": { "type": "boolean", "const": true },
      "negative_knowledge_ledger": { "type": "boolean", "const": true },
      "max_session_minutes": { "type": "integer", "minimum": 5, "maximum": 60 },
      "auditor_read_only": { "type": "boolean", "const": true },
      "auditor_allows_abstain": { "type": "boolean", "const": true }
    }
  }
}
```

## 四、定理与门控项一一映射

| 形式化定理 (`AgentArchitectureBoundaryAndHrGate.lean`) | 对应的 HR 门控硬约束 |
|---|---|
| `same_domain_overlap_must_merge_as_skill` / `same_domain_proposal_redirected_to_dynamic_skill` | 同安全域、工具重合、非独立审计的申请一律拒建实体 Agent，重定向为动态 Skill |
| `tool_budget_exceeds_ceiling_rejected` | 单次挂载工具总数 > 15 直接拒批 |
| `concurrent_mutable_write_without_isolation_forbidden` | 无 Worktree/门控隔离的并发写入同一可变状态直接禁止 |
| `agent_self_claim_never_flips_passes` | Agent 自评永远无法翻转 `passes = true`（Default-FAIL） |
| `stale_freshness_hash_invalidates_pass` | 代码快照哈希漂移后旧验收绿灯自动失效 |
| `three_strike_fingerprint_trips_breaker` | 同一工具+规范参数哈希连败 3 次强制熔断 |
| `negative_knowledge_survives_session_reset` | 会话销毁重置上下文后负面知识账本严格保留并拦截重复踩坑 |
| `horizon_exceeded_forces_clean_handoff` | 单段会话超过 60 分钟强制换干净上下文接力 |
| `forum_coordination_forbidden` / `free_chat_or_forum_handoff_always_rejected` | 严禁自由对话或共享论坛协作交接 |
| `hr_admitted_implies_full_compliance` | 凡通过 `evaluateHrProposal = .admit` 的提案必然同时满足全部 11 项架构不变量 |
