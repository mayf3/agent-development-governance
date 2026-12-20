# HR 治理与工作台工厂规范集成指南（V1）

## 1. 核心原则：改 `AGENTS.md` 必须走 HR 流程，严禁手工直改

为保证所有 Agent 职责边界清晰、可审计且满足 **HR L4 每周一治理体检的 `AGENTS.md <= 150 行` 硬红线**：

1. **走现成流程**：所有对现有 Agent 的能力新增或职责调整，统一发起 `agent-role-upgrade-v1`（角色定义升级），走完「提交变更 → HR 评估 → CEO 审批 → HR 执行 → CEO 审查 → 验收」六步闭环。
2. **只写短入口，不贴长文档**：`AGENTS.md` 只追加 5–8 行规范入口指针，详细规则沉淀在治理仓库 `docs/` 中，避免撑爆 150 行上限，也避免后续规范迭代时反复修改 `AGENTS.md`。

## 2. CTO 角色定义升级变更单（已就绪）

标准变更单已归档在：`tools/governance/hr-change-requests/cto-workbench-factory-role-upgrade.json`

- **目标流程**：`agent-role-upgrade-v1`
- **目标角色**：`agt_cto-agent`
- **变更类型**：`capability_add`
- **影响文件**：`AGENTS.md`（仅追加 6 行精简入口，指向 `docs/CTO_WORKBENCH_FACTORY_SPEC_V1.md` 与 `packages/workbench-bridge/`）

### 发起方式（二选一）

1. **通过工作流接口直接发起（使用本地环境变量中的访问令牌，不落盘任何密钥）**：
   ```bash
   python3 tools/governance/hr_governance_integration.py --check-proofs --submit
   ```
   （先不加 `--submit` 可做本地校验与预演。）
2. **直接交办给 HR Agent**：把 `tools/governance/hr-change-requests/cto-workbench-factory-role-upgrade.json` 路径发给 HR，让 HR 按 `agent-role-upgrade-v1` 立案流转。

## 3. HR 现有治理的两处轻量升级

### 3.1 每周一 `HR L4 治理层` 增加熔断器只读巡检

`HR L4 治理层` 目前已在巡检观测台（8795 端口的 `/api/runs`、`/api/scheduler`、`/api/t7`）与总门户（18900 端口）。
建议通过 `agent-core` 调度器管理接口（**切勿在 `agent-core` 运行期间直接手改 `scheduler/jobs.json`**），在【工作台接驳】段落追加一条只读检查：

> 同步只读核验观测台 8795 端口的 `/api/circuit-breaker` 接口：若存在 `OPEN/TRIPPED` 熔断或停滞超时项（`stale_running_count > 0`），直接记入本周 L4 治理报告，并按问题归属路由至 `hr-workflow-definition-improvement-v2`（定义缺陷）、CTO（系统故障）或个人工作台（人工裁决）。

### 3.2 `hr-workflow-definition-improvement-v2` 接入 Lean 4 证明门禁

当 HR 通过 `hr-workflow-definition-improvement-v2` 修改任何工作流定义时，在验收节点前运行：

```bash
python3 tools/governance/hr_governance_integration.py --check-proofs
```

确认 `formal/WorkflowSupervision.lean` 与 `formal/WorkbenchFactoryAndLiveness.lean` 保持 `0 sorry`、`0 custom axiom`，确保新改出的工作流定义不会引入死循环、无兜底卡死或绕过人工发布门禁。
