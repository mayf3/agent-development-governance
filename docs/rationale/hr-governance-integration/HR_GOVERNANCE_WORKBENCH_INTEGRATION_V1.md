# HR 治理与工作台工厂规范集成指南（V1.1）

## 1. 核心原则：改 `AGENTS.md` 必须走 HR 流程，严禁手工直改

为保证所有 Agent 职责边界清晰、可审计且满足 **HR L4 每周一治理体检的 `AGENTS.md <= 150 行` 硬红线**：

1. **走现成流程**：所有对现有 Agent 的能力新增或职责调整，统一发起 `agent-role-upgrade-v1`（角色定义升级），走完「提交变更 → HR 评估 → CEO 审批 → HR 执行 → CEO 审查 → 验收」六步闭环。
2. **只写短入口，不贴长文档**：`AGENTS.md` 只追加 5–8 行规范入口指针，详细规则沉淀在治理仓库 `docs/` 与 `openclaw-skills/skills/workbench-ops/SKILL.md`（指向 `main` 分支，**禁止硬编码 commit SHA**），避免撑爆 150 行上限，也避免后续规范迭代时反复修改 `AGENTS.md`。

## 2. 已归档的标准治理单据包（`tools/governance/hr-change-requests/`）

所有单据均对齐 `svc-workflow` 冻结建单契约（`domainId`、`definitionVersionId`、`externalReference`、`metadata`、`contextPayload`）：

1. **CTO 角色升级单（已立案）**：`cto-workbench-factory-role-upgrade.json`
   - 在 `agt_cto-agent` 的 `AGENTS.md` 中追加 6 行工作台工厂规范入口（指向 `docs/rationale/workbench-factory/CTO_WORKBENCH_FACTORY_SPEC_V1.md` 与 `packages/workbench-bridge/`）。
2. **7 个业务 Agent 第二轮加固治理包（待按序走 HR 流程）**：`hr-round2-agents-md-hardening-pack.json`
   - 一次性收口独立复核提出的 4 条非阻塞加固项（并与 `openclaw-skills/skills/workbench-ops/SKILL.md` v2.1 保持单一真源）：
     - **R1（Token 操作级防泄漏）**：禁止 `curl -v` / `--trace` 及 `cat`/`echo` 打印 token 到 stdout/stderr 或报错日志；仅运行时静默注入请求头。
     - **R2（18770 端点明确路由与全路径）**：文章走 `/api/releases/build-article`、视频走 `/api/releases/build-video`、通用/播客走 `/api/releases/build`，校验写全 `http://127.0.0.1:18770/api/releases/validate`。
     - **R3（409 门禁终止规则）**：收到 `409 APPROVAL_REQUIRED` 必须立即终止发布并转个人工作台（`18768`）等待人工审批，严禁自动重试或绕过。
     - **R4（角色越权限定 & 去除硬编码 SHA）**：审稿/随想等非发布角色默认不得越权触发 18770 建包；移除硬编码的 `ac4372d`，统一指向 `openclaw-skills` `main` 分支，并把 `agt_podcast-producer-agent` 行数压回 `<= 140`。
3. **`single_platform_dist_v1` 定义修复单（v7 → v8）**：`hr-bip-single-platform-dist-v1-repair.json`
   - 走 `hr_bip_definition_repair_v1`，在 `waiting_authorization` 前补齐 18770 建包与校验前置条件、端点路由、409 终止等待规则及 Lean 4 证明门禁。
4. **每周一 `HR L4 治理层` 熔断巡检补丁**：`hr-l4-circuit-breaker-patch.json`
   - 通过 `agent-core` 调度器管理接口（**切勿在 `agent-core` 运行期间手改 `scheduler/jobs.json`**），在【工作台接驳】追加对观测台 `8795` `/api/circuit-breaker` 与个人工作台 `18768` `/api/human-cockpit/inbox` 的只读巡检。

## 3. 校验与证明门禁命令

```bash
# 本地校验变更单 + Lean 4 证明门禁（0 sorry / 0 custom axiom）+ 冻结契约预演
python3 tools/governance/hr_governance_integration.py --check-proofs

# 使用环境变量令牌真实立案（不落盘任何密钥）
python3 tools/governance/hr_governance_integration.py --check-proofs --submit
```
