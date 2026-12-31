---
spec_id: AGENT_REPOSITORY_SCOPE_V2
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
supersedes:
  - AGENT_REPOSITORY_SCOPE_V1
superseded_by: null
owners:
  - mayf3
---

# AGENT_REPOSITORY_SCOPE_V2

仓库职权与文档归位。**accepted**，整部取代 `AGENT_REPOSITORY_SCOPE_V1`，本次接受的完整内容合入主线时生效。本变更只改文档：检查器、协议、模型与测试在 V2 接受入主线之后以 `REUSE` 单独实现（docs-first），再之后本仓才能退役已经清空的受检位置。

## 1. Goal

让每个仓库写清楚自己是什么项目、只服务哪些职责，并让仓里的每个单元和每份文档都能正向归到这份说明上，使职权只能通过显式、经评审的修订增长，而不是靠一次次局部合理的"放这儿最顺手"膨胀。

## 2. Scope and non-goals

适用于本仓及按准确版本采用本规范的消费仓的目录结构：仓根、`packages/`、`tools/<目录>/`、`docs/` 这类容易生长的位置，以及任何移入仓库的目录、文件、模板、工单与 vendoring。覆盖项目说明、职责清单、单元归属、文档归位、存量棘轮，以及受检位置的退役。

本规范只管单元的归属与文档的位置。代码内部的业务知识泄漏由各仓的边界声明负责；单元内容是否真正服务其职责、文档种类是否名副其实，由评审判断，不由检查器判断。本规范不授权搬迁、删除、合仓或改变任何仓的权限，也不替代消费仓自己的产品方向与架构决定。

## 3. Authority and dependencies

父规范均按源仓 `f35681572c52622450429f7f6a310be3e84541eb` 审查。遵守 `CTR-GOV1-001`、`CTR-GOV1-002`、`CTR-GOV1-005`、`CTR-GOV1-006`、`CTR-GOV1-012`、`CTR-GOV1-014` 和 `CTR-GOV1-018` 的本地采用、授权、证据、审查与止损边界。`CTR-RQ-002` 至 `CTR-RQ-005` 对说明、结构与导航的要求保持有效，本规范把它们变成可检查的归属。

本规范是 `AGENT_REPOSITORY_SCOPE_V1` 的整部后继：V1 的决定、合同与验收在此全部重述，除受检位置退役这一条外含义不变。变更在 `DEC-RS-004`、`DEC-RS-005`、`CTR-RS-005`、`ACC-RS-003` 与 `ACC-RS-005`：目录在候选树中已不存在的受检位置，移除它是退役，不是缩减，评审核对它的目录确已不存在。`OBS-RS-001`、`OBS-RS-004`、`EVD-RS-001`、`EVD-RS-004` 与 `EVD-RS-005` 的文字只改了指代与绑定坐标（把"本变更"改为 V1、坐标改绑到主线、`ROOT RETIRED` 列入检查器的扩展），含义不变。

## 4. Current State

`STATE-RS-001`　2026-12-30 源仓 `f356815` 上，边界协议以正则黑名单检查代码中的业务词，目录结构只有阈值提示而无门禁。本仓根目录有 6 份文档，`docs/` 顶层有 12 份散落文件，`tools/governance/` 下有 49 项 layer-2/3 内容。依据为 `OBS-RS-001`。V1 同时交付了规范、协议、检查器、模型与本仓的首次声明：123 项登记为存量，其中 49 项是业务内容与实例绑定配置，74 项是 agent 平台的实现（28 个门禁与运维脚本、5 个容器目录（`packages/`、`tools/governance/` 及其三个包目录）、30 个平台机制模型、9 个平台规范目录、共享 SDK 与归档）。

`STATE-RS-002`　2026-12-31 源仓主干 `80c6c96`：V1 已接受（#47），第一次归位已合入（#48），章程为 10 个受检位置、41 个单元、89 项存量。34 项业务制品已到各自的归属仓；其余 74 项平台实现与 15 项被测试绑定的业务包正随读取它们的测试一起迁往 `mayf3/agent-control`。迁出之后，`packages/`、`tools/governance/` 及其三个包目录不再存在，而它们仍是受检位置：V1 之下这棵树没有任何合法章程。依据为 `OBS-RS-005`。

## 5. Observations

### OBS-RS-001 — 源仓基线与首次采用

