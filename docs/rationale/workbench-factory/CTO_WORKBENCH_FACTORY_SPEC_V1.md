# CTO 工作台开发与改善规范（Workbench Factory Spec V1）

> **用途**：给 CTO Agent（及所有参与新建或改善工作台的工作流）的强制准入标准。
> **机器验证证明**：`formal/WorkbenchFactoryAndLiveness.lean`（Lean 4.37.1 编译通过，零 `sorry`）
> **共享底座**：`packages/workbench-bridge/`（Python + Node ESM 双语言，零外部依赖）

## 一、新建工作台 & 改善旧工作台的 8 条强制准入门禁

1. **只允许本机访问**：服务只能监听 `127.0.0.1` 或 `localhost`，绝不暴露公网端口。
2. **必须继承共享底座**：通过 `packages/workbench-bridge/sync_bridge.py` 同步底座代码并生成 `workbench-bridge.lock.json`，自带统一投递信封与本地发件箱（断网/重启不丢件）。
3. **必须提供健康检查接口**：暴露 `GET /api/health`，并在 `workbench.manifest.json` 登记，让监控看板（`8795`）能自动发现。
4. **必须自带自动化契约测试**：至少覆盖“正常执行、非法参数拦截、重复提交幂等”三类测试。
5. **绝不绕过人工审批门禁**：涉及对外发布或不可逆操作，只能把成品包送进发布台（`18770`）等待人工批准，严禁直连外部平台自动公开发布。
6. **必须在独立工作树开发**：使用 `git worktree` 隔离开发和验证，不直接污染正在运行的 `main` 目录。
7. **不退化原则（回归全绿）**：改善旧工作台时，必须跑通原有全部测试，确保新功能不会把旧功能改坏。
8. **必须接入统一视觉设计系统（`mayf3-visual-system`）**：通过 `/Users/yanfenma/workspace/project/mayf3-visual-system/tools/sync-consumer.py` 同步静态视觉资产并生成 `visual-system.lock.json`（锁定 `repository = "mayf3-visual-system"` 与 `manifestSha256`），前端页面必须启用 `body.mf-theme-seaside` 及 `--mf-*` 设计变量，并在 `workbench.manifest.json` 登记 `alignment = "aligned"`，严禁手写脱离规范的孤立内联样式。交付前必须跑通机器门禁：`python3 tools/governance/check_workbench_compliance.py <工作台仓库路径>`。

## 二、防卡死与“绝不会无人救援”保底机制（Watchdog Liveness）

1. **独立看门狗定时巡检**：由 macOS `launchd` 独立拉起，不依赖工作流引擎自身存活。
2. **心跳超时必抓僵尸**：运行中任务一旦超过租约心跳时间没有进展，下一轮巡检必然被标记为已卡死。
3. **有限次自动救援 → 救不了必找主人**：自动救援最多 3 次；连救援过程本身超时也会被下一轮抓回；超次后强制推入个人工作台（`18768`）统一待办收件箱，绝不静默死掉。
