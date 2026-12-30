# 治理闭环、协助单防饥饿、职责分离与配置守恒规范（V1）

本规范与 `formal/GovernanceClosureAndSoD.lean`（Lean 4.37.1 机器验证通过，0 sorry、0 自定义公理）一一对应，专门兜底 2026-12-20 真实治理实战中暴露出的 4 个侧边盲区。

## 1. 协助单防饥饿（元流程防连环卡死）

- **真实背景**：业务单/治理单向 HR 发起协助单后，若 HR 会话长时间未响应（如 `content-ops` 协助单等待超过 5.8 小时），如果协助单本身没有独立 SLA 超时与自动升级通道，就会演变成“被救者在等救护车、救护车自己堵在路上”的连环死锁。
- **形式化定理**：`offline_step_decreases_potential`、`offline_resolver_forces_human_escalation`、`assistance_case_bounded_wait`。
- **落地硬规则**：每张协助单必须带有独立等待上限（默认 `slaHours > 0`）；巡检时钟每推进一次，剩余等待预算严格递减；超时后即使目标解锁者完全离线，也必须强制升级为 `HUMAN_REQUIRED` 落入个人工作台人工队列，绝不允许无限期停留在 `OPEN`。

## 2. 职责分离与受限代理（防写者自审 / 越权转包）

- **真实背景**：独立复核指出，如果回执未披露修改者与验收者身份，就无法排除“写者自审”；同时跨业务单代理修订必须受控，不能无限转授。
- **形式化定理**：`no_self_approval`、`delegation_is_non_transitive`、`delegated_closure_enforces_scope_and_sod`。
- **落地硬规则**：
  1. 任何治理单闭环，实际修改者（`effectiveAuthor`）与审查/验收者（`reviewer`）必须严格不同。
  2. 代理操作必须持有有效、范围匹配的授权记录，且代理层级上限为 1（不可二次转包）。
  3. 即使在合法代理下，受托修改者依然不得兼任该单的审查/验收者。

## 3. 跨接口契约指纹对齐与禁止硬编码技能 SHA（防静默 422 漂移）

- **真实背景**：提交脚本若发送旧契约字段（如 `{definitionKey, input}`）会被 `svc-workflow` 冻结契约直接 422 拒掉；7 个 Agent 若硬编码技能提交号（如 `ac4372d`），技能一升级就会产生指针漂移。
- **形式化定理**：`contract_preflight_prevents_422`、`freshness_gate_forbids_pinned_sha`。
- **落地硬规则**：发单前必须过契约指纹预检（核对 `domainId`、`definitionVersionId`、`contextPayload` 等冻结字段）；Agent 指令引用公共技能必须指向规范主分支（`openclaw-skills` `main`），禁止硬编码具体 commit SHA。

## 4. `AGENTS.md` 瘦身语义守恒（≤ 150 行且零规则丢失）

- **真实背景**：为守住 HR L4 每周一 `AGENTS.md <= 150 行` 红线，需要将长规范抽到 `openclaw-skills/skills/workbench-ops/SKILL.md`（如 `daily-thought` 247→36 行、`podcast-producer` 144→≤140 行）。
- **形式化定理**：`compression_preserves_hygiene_and_invariants`、`offloading_rule_to_shared_skill_preserves_semantics`。
- **落地硬规则**：任何 `AGENTS.md` 瘦身必须同时满足：① 本地行数 `<= 150`；② 必备安全红线集合（人工门禁、禁回显密钥、端点路由、职责边界）在「本地 `AGENTS.md` ∪ 引用 `SKILL.md`」中一条都不能少。

## 5. 立即验证命令（无需等待次日自然窗口）

```bash
# 1. 运行三份 Lean 4 证明门禁 + 全部治理单测
python3 -m unittest tests/test_hr_governance_integration.py -v
python3 tools/governance/hr_governance_integration.py --check-proofs

# 2. 立即执行 18770 受控 NON_BUSINESS_TEST 冒烟 + 8795/18768 只读健康核验（零密钥回显、零外发）
python3 tools/governance/verify_publish_18770_smoke.py
```