2026-12-30 在源仓 `f356815` 的本地检出运行 `repository_layout.py --head HEAD`：根目录 6 份文档、19 个直接子项；`docs/` 顶层 12 份文件、9 个子目录、无索引。2026-12-31 在 V1 候选树的副本上以空 `legacy` 运行 `check_repository_scope.py . --require-scope`：123 条 `NEW UNASSIGNED`。81 项在 `tools/governance/` 及其之下：44 份业务工作流模板、CTO 工单与 HR 变更请求，1 个定时触发器目录，4 份实例绑定配置与脚本，28 个平台门禁与运维脚本，以及 3 个包目录和该目录本身；30 项在 `formal/`，是平台机制的形式化模型；9 项在 `docs/rationale/`，是平台规范目录；2 项在 `packages/`；1 项是 `archives/`。`docs/` 顶层与仓根没有未归属项，因为它们已随 V1 归位。

### OBS-RS-002 — 消费仓的边界存量

2026-12-31 读取三个 layer-1 消费仓 GitHub 主干上的 `.agents/local/repository-boundary.json` 与根目录清单：dsh-agent-core `42057e7b4aa0352a04572949ddfbc4290fe10b88` 的 `legacy_ratchet` 为 2102 条，仓根 181 个直接文件；svc-workflow `de4cff5d95c4dffdb088948777b52d271f8588e5` 为 892 条，仓根 28 个；auth-service `8b390a2cfe494969bd194afe0af56a9af345b0ad` 为 757 条，仓根 8 个。这些数字说明黑名单能登记已识别的泄漏，却不阻止新单元继续进入。

### OBS-RS-003 — Module 26 的机器证明

2026-12-31 用 Lean 4.19.0 与 4.36.0 以 `-DwarningAsError=true` 编译 `formal/RepositoryScopeAndPlacement.lean`：24 条定理，0 个 `sorry`，0 个自定义公理；`#print axioms` 对每条定理只列出 `propext`、`Quot.sound`、`Classical.choice` 的子集。复现命令见 `ACC-RS-001`。证明的是闭世界规则在模型中的性质，不是任何仓库的实际布局。

### OBS-RS-004 — 真实仓库上的负控

2026-12-31 在 V1 候选树的副本上运行检查器。干净树为 `OK roots=10 units=41 legacy=123 new=0 stale=0 resolved=0`。放入根目录文件、`docs/` 顶层文件与 `workflow-templates/` 下的新文件后报 3 条 `NEW` 并退出 1。以干净副本为基线：新增 `legacy` 条目报 `ADDED LEGACY`，把存量项改记到已有职责报 `RECLASSIFIED under an existing responsibility`，消除存量而不删登记报 `RESOLVED`，在存量目录内新增文件报 `LEGACY GREW`，打开存量目录并把子项挂到已有职责下报 `RECLASSIFIED`，五者均退出 1；同步删除登记后恢复 `OK`，逐项登记存量目录的子项报 `SPLIT from legacy` 并通过。#48 的独立终检在 `f5ec02d` 与 `7979ecf` 上重跑了这些对照，无回归。

### OBS-RS-005 — V1 之下受检位置无法退役

2026-12-31 在源仓主干 `80c6c96`（检查器 blob `4bfd26dee3e0361cca48e00e658b6a7b3bb78b69`）的检出副本上做迁出后的树：删去 89 项存量（平台实现与被绑定的业务包，使 `packages/`、`tools/governance/` 及其三个包目录不再存在）、读取它们的 19 个测试模块、随平台模型一起迁出的 `formal/RuleEvolutionProgress.lean` 及其测试、以及随归档一起迁出的 `docs/conformance/global-stall-governance-recovery-v9-m4.json`；`verification` 职责的表述去掉"平台工具的测试随工具迁出"一句。然后运行 `check_repository_scope.py . --require-scope`。保留 10 个受检位置时输出 `Cannot check .agents/local/repository-scope.json: scope root is missing: packages`，退出 2。改为 5 个受检位置（39 个单元、0 项存量）时单快照输出 `OK roots=5 units=39 legacy=0 new=0 stale=0 resolved=0`、退出 0；以主干 `80c6c96` 的检出为基线、用基线的检查器带 `--base` 执行时输出 `Cannot check .agents/local/repository-scope.json: cannot narrow or retype scope_roots in a ratchet check`，退出 2。只删 89 项存量而不动那两个单元时，同样的 5 个受检位置为 `units=41`，退出码与其余输出相同。保留与移除都退出 2；没有第三种声明。

