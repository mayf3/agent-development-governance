# 跨工作台与工作流接力互联架构规范 v1.0

- 形式化数学建模与证明 PDF 源码：`docs/rationale/workflow-interconnection/workflow_interconnection_spec.tex`
- 共享底座 SDK（Python + Node ESM 双运行时）：`packages/workbench-bridge/`
- 声明式跨工作流接力路由表：`tools/governance/relay-rules.json`
- Stage 0 离线形式化校验器：`tools/governance/verify_interconnection.py`

## 核心定理摘要
1. **外发安全与零旁路不变性**：所有外发收敛至 `publish (18770)`，执行前强校验未撤销人审批准与实时 SHA-256 摘要，否则 fail-closed 返回 `409`。
2. **接力无风暴与有限终止性**：前向接力图 $G_{\text{fwd}}$ 无环且 $D_{\max} \le 3$，反馈边带冷却窗与周期配额，持久化幂等集 $\mathcal{I}$ 保证精确一次触发。
3. **双向同步最终一致性**：工作台操作先写本地 SQLite Outbox，再由幂等对账器重放，驱动同步偏差势能 $\Phi(t) \to 0$。
4. **血缘完整性与驾驶舱零遗漏**：严格 UAE 校验（`422`）保证血缘图为有根森林；驾驶舱 `18768` 守恒投影三源待办队列。
