---
spec_id: AGENT_HISTORICAL_PREDECESSOR_V1
status: superseded
spec_kind: implementation
authority_level: governing_spec
implementation_authority: contracts
scope:
  - agent-development-governance
governed_by:
  - AGENT_DEVELOPMENT_GOVERNANCE_V1
external_authorities: []
supersedes: []
superseded_by: AGENT_HISTORICAL_PREDECESSOR_V2
owners:
  - mayf3
---

# 核验一份旧格式前驱的整份替代

## 1. Goal

让采用本规则的仓库用原始 Git 文件核验一条历史替代关系。提案阶段保留前驱，接受阶段一次完成双向引用。两者都能识别对旧正文的单字节改动。

## 2. Scope and non-goals

只覆盖第 9 节的一对文件。仅规范治理源分发的只读检查行为。无批量迁移、自动修正、权限变更、历史重写、消费者规范接受或上线。既有 JSON 校验入口、通用格式和已登记的格式纠正规则保持原义。

## 3. Authority and dependencies

以治理源 `83844d16a6250351b0f15bb68a8c82f5402b0453` 为基线。遵守父规范 `CTR-GOV1-001`、`CTR-GOV1-002`、`CTR-GOV1-004`、`CTR-GOV1-009`、`CTR-GOV1-014` 和 `CTR-GOV1-017` 的本地采用、原义不变、整份替代、先审规范和独立复核要求。新增历史来源核验，不替代父规范。消费者文件仅供定位证据，接受者和产品规则仍由该仓决定。本文经独立复核、授权接受并合入治理源主干后，方可另行实现分发。

## 4. Current State

`STATE-HP-001`　截至 2026-12-29T12:42:03Z，当前工具无法验证本例的原始前驱。范围仅限 `OBS-HP-001` 的本地 Git 对象与 Python 进程。

## 5. Observations

`OBS-HP-001`　在上述时刻以 macOS、Python 3.14 和基线的 `.agents/tools/validate_spec_transition.py` 核对第 9 节接受提交与 Core 主干快照 `88263858e461a236b278437c9b89fb4b995da296`。两版前驱字节相同。对原前言与提案（文件 SHA-256 为 `42b4362ff4dc547e6b3626eb52fd925de7d599ddfe270bba79f8c9c7e3d75593`）调用 `validate_transition`，缺少两项数组和基线治理身份。仅模拟退役和接受仍报基线治理身份缺失。模拟未改变文件。

## 6. Claims and assumptions

`CLM-HP-001`　SUPPORTED，依据 `EVD-HP-001`。现有格式纠正无法证明这一前驱的历史身份。未见相反证据。原件一致只能证明内容相同，授权来源仍需消费者核实。

## 7. Evidence relations

`EVD-HP-001`　`OBS-HP-001` 支持 `CLM-HP-001`。同一基线的转换器第 58–65、116、136、263–287 行只允许特定畸形引用纠正，缺失字段不满足条件。证据限于旧工具的拒绝行为，未验证新工具或任何消费者接受。

## 8. Decisions

`DEC-HP-001`　由治理源维护者裁定仅允许下述固定原件的身份经本地明确认可后参与原有生命周期检查。使用独立的原件核验路径，保留旧接口全部拒绝条件。排除 `ALT-HP-001`，因为补造历史元数据会使证据失真。

## 9. Contracts

### CTR-HP-001 — 固定原件与本地认可

唯一登记如下。摘要均为完整 Git blob 内容的 SHA-256，包含换行。两份文件路径均为 `docs/specs/<spec_id>.md`。

```text
repository = mayf3/dsh-agent-core
predecessor = AGENT_CORE_TRUSTED_NATIVE_TOOL_POLICY_V1
successor = AGENT_CORE_TRUSTED_NATIVE_TOOL_POLICY_V2
original_commit = 575782d712df9171a1d3e13398b846204a92b07a
original_sha256 = b4ccc66b718467dc219c678180c4410a3ab9a8dbb28c576cd179a9ac09c72b1b
retired_sha256 = e3122eabdf424d6652e1422fd1d9cd8d475b3412dd51b172b9b4b5a9e2064c86
```

启用前，消费者有权维护者必须在独立审查且已合入权威分支的本地采用记录中明确认可本登记、旧接受来源及其治理身份，绑定分发提交和文件摘要。消费者的受信审查入口须独立核准仓库来源、权威基线、候选提交及采用记录，由检查器绑定这组坐标，核实基线已采用该分发、检查器一致且原接受提交属于基线历史。不能以远端名称、调用者提供的 JSON、参数、工作树或候选新增的授权代替。缺失、不明、冲突或过期均拒绝。