### OBS-RS-006 — 退役无子项的受检位置不改变清点结果

2026-12-31 用 Python 3.15.2 运行一段 17 行的穷举脚本（sha256 `219b0f815272433793c9e9a6b3c505a2cc90121fb18ebd90d06a1bd8abc5efc6`）：4 个受检位置，每个的直接子项取自 3 个名字的全部子集，清点结果为（受检位置，子项）对的集合；对每一种分配与每一个被退役的位置，断言"退役前后清点结果相等"当且仅当"被退役的位置没有子项"。16384 个用例全部成立，输出 `cases=16384 universe_roots=4 universe_children=3`。

### OBS-RS-007 — Module 27 的机器证明

2026-12-31 用 Lean 4.19.0 与 4.36.0 以 `-DwarningAsError=true` 编译 `formal/ScopeRootRetirement.lean`：3 条定理（`mem_census_cons`、`census_retire_empty`、`census_retire_loses_child`），0 个 `sorry`，0 个自定义公理；`#print axioms` 对每条定理只列出 `propext` 与 `Quot.sound`。`#eval` 用例显示根 `b` 没有子项时退役前后清点相同，根 `b` 有子项 `y` 时退役后 `("b", "y")` 不在清点内。复现命令见 `ACC-RS-006`。

## 6. Claims and assumptions

### CLM-RS-001 — 黑名单只能拦已枚举的形态

支持状态为 SUPPORTED，未发现相反证据。依据 `EVD-RS-001`。黑名单对某章程可靠，当且仅当它覆盖该章程的全部补集；闭世界检查本身就是不变式，无需此前提。结论假设检查器读到的目录树与将提交的树一致。

### CLM-RS-002 — 没有章程修订就没有扩张

支持状态为 SUPPORTED，未发现相反证据。依据 `EVD-RS-002`。只要每次准入都通过闭世界检查，所有可达状态的内容都留在初始章程之内；未声明的关注点只能在修订章程之后进入。

### CLM-RS-003 — 归位后的根目录只有入口文档且有界

支持状态为 SUPPORTED，未发现相反证据。依据 `EVD-RS-003`。每份根目录文档都位于其种类的家时，根目录文档只能是入口类。根目录文档的名字都取自一份入口名单且互不重复时，其数量不超过名单长度。名单是模型的输入，不是结论。

### CLM-RS-004 — 检查器实现归属判定与棘轮比较

支持状态为 SUPPORTED，未发现相反证据。依据 `EVD-RS-004` 与 `EVD-RS-005`。受检位置的未归属子项、错位文档、基线范围之外的新增存量、存量目录的增长与存量内容的改记均被报出并返回非零；新增债务的判定与"新存量是旧的子集"等价；消除存量并同步登记后返回零。结论假设检查器读到的目录树与将提交的树一致，且检查器以可信版本运行。

### CLM-RS-005 — 退役没有子项的受检位置不缩小覆盖面

支持状态为 SUPPORTED，未发现相反证据。依据 `EVD-RS-006`。受检位置只通过它的直接子项进入清点；目录在候选树中已不存在的受检位置没有子项，从 `scope_roots` 移除它不改变任何被清点的子项。因此这样的移除是收紧，不是 `DEC-RS-004` 所拦的缩减：没有任何内容逃出检查。目录仍在（即使已空）而移除声明仍然让该目录的子项逃出清点，仍 MUST 被拒绝。结论假设候选树就是将提交的树；检查器读到的目录树若与提交的树不同，结论不成立。

## 7. Evidence relations

### EVD-RS-001 — 补集覆盖等价

- Source observations / target / relation: `OBS-RS-003` / `CLM-RS-001` / SUPPORTS。
- Bound coordinates: 源仓 `formal/RepositoryScopeAndPlacement.lean`，blob `6a856c259cbaac344030b74695da0a89fc26f624`（主干 `80c6c96`，与 V1 相同）。
- Strength/sufficiency: `denylist_sound_iff_covers_complement` 与 `denylist_admits_unenumerated_concern` 对任意关注点类型与任意黑名单、章程成立。
- Limitations / provenance: 不评价某个具体正则的召回率。

### EVD-RS-002 — 可达状态的范围不变式

