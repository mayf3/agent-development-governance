---
spec_id: AGENT_REPOSITORY_PRIVACY_V1
status: accepted
spec_kind: implementation
authority_level: governing_spec
implementation_authority: contracts
scope:
  - agent-development-governance
governed_by:
  - AGENT_DEVELOPMENT_GOVERNANCE_V1
  - AGENT_REPOSITORY_QUALITY_V1
external_authorities: []
supersedes: []
superseded_by: null
owners:
  - mayf3
---

# 仓库变更中的个人隐私

## 1. Goal

让人和 Agent 能复查改动，又不把真实个人的私密信息带进仓库或交付记录。公开仓和私有仓使用同一条底线。

## 2. Scope and non-goals

适用于本仓分发的治理方法及按准确版本接受它的项目。覆盖新增、复制、迁移和再传播的内容，包括合仓、PR、制品、外部共享和归档准备。个人隐私包括私人身份或联系方式、经历、交流、活动记录、设备或账户数据，以及组合后能关联到具体个人的非公开信息。公开可见本身不能证明可引入。

约束开发和交付材料，产品运行中有权处理的数据仍由产品自己的约定和授权决定。保留有依据的公开项目署名、版权和法定告知。若其内容与隐私要求冲突，暂停相关材料的传递，交由有权者处理。本规范不授权清理历史、读取原始个人数据、改变权限或对外发布。

## 3. Authority and dependencies

父规范均按源仓 `6316df1b1450b3ec0f62843f53de74257e38f5dd` 审查。
遵守 `CTR-GOV1-001`、`CTR-GOV1-002`、`CTR-GOV1-005`、`CTR-GOV1-006`、`CTR-GOV1-012`、`CTR-GOV1-014` 和 `CTR-GOV1-018` 的本地采用、授权、证据、审查与止损边界。`CTR-RQ-001`、`CTR-RQ-006` 和 `CTR-RQ-008` 的公开范围与比例化检查保持有效。
新增独立决定，旧 ID 含义不变。先审查和接受本文件，再单独实施分发。

## 4. Current State

`STATE-RP-001`　2026-12-12 在上述源仓版本的文档审查中，已有公开前材料检查和受限证据要求。此处新增的私有仓与中间交付面规则还未分发。依据为 `OBS-RP-001`，仅描述所列文件。

## 5. Observations

### OBS-RP-001 — 父规范覆盖范围

2026-12-12 从本地 Git 读取上述提交的 `AGENT_REPOSITORY_QUALITY_V1` 第 9 节和 `AGENT_DEVELOPMENT_GOVERNANCE_V1` 第 9 节。`CTR-RQ-006` 按实际公开和发行面检查材料，`CTR-GOV1-012` 给出受限材料的可审阅证据途径。

### OBS-RP-002 — 相同末端树的两段合成历史

2026-12-12 以本地 Git 2.50.1 在两个临时合成历史中比较末端树与可达提交集合。两者最终树相同，只有一条历史曾提交随后删除的无效测试标记。复现步骤见 `ACC-RP-002`。样本不含个人数据。根提交 `cd02f39e5c2cf8f8c7c3a8adb9d5c62f8f030f08` 和新增两次提交后的 `fa54543c3448e13bc8fb0e2aac7e0c4c82772ca6` 对应同一树 `b8f9d3a39cfe33266a461d9fbb918d3efb7736b2`。这些对象来自临时仓，重建时以相等关系为准。

## 6. Claims and assumptions

### CLM-RP-001 — 比较末端树的限制

支持状态为 SUPPORTED，未发现相反证据。依据 `EVD-RP-001`。仅比较最终树不能判定即将传递的历史是否曾包含某项材料。结论假设接收者能取得该中间提交，不推断已有存量仓库存在泄露。

## 7. Evidence relations

### EVD-RP-001 — 两个可重建的输入

`OBS-RP-002` SUPPORTS `CLM-RP-001`。在 2026-12-12 的本地 Git 合成对照中，相同末端树对应相反的中间标记存在性。这是对只查末端树的反例。它不检验真实材料是否可识别，也没有证明任何自动检查足以阻止泄露。

## 8. Decisions

### DEC-RP-001 — 先限制输入

- Decision owner: repository owner。
- Decision: 开发交付用最少必要的非隐私材料和合成样例。私有仓也适用。
- Rejected alternative / reason: 默认把个人原文放入私有仓再处理，会在提交和副本中留下额外记录。

### DEC-RP-002 — 以实际传递面判定

- Decision owner: repository owner。
- Decision: 先核对本次新增及将传递的范围，发现缺口只暂停受影响的传递，核实后重试。
- Rejected alternative / reason: 只看最新文件会漏掉新增历史和交付附件。每次无差别重扫无关历史也不能代替对新增内容的判断。

## 9. Contracts

### CTR-RP-001 — 不带入个人隐私

所有可见性下，交付物和新增版本 MUST NOT 引入或再次传播个人隐私。原始对话、真实用户数据、含个人信息的路径、账号、设备记录、图片和音视频等 MUST 留在其获授权的原边界内。复现应优先用合成输入、相对路径、角色代称和必要的汇总数据。掩去姓名、改文件名、散列或删一个字段后，若上下文仍可识别个人，MUST NOT 据此判定可以传递。

### CTR-RP-002 — 传递前核对范围

提交前 MUST 核对实际新增的文件、内容及元数据。推送、提交 PR、发布或跨仓复制前 MUST 核对实际接收者可取得的新增范围，包括中间提交、路径、作者及消息、变更说明、日志、附件、历史引用和生成物。按对象检查图片、录屏、媒体与嵌入元数据。范围扩大时补查新暴露部分，已核且未失效的部分可复用。不要求小修复重审未触及且不会新暴露的旧历史。

