# KnowledgeOS 知识沉淀与证据门禁教材工作流规范（V1）

## 1. 定位整合：KnowledgeOS 取代 llm-wiki 成为唯一正式知识真源

- **`knowledgeOS`（V2）**：负责不可变原件入库（`01-Sources`）、AI 候选提取（`08-AI-Generated`）、人工审核门禁（`approve` 绑定内容哈希与行号）、`09-Wiki` 派生编译（源失效自动撤回）、会话经验抽取（`experience`）以及只读 MCP 检索（按 `--access public` 与领域授权）。
  - 本机 Vault 路径：`/Users/<user>/workspace/project/knowledge-vault`
  - 本机状态目录：`/Users/<user>/workspace/project/.knowledge-os-state`
- **`llm-wiki`（8000 端口）**：降级为旧随想只读归档，停止写入新工程复盘或教材素材，存量原件通过 knowledge-os 仓的 `scripts/run_knowledge_os_upgrade.sh`（原在治理仓 `tools/governance/`，已迁出）无损迁入 `knowledgeOS`（默认 `--access local` 保隐私）。

## 2. 4 步“工程实证 → 知识库 → 教材”闭环工作流（防胡编乱造）

1. **实证脱敏入库（`ingest`）**：
   - 每次重大排障、治理闭环、受控冒烟或 Lean 4 证明完成后，脱敏去掉密钥、私密路径与内部单号，调用 `knowledge-os ingest --domain technology --access local` 入库生成候选，绝不直接跳过审核写成教材。
2. **人工审核与编译（`approve` → `wiki sync`）**：
   - 资料所有者在 Obsidian（打开 `knowledge-vault`）或命令行核对候选与出处行号后执行 `knowledge-os approve --reviewer 'owner'`，再跑 `knowledge-os wiki sync` 自动编译 `09-Wiki/<domain>/` 派生页面。
   - 仅确认可对外复用的条目才显式标记 `--access public`。
3. **证据门槛达标才允许生长教材（防空谈门禁）**：
   - 只有当 `knowledgeOS` 的 `09-Wiki` 中某一主题累计 **至少 3 份不同日期的已审核实证原件 + 1 份可运行校验脚本或 Lean 4 证明** 时，才允许 `agt_blog-agent` / `agt_course-community-agent` 通过 `knowledge-os mcp` 只读检索组装教材章节。
   - 教材每一核心结论必须能溯源到 `knowledgeOS` 的来源 ID 与原文行号，禁止无据发散；对外发布继续受 `18770` 的 `409 APPROVAL_REQUIRED` 人工门禁约束。
4. **外部反馈回流**：
   - 教程对外发出后收集的真实读者提问与勘误，作为新原件再次 `ingest` 进 `knowledgeOS` 经人工审核后更新 `09-Wiki`，形成持续滚雪球闭环。

## 3. 一键执行迁移与首批 2026-12-20 实证导入

```bash
bash /Users/<user>/workspace/project/artifacts/knowledge-os-seed-20261220/run_knowledge_os_upgrade.sh
```