- Source observations / target / relation: `OBS-RS-003` / `CLM-RS-002` / SUPPORTS。
- Bound coordinates: 同一 blob `6a856c259cbaac344030b74695da0a89fc26f624`。
- Strength/sufficiency: `scoped_step`、`scoped_run`、`content_within_initial_charter`、`undeclared_never_admitted` 与 `amend_then_admit` 成立。
- Limitations / provenance: 假设修订是唯一改变章程的转移；绕过检查器的写入不在模型内。

### EVD-RS-003 — 根目录只放入口文档且有界

- Source observations / target / relation: `OBS-RS-003` / `CLM-RS-003` / SUPPORTS。
- Bound coordinates: 同一 blob `6a856c259cbaac344030b74695da0a89fc26f624`。
- Strength/sufficiency: `root_docs_are_entrypoints` 对任意文档列表成立；`root_docs_bounded` 以"名字都在入口名单内"为前提。
- Limitations / provenance: 名单及其不重复是文件系统与评审的事实，不是定理结论。

### EVD-RS-004 — 检查器在文件系统上的行为

- Source observations / target / relation: `OBS-RS-004` / `CLM-RS-004` / SUPPORTS。
- Bound coordinates: 源仓主干 `80c6c96` 的 `.agents/tools/check_repository_scope.py`，blob `4bfd26dee3e0361cca48e00e658b6a7b3bb78b69`；`tests/test_repository_scope.py`，blob `ebe8622818bbccbb91a2d31649a17f376e6d01b4`。观测在 V1 候选树的 blob `29f139a61af04c589de1bc7288725e62a1dbf99b` 与 `ac002c24b828d7e27aac47846e839f2c6e494a0d` 上取得；#48 只补了存量目录的两种增长形态，并重跑了对照。
- Strength/sufficiency: 真实仓库副本上的正负对照，与 `ACC-RS-002` 以及 `ACC-RS-003` 在 V1 用例上的隔离树一致；退役的用例不在其内，由 `EVD-RS-006` 说明。
- Limitations / provenance: 只核对位置与归属，不核对内容；文档种类是否名副其实、单元是否服务其职责由评审负责。

### EVD-RS-005 — 棘轮等价

- Source observations / target / relation: `OBS-RS-003` / `CLM-RS-004` / SUPPORTS。
- Bound coordinates: 同一 blob `6a856c259cbaac344030b74695da0a89fc26f624`。
- Strength/sufficiency: `ratchet_step_iff_no_added_debt` 给出新增债务为空当且仅当新旧存量是子集关系；`debt_never_grows` 与 `no_new_debt` 给出纯棘轮轨迹下可达存量全在初始存量内、初始不在的路径永远不进存量。
- Limitations / provenance: 模型的存量是列表的子集关系。检查器对新增债务的路径再分两类：在基线范围内的是降级，范围之外的是越界。`DEMOTED`、`RECLASSIFIED`、`STALE`、`RESOLVED`、`ROOT RETIRED` 与入口职责的规则是检查器的扩展，不在定理内。

### EVD-RS-006 — 退役不改变清点结果

- Source observations / target / relation: `OBS-RS-006`、`OBS-RS-005` / `CLM-RS-005` / SUPPORTS。
- Bound coordinates: 穷举脚本 sha256 `219b0f815272433793c9e9a6b3c505a2cc90121fb18ebd90d06a1bd8abc5efc6`，Python 3.15.2，2026-12-31，输出 `cases=16384 universe_roots=4 universe_children=3`；`OBS-RS-005` 的三次运行在源仓主干 `80c6c96` 的检出副本上。
- Strength/sufficiency: 等式"退役前后清点结果相等于被退役位置无子项"在 4 个受检位置、3 个子项名字的全部分配上穷举成立；一般陈述是集合恒等式：被退役的位置没有子项时，其余位置的子项对的并集与原来相同。`OBS-RS-005` 证明 V1 的两种声明都退出 2，即这一情形在 V1 下没有出路。
- Limitations / provenance: 有限穷举不是证明；Module 26 不刻画受检位置的清点。检查器对退役的行为由 `ACC-RS-003` 验证；机器证明见 `EVD-RS-007`。

### EVD-RS-007 — 退役不改变清点结果的机器证明

