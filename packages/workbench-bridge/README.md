# workbench-bridge (Shared Workbench Interconnection Base SDK v1.0)

零外部依赖的双运行时（Python + Node ESM）共享工作台互联底座。所有本地工作台通过继承或固定副本同步即可自动获得：

1. **UAE 统一产物信封（Theorem 4）**：标准血缘 + 规范化 SHA-256 摘要 + 本地深链校验（HTTP 422）。
2. **事务型 Outbox + 幂等对账器（Theorem 3）**：进程崩溃恢复后自动驱动同步偏差势能 $\Phi(t) \to 0$。
3. **声明式工作流接力器（Theorem 2）**：前向 DAG 无环校验、$D_{\max}\le 3$、精确一次幂等集 $\mathcal{I}$、Shadow Dry-Run 模式。
4. **发布中心（18770）自动鉴权客户端（Theorem 1）**：自动读取本地 token 消除 401，永不绕过 409 人工审批门。