检查器必须直接读取指定的完整基线与候选提交及原接受提交，固定路径、普通文件模式 `100644` 和原始字节，不跟随替换对象。原接受文件必须命中原摘要。必须拒绝文件缺失、错位、重复身份或前言歧义。不得从散列推断许可。

### CTR-HP-002 — 仅核验一条历史边

允许的状态对只有下列三行。A 为原摘要，R 为仅把首部 `status: accepted` 一行换成 `status: superseded` 和紧随的 `superseded_by: AGENT_CORE_TRUSTED_NATIVE_TOOL_POLICY_V2` 两行并命中退役摘要。有后继时须具备完整当前格式，且仅替代登记的前驱。所有行仍执行原有的不可变性、关系、闭环和无环检查。

| 基线前驱及后继 | 候选前驱及后继 | 含义 |
|---|---|---|
| A，后继缺席或 proposed | A，proposed | 仅评审，禁止提前反向引用 |
| A，后继缺席或 proposed | R，accepted | 仅允许同一次纯文档变更完成整份替代 |
| R，accepted | R，原 accepted 文件逐字节不变 | 仅核对历史，不再激活 |

仅对核准的 A/R 在该边校验中以原件证明治理身份，允许前驱原有的缺字段。原件不存在的父级和替代关系保持未知，不向原件、通用输入或输出补字段。后继、其他文件和其他边没有例外，任何额外替代者、循环、反向激活或不在表中的转换均拒绝。工具只读，可重复验证同一提交对，不签发接受。第二行的合并仍须按父规范核实独立语义评审、授权人接受、最终提交及生命周期差异复核。

### CTR-HP-003 — 可复核的分发

沿用现有分发、完整性和版本机制。旧 JSON 接口、单件 schema 和格式纠正路径均不得扩大。新路径失败须返回非零，成功只表示该次结构核验通过。给出仓库、分发及采用坐标、两个提交、文件摘要、所验状态对和结果或可用的拒绝原因，禁止输出正文、私人路径或凭据。

## 10. Acceptance

### ACC-HP-001 — 来源和身份

- Contracts: `CTR-HP-001`
- Method: 用受权消费者原件核对基线，逐次更换仓、路径、模式、历史归属、原件字节、采用来源、分发摘要，另测替换对象、浅历史缺件、重复身份、仅候选授权和仅 JSON 输入。
- Environment: 固定分发及本地采用提交的只读 Git 副本。未采用时仅可用隔离合成样本测实现，不能据此签署实际采用。
- Required evidence: 原件摘要、精确提交、授权复核及各次退出结果。
- Expected result: 仅完整匹配才进入状态核验。
- Failure condition: 无法区分错仓、缺件、授权缺失或伪造原件。

### ACC-HP-002 — 状态穷举

- Contracts: `CTR-HP-002`
- Method: 前驱取缺席、A、R、篡改，后继取缺席、proposed、accepted、superseded，穷举基线与候选组合。另测提前退役、缺反链、改正文、同 ID 改义、附加前驱、双后继、循环及夹带非文档修改。
- Environment: 同一受审版本的隔离 Git 提交对及现有转换器。
- Required evidence: 每对状态的预期、实测与原件差异，独立复核接受时的语义及最终提交。
- Expected result: 只有表内且满足全部约束的组合通过，原件及历史接受信息不变。
- Failure condition: 合法路径受阻、表外转换通过或工具代替人工接受。

### ACC-HP-003 — 兼容与回执

- Contracts: `CTR-HP-003`
- Method: 在改前和改后的分发上对照旧命令、格式纠正及其他规范正反例，重试相同输入，核对输出及文件树。
- Environment: 干净的治理源与固定消费副本。
- Required evidence: 版本、清单、原生测试与消费回执、进程结果及前后摘要。
- Expected result: 旧路径结果保持，历史核验可重复且只读。分发通过原有完整性检查。
- Failure condition: 旧拒绝变放行、泄露原件、缺少坐标或出现写操作。

## 11. Alternatives and disposition

`ALT-HP-001`　拒绝在旧规范原文补齐治理字段、放松通用 schema 或加入调用方可选的跳过开关。依据 `CLM-HP-001`，这些路径都无法保留原接受时的事实。

## 12. Migration, compatibility, and rollback

本提案不改分发。另行实现并发布新版本后，消费者仍须独立采用。使用前撤回完整采用变更即可沿用原检查。完成退役后保留历史双向引用，回退工具不能复活前驱。若旧工具无法核验则停止相关变更并恢复已验证的分发。无自动回填或紧急放宽。

## 13. Open questions

无待定规则。是否接受本规范由治理源有权维护者裁定。消费者采用、接受后继及生产操作均不在本提案内。