- Source observations / target / relation: `OBS-RS-007` / `CLM-RS-005` / SUPPORTS。
- Bound coordinates: 源仓 `formal/ScopeRootRetirement.lean`，blob `da7451cec297070e2ce077edc1a98c9146ae1df0`；`tests/test_scope_root_retirement_model.py`，blob `ed5a1774143a40d01b4664599c87ff1a8638d4bd`；检查器 `.agents/tools/check_repository_scope.py`，blob `c4ed9c3404c5083c32314b2ea97698707f74817e`。
- Strength/sufficiency: `census_retire_empty` 对任意子项函数、任意根与根列表成立；`census_retire_loses_child` 给出根有子项且不在列表其余部分时，退役必使该子项对离开清点。
- Limitations / provenance: 模型不刻画目录是否存在、忽略规则与单元归属；这些由检查器读候选树决定，`ACC-RS-003` 验证。

## 8. Decisions

### DEC-RS-001 — 闭世界章程而非更长的黑名单

- Decision owner: repository owner。
- Decision: 每个仓先用 `project` 与 `responsibilities` 写清自己是什么、服务什么，仓里每个受检位置的直接子项必须正向归属其中一条职责。
- Rejected alternative / reason: 继续给边界协议加正则。黑名单必须穷举未知的补集才可靠，每种新泄漏形态都是事故后的补丁。

### DEC-RS-002 — 归属与泄漏分开治理

- Decision owner: repository owner。
- Decision: 本规范管单元该不该在这个仓、文档该在哪个家；边界协议管有主的单元里有没有别人的业务词。两者互补，同一仓建议都声明。
- Rejected alternative / reason: 把两种检查合并成一个声明。两者的对象与不变式都不同，合并会让一个工具同时承担两种语义。

### DEC-RS-003 — 文档按种类归家，根目录只放入口

- Decision owner: repository owner。
- Decision: 一种工件只有一个法律效果，因此只有一个家。`docs/` 类根下只允许文档家目录和一个索引，每种文档种类只有一个家；仓根只放入口职责名下的文件。
- Rejected alternative / reason: 只保留目录宽度与文档数量的阈值提示。提示不阻断，阈值也可以靠机械分桶达标。

### DEC-RS-004 — 存量登记加棘轮，不自动吸收，不洗白；退役不是缩减

- Decision owner: repository owner。
- Decision: 首次采用时空表扫描基线，逐条复核后登记并写明原因。相对基线，不得把基线范围之外的路径登记为存量、把存量改记到已有职责、保留已消失的单元或登记、缩减或改型受检位置、扩大忽略。棘轮拦的是扩张，不拦收紧：基线中在范围内的内容可以降级为存量，职责可以删除，受检位置的目录在候选树中已不存在时可以移除它，三者都随变更一起评审，后者标 `ROOT RETIRED`。目录仍在时移除声明仍是缩减，哪怕目录已经空了：目录在不在是提交的树的事实，空目录只是工作区的状态，随时可以再长出子项而让它们逃出清点；被删除的目录若再出现，它是一个普通的未归属子项，要重新进入章程。存量转为正式单元只有一条路：随一条新增职责，或随更换后的入口职责认领根目录的存量文件，一起被认领；这是一次章程修订。
- Rejected alternative / reason: 首次采用即硬失败，或自动把现状吸收为基线。前者让已有仓库无法采用，后者把待审改动当成基线。允许改记到已有职责同样不接受：职责没变，判断却被改写，等于把存量洗白。拦下一切新增登记同样不接受：它会把诚实收紧当作扩张，逼人保留一份名不副实的章程。把退役也拦下同样不接受（V1 的做法）：一个清空了受检位置的仓库既不能保留该声明，也不能移除它，没有任何合法章程（`OBS-RS-005`）；而退役并没有让任何内容逃出检查（`CLM-RS-005`）。改为允许目录仍在时也移除声明则不接受：那才是缩减覆盖面。

### DEC-RS-005 — 机器阻断位置，评审判断语义

- Decision owner: repository owner。
- Decision: 归属、位置与棘轮由检查器阻断合并；职责表述是否可判定、文档种类是否名副其实、移入是否服务其职责、退役的受检位置的目录是否确已不存在及其原有内容去了哪里，由 PREFLIGHT 记录 `SCOPE_CHECK`、REVIEW 记录 `SCOPE_REVIEW` 并阻断。本仓自己在 CI 中执行同一检查器。
- Rejected alternative / reason: 只靠评审或只靠工具。前者没有可对照的基线，会随时间漂移；后者判断不了语义。

## 9. Contracts

### CTR-RS-001 — 项目章程