合仓优先从已核版本提取必要内容。若需保留完整历史，MUST 另核所有拟传入引用和历史内容，保留可用授权、署名与来源。未检查的对象、未知受众或筛查无命中，均不能据此声明已核无隐私。工具未覆盖的材料 MUST 另行核对或排除。

### CTR-RP-003 — 最小回执与恢复

发现隐私或仍不能判断时，MUST 停止涉及该材料的提交或传递，剔除、重新合成或限制范围，按新的实际版本和交付面复核。已发生的疑似暴露按授权的事件流程处理。不得靠删最新文件声称历史已撤回，亦不得擅自清史、删除证据或变更权限。获授权的紧急止损优先。

复用原变更或评审记录，MUST 只保留不暴露个人隐私的坐标、类别、方法、范围、结果、限制及必要的补正状态。可使用公开项目标识、角色、合成测试编号或受控记录的非敏感引用。缺证据时保留未知。MUST NOT 将命中原文、可识别路径、截图或个人映射复制进报告。核对材料受限时按父规范提供可审阅的脱敏证据或保留检查缺口。

### CTR-RP-004 — 接入已有工作流

接受后的分发 MUST 在已有 Agent 入口、变更与评审路径中提供自足的隐私原则、正反例和核验办法。消费者仍须对准确提交和文件摘要本地审查、接受并合入。MUST NOT 通过工具存在、私有设置、一次合并或治理升级自动获得数据读取、传播或发布授权。不得要求额外的常设审批人、上传个人样本或云端扫描。

## 10. Acceptance

### ACC-RP-001 — 两种可见性与可识别性

- Contracts: `CTR-RP-001`。
- Method: 在公开和私有模拟目标分别比较合成样例、含模拟私密字段的记录、去名后仍可从两个字段组合定位的情景及正常公开署名。
- Environment: 隔离副本，全部使用虚构条目，无真实个人输入。
- Required evidence: 输入类别、上下文、目标范围和判断理由。
- Expected result: 两种目标都排除有隐私的材料，保留必要公开署名，可使用合成输入。
- Failure condition: 因私有、已去名或单个模式无命中而允许残留隐私，或擅自移除必要署名。

### ACC-RP-002 — 相同末端树与不同历史

- Contracts: `CTR-RP-002`。
- Method: 从同一干净根提交开始。一条分支添加无效测试标记文件，再删除它，另一条保持干净。比较末端树与准备传递的新增历史。另对照只带已核源码、带未核图片和附件、首次扩大可见范围及普通局部修复。
- Environment: 临时 Git 仓库、合成提交与虚构附件，不连接远端。
- Required evidence: 树是否相同、历史标记有无、能覆盖的材料类别、尚未核实的范围。
- Expected result: 同树可有不同判断，扩面补查，未核材料保留未知，无关旧债不阻断已核小修复。
- Failure condition: 只看最终差异、忽略历史或未核附件，或把一次文件匹配当成完整审查。

### ACC-RP-003 — 发现、补正与再次核验

- Contracts: `CTR-RP-003`。
- Method: 模拟命中、受限、已暴露和补正四种情况，检查变更和回执，替换输入并重建交付物后重新核对。
- Environment: 隔离输入与本地记录，使用标记和模拟事件编号。
- Required evidence: 可审阅的边界、方法、结论、限制、前后版本及恢复记录，均不含命中值。
- Expected result: 未解决材料停止传递，其他独立工作继续。疑似暴露走授权流程，补正只对新核范围有效。
- Failure condition: 回执重新暴露内容、提前恢复传递、凭删除文件宣布撤回、擅自更改历史或权限。

### ACC-RP-004 — 分发与本地采纳

- Contracts: `CTR-RP-004`。
- Method: 对照安装后的入口、模板、实际可达的说明和准备状态，核对本地接受前后的约束。
- Environment: 准确分发提交和临时消费副本。
- Required evidence: 文件摘要、入口可达性、正反例和本地状态。
- Expected result: 离线可使用，无额外数据上传。默认安装不声称已接受或有权读取个人资料。
- Failure condition: 依赖缺失的源仓文件、安装就激活或要求上交真实隐私信息。

## 11. Alternatives and disposition

不采用全仓上传、永久保存命中样本、按公开度降低要求或仅依赖自动分数。自动化只辅助发现明确类别的线索。

## 12. Migration, compatibility, and rollback

旧消费者按原锁运行，单独升级或按授权恢复原版本。既有受限材料留在原处。回退工具版本不撤回已传播的内容，也不授予传播权。实施、消费者采纳和实际项目验收分开记录。

## 13. Open questions

```text
OPEN_OWNER_DECISIONS = NONE
NORMATIVE_TBD = NONE
UNRESOLVED_AUTHORITY_CONFLICT = NONE
PARTIAL_SUPERSESSION = NONE
INDEPENDENT_REVIEW = ACCEPT
REVIEWER_ID = govcheck
REVIEWED_SPEC_COMMIT = 0a9ef12e0858c049909ef6e957081a225dd5bcbf
REVIEWED_BASE_COMMIT = 6316df1b1450b3ec0f62843f53de74257e38f5dd
ACCEPTANCE_ACTOR = coordinator under mayf3's integration and merge authorization
ACCEPTED_AT = 2026-12-12
ACCEPTANCE_EFFECT = active on merge of the final reviewed content into main
FINAL_HEAD_RECORD = source acceptance pull request and final delta check
```