采用本规范的仓 MUST 在 `.agents/local/repository-scope.json` 维护符合 `repository-scope.schema.json` 的声明：`project` 用一句话说明这个仓库是什么项目，`responsibilities` 与 `non_goals` 非空且互不重复，仓根 MUST 是受检位置，`entrypoint_owner` MUST 是一条已声明职责。职责的表述 MUST 能判定某个单元属于或不属于它；能装下任何东西的表述 MUST NOT 出现，这一条由 REVIEW 判断（`DEC-RS-001`、`DEC-RS-005`）。

### CTR-RS-002 — 每个单元必须有主

每个受检位置的每个直接子项 MUST 归属一条已声明职责、是已登记存量，或（仅 `docs` 类根）是该根的索引 `README.md`。仓根的直接文件 MUST 归 `entrypoint_owner`。未归属的子项是越界，MUST 阻断合并直到归属、登记或移除。登记为存量的目录是一个整体，MUST NOT 增长，其内部由评审核对（`DEC-RS-001`）。归属之下的内容由该单元负责，不做逐文件清点。

### CTR-RS-003 — 移入先过章程

把任何目录、文件、模板、工单或 vendoring 移入仓库前，MUST 确认它服务一条已声明职责、不触及 `non_goals`，且落在该职责名下的某个单元之内。不满足时 MUST 先以 `AMEND` 修订章程并独立评审，再移入；MUST NOT 先移入后补章程。移入后 `project` 与 README 的用途说明 MUST 仍成立。PREFLIGHT MUST 记录 `SCOPE_CHECK`；新增职责与它所认领的内容 MUST 在同一变更中一起评审（`DEC-RS-001`、`DEC-RS-005`）。

### CTR-RS-004 — 文档各归其位

每份文档 MUST 位于其种类的家目录之内，或在它所属单元内作为同址说明。`docs` 类根下 MUST NOT 直接放文件，索引 `README.md` 除外；每种文档种类 MUST 只有一个家目录，且 MUST 是真实目录。已存在的第二个家 MUST 登记为存量，MUST NOT 改挂到别的种类来回避重复。仓根 MUST 只放入口职责名下的文件。历史决策、Spec、交付记录与证据 MUST NOT 放在仓根或任何受检位置的顶层（`DEC-RS-003`）。

### CTR-RS-005 — 存量只减不增

`legacy` MUST 只登记首次采用时逐条复核过的既有越界项，并写明原因。相对已采用的基线，MUST NOT 把基线范围之外的路径登记为 `legacy`、把存量改记到已有职责、保留已消失的单元或登记、改型受检位置、扩大 `ignore`。基线中的一个受检位置，若其目录在候选树中已不存在，移除它是退役：检查器 MUST NOT 把它判为缩减或越界，MUST 标 `ROOT RETIRED` 供评审核对，其余越界照常报出；若其目录仍在，即使已空，移除它是缩减，MUST 被拒绝。基线树中在范围内的单元或其内部内容改记为存量是降级，删除职责是收紧；两者与退役 MUST 随变更一起评审。越界项消除后 MUST 同步删除其登记。存量转为正式单元 MUST 随一条新增职责，或随更换后的入口职责认领根目录的存量文件，一起进行；存量目录内部既有的内容被声明为单元时同样按此处理。存量目录 MUST NOT 增长。登记 MUST NOT 被解释为扩张授权，MUST NOT 用全局总数抵扣（`DEC-RS-004`、`CLM-RS-005`）。

### CTR-RS-006 — 执行与证据分离

合并前 MUST 用可信版本的检查器在仓根以 `--require-scope` 执行；存在已采用的基线时 MUST 带基线执行。`SCOPE_VIOLATION` MUST 作为 `REPOSITORY_INVARIANT_VIOLATION` 阻断。检查器退出 0 只表示声明与目录树一致，MUST NOT 被当作归属或文档种类的语义验收；REVIEW MUST 另行记录 `SCOPE_REVIEW`。检查器 MUST 只读，MUST NOT 输出源码行（`DEC-RS-005`）。

## 10. Acceptance

### ACC-RS-001 — 模型性质可复现

- Contracts: `CTR-RS-002`、`CTR-RS-003`、`CTR-RS-004`、`CTR-RS-005`。
- Method: 在装有 Lean 的环境运行 `python3 -m unittest tests.test_repository_scope_model -v`；或直接以 `-DwarningAsError=true` 编译 `formal/RepositoryScopeAndPlacement.lean` 并对命名定理执行 `#print axioms`。
- Environment: Lean 4.19.0 或 4.36.0，核心库，无 Mathlib。
- Required evidence: 编译退出码、公理列表、具体用例的 `#eval` 输出。
- Expected result: 零 `sorry`、零自定义公理，24 条命名定理的公理仅限 `propext`、`Quot.sound`、`Classical.choice`；`#eval` 用例显示未声明的单元被拒、修订后可入、含业务特判的决策随词表变化而纯内核决策不变、根目录只检出入口文档、新增债务恰为不在原存量内的路径。
- Failure condition: 任一命名定理依赖其他公理、编译失败，或具体用例与期望不符。

### ACC-RS-002 — 隔离树上的归属与归位

- Contracts: `CTR-RS-001`、`CTR-RS-002`、`CTR-RS-004`。
- Method: 在临时目录构造声明与目录树，运行检查器：干净树、根目录多出文件与目录、根目录文件归非入口职责、`docs/` 顶层多出文件与目录、同一种类的第二个家、作为文件的家、把索引登记为单元或存量、存量目录作为单条登记、单元内部新增深层文件、符号链接、在子目录执行、无声明与非法声明。
- Environment: 临时目录，Python 3.10+。
- Required evidence: 每种构造的退出码与输出行。
- Expected result: 干净树与单元内部新增为 `OK`；未归属与错位各报对应 `NEW` 并退出 1；非法声明、符号链接与子目录执行退出 2 且无 traceback；无声明时 `SKIP` 退出 0，带 `--require-scope` 或 `--base` 时退出 2。
- Failure condition: 未归属子项被放过，单元内部新增被误报，非法声明被跳过，或必需的检查被当作跳过。

### ACC-RS-003 — 基线棘轮

- Contracts: `CTR-RS-005`。
- Method: 复制已通过的树作为基线，再分别：在受检位置新增 `legacy` 条目、把基线树中不存在的路径登记为存量、把基线的单元或其内部内容改记为存量、打开基线的存量目录并逐项登记、打开它并把子项挂到已有职责或新增职责下、在存量目录内新增文件、把存量改记到已有职责、随新增职责认领存量、更换入口职责并认领根目录存量文件与非根目录存量、保留已消失的单元或登记、删除职责、目录仍在且有子项时移除受检位置、目录仍在但已空时移除受检位置、改型受检位置、删除一个受检位置的目录使其不再存在后移除它、扩大 `ignore`、新增职责与单元、把检查器指向同一检出。
- Environment: 两个临时检出。
- Required evidence: 每种变更的退出码与输出行。
- Expected result: 降级、逐项登记（`SPLIT from legacy`）、删除职责与退役通过并分别标出，退役标 `ROOT RETIRED`；两种认领路径通过并标出 `RECLASSIFIED` 与 `ADDED RESPONSIBILITY` 或 `CHARTER TEXT CHANGED`；新增职责与单元通过；存量目录的增长、基线树中不存在的登记、打开存量目录后挂到已有职责、非根目录存量随入口职责被认领、保留已消失的登记均退出 1；目录仍在时（有子项或已空）移除受检位置、改型受检位置与扩大忽略退出 2；同一检出被拒绝。
- Failure condition: 存量目录增长、基线树中不存在的路径被登记为存量、存量内容被挂到已有职责、保留已消失的登记或扩大忽略被放过，目录仍在时移除声明被放过（包括目录已空的情形），或一次收紧（含退役）被当作越界拦下。

### ACC-RS-004 — 分发自足

- Contracts: `CTR-RS-006`。
- Method: 用 `tools/vendor.py` 把准确分发提交装入临时消费仓，核对入口文档与两个模式文件指向已安装的协议，并用协议里的声明示例构造基线与候选两棵树运行安装后的检查器。
- Environment: 临时消费仓，不连接远端。
- Required evidence: 安装文件清单、检查器输出、协议中的相对链接。
- Expected result: 协议、schema 与检查器一起安装，协议不引用未分发的路径；示例在干净树上 `OK`，候选多出未归属文件时 `SCOPE_VIOLATION` 并退出 1。
- Failure condition: 依赖未分发的源仓文件，或安装即改变消费仓的路线。

### ACC-RS-005 — 本仓自身的采用

- Contracts: `CTR-RS-001`、`CTR-RS-002`、`CTR-RS-003`、`CTR-RS-004`、`CTR-RS-005`、`CTR-RS-006`。
- Method: 在本仓运行 `python3 -B .agents/tools/check_repository_scope.py . --require-scope`，在 CI 中对基线重复执行；REVIEW 按 `SCOPE_REVIEW` 逐条核对每项存量、每条职责表述与每个文档家；移除受检位置时核对它的目录确已不存在、原有内容的去向。
- Environment: 本仓的干净检出。
- Required evidence: 检查器输出、CI 步骤结果、评审记录中的 `SCOPE_REVIEW`。
- Expected result: `OK` 且 `new=0 stale=0 resolved=0`；基线已有声明时带基线的检查通过；`SCOPE_REVIEW = PASS`。
- Failure condition: 任一未归属子项，CI 未执行带基线的检查，评审发现某条职责表述能装下任何东西、某个根目录文件不是入口、某个家的种类与内容不符，或某个被移除的受检位置目录仍在。

### ACC-RS-006 — 退役的模型性质可复现

- Contracts: `CTR-RS-005`。
- Method: 在装有 Lean 的环境运行 `python3 -m unittest tests.test_scope_root_retirement_model -v`；或直接以 `-DwarningAsError=true` 编译 `formal/ScopeRootRetirement.lean` 并对命名定理执行 `#print axioms`。
- Environment: Lean 4.19.0 或 4.36.0，核心库，无 Mathlib。
- Required evidence: 编译退出码、公理列表、具体用例的 `#eval` 输出。
- Expected result: 零 `sorry`、零自定义公理，3 条命名定理的公理仅限 `propext`、`Quot.sound`、`Classical.choice`；`#eval` 用例显示无子项的根退役前后清点相同，有子项的根退役后其子项对离开清点。
- Failure condition: 任一命名定理依赖其他公理、编译失败，或具体用例与期望不符。

## 11. Alternatives and disposition

不采用只加阈值、只扩正则、自动吸收现状、首次采用即硬失败、允许把存量改记到已有职责，或把退役受检位置也拦下。统计与正则继续作为提示与第二道检查存在。存量迁出是各仓的后续工作，不属于本规范的接受条件。

## 12. Migration, compatibility, and rollback

V2 整部取代 V1，双向回链在同一文档变更中翻转。声明格式与 `repository-scope.schema.json` 不变。声明可选。没有声明的仓路线不变，检查器输出 `SKIP`。本变更只改文档；检查器、协议文本、REVIEW 模式的措辞、模型陈述与测试在 V2 接受入主线之后单独实现，实现合入之前本仓的章程与检查行为不变。按准确提交固定旧检查器的消费仓保留旧行为，直到它们各自选择新的提交；新检查器对旧候选只多放过一种情形——目录已不存在的受检位置的退役——其余退出码与输出不变。回退工具版本不撤回已登记的存量，也不授权新增。移除已采用的声明是一次治理决定，不是工具操作；退役一个受检位置随变更一起评审，不是这一规则的例外。回退到 V1 的检查器之后，已退役受检位置的仓没有合法的声明：保留新声明是缩减，恢复旧声明则目录缺失，带旧基线都退出 2；要留在新检查器上，或连同目录一起回退。实施、分发、消费仓采用与各仓的实际归位分别记录。

## 13. Open questions

```text
OPEN_OWNER_DECISIONS = NONE
NORMATIVE_TBD = NONE
UNRESOLVED_AUTHORITY_CONFLICT = NONE
PARTIAL_SUPERSESSION = NONE
INDEPENDENT_REVIEW = ACCEPT
REVIEWER_ID = scope-v2-review-4d8c
REVIEWED_SPEC_COMMIT = 3cc415a
REVIEWED_BASE_COMMIT = 80c6c96fcdfebbbd249f5aad9690726cc2279182
ACCEPTANCE_ACTOR = coordinator (ZCode agent session) executing mayf3's instruction of 2026-12-31 to continue the migration until this repository conforms to its own rules, after the independent review ACCEPT; merge is mayf3's own action
ACCEPTED_AT = 2026-12-31
ACCEPTANCE_EFFECT = active on merge of the final reviewed content into main
FINAL_HEAD_RECORD = PR #49, including the independent final delta check
IMPLEMENTATION_AT_ACCEPTANCE = NOT_STARTED (docs-first; a separate change under REUSE implements the checker, protocol text, REVIEW mode wording, model statement and tests)
REPOSITORY_CONFORMANCE_AT_ACCEPTANCE = PASS on this repository's own charter under V1, 89 legacy entries registered; the five emptied roots retire in the implementation's follow-up
```
