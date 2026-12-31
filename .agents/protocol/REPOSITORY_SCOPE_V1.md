# 仓库职权与文档归位 V1

本页随治理分发包提供，落实 `AGENT_REPOSITORY_SCOPE_V2` 的 `CTR-RS-001` 至 `CTR-RS-006`（V1 的整部后继，只多了受检位置的退役）。已有本地规则、实际授权和准确采用版本决定适用范围。只收到工具或提案，不会改变项目规则。

## 为什么是闭世界

仓库膨胀不是一次大错，而是一串局部合理的"放这儿最顺手"：一个模块、一份工单、一条业务流程，
每次都没人核对它是否属于这个仓的目的。[边界协议](REPOSITORY_BOUNDARY_V1.md)用正则黑名单拦已知的业务词，
但黑名单只有穷举整个补集才可靠，每种新泄漏形态都是事故后的补丁。
本协议反向设计：先写清**这个仓是什么项目、只服务哪些职责**，再要求仓里每个单元**正向归属**其中一条。
没有归属即越界；要放新东西，先改章程，而改章程是一次显式、独立评审的决定。
形式化依据是源仓的 Module 26（`formal/RepositoryScopeAndPlacement.lean`，不随分发包提供）：黑名单可靠性当且仅当覆盖补集（`denylist_sound_iff_covers_complement`），
无章程修订的内容永远留在初始章程之内（`content_within_initial_charter`）。
退役一个没有子项的受检位置不改变清点结果（Module 27 的 `census_retire_empty`）；目录仍在时移除声明会丢掉它的子项（`census_retire_loses_child`）。

## 本地声明

消费仓在 `.agents/local/repository-scope.json` 维护 [V1 声明](../schemas/repository-scope.schema.json)。
声明回答三个问题：这是什么项目、它服务哪些职责、仓里每个单元归谁。以下仅示意结构，内容须按本仓实际填写。

```json
{
  "schema_version": 1,
  "project": "一句话：这个仓库是什么、为谁解决什么问题",
  "responsibilities": [
    {"id": "dispatch", "statement": "与业务无关的任务调度"},
    {"id": "entrypoints", "statement": "根目录的入口文件"}
  ],
  "non_goals": ["决定某个工作台的流转顺序", "绑定部署身份"],
  "scope_roots": [{"path": ".", "kind": "units"}, {"path": "docs", "kind": "docs"}, {"path": "packages", "kind": "units"}],
  "entrypoint_owner": "entrypoints",
  "units": [
    {"path": "src", "owner": "dispatch"},
    {"path": ".agents", "owner": "dispatch"},
    {"path": "docs", "owner": "dispatch"},
    {"path": "packages", "owner": "dispatch"},
    {"path": "README.md", "owner": "entrypoints"},
    {"path": "docs/specs", "owner": "authority"},
    {"path": "docs/changes", "owner": "change"},
    {"path": "packages/core", "owner": "dispatch"}
  ],
  "legacy": [],
  "ignore": [".DS_Store"]
}
```

- `project`、`responsibilities[].statement`、`non_goals[]`、`legacy[].reason` 均为非空文本。
  职责 `id` 形如 `dispatch`（小写字母、数字、下划线），唯一。职责的表述要能判定某个单元属于或不属于它；
  能装下任何东西的表述（"平台相关的一切"）不接受（`CTR-RS-001`）。工具不判断表述的好坏，这一条由 [REVIEW](../skills/spec-governance/modes/REVIEW.md) 执行。
- `scope_roots` 是**被检查的目录**：`.` 表示仓根，其余为相对目录路径。仓根 MUST 在列且类型为 `units`。
  `units` 类根的每个直接子项必须归属一条职责；`docs` 类根的每个直接子目录必须是一种文档的家，`owner` 为下文的文档种类。
  嵌套的受检位置（如 `packages` 在仓根之下）本身也是上级受检位置的直接子项，因此同样要在 `units` 里归属。
- `entrypoint_owner` 是一条已声明职责的 `id`：仓根的每个直接文件 MUST 归它所有，否则是 `NEW MISPLACED_ROOT_FILE`。
- `units[].path` 必须是某个 `scope_roots` 的**直接子项**；`legacy[]` 只能登记同样位置的实际越界项，不能与 `units` 重叠。
  登记为存量的目录是一个整体，只占一条；新内容 MUST NOT 放进去。带基线检查时工具比对两棵树，新增的文件报 `LEGACY GREW`；
  不带基线时由评审核对它没有增长。需要逐项记录归属与处置时，可以把该目录声明为受检位置：
  子项登记为存量报 `SPLIT from legacy`，不算新增；子项声明为单元是把存量转为正式范围，按改记规则处理。
- 路径相对仓根、无通配符、不允许绝对路径、`.`、`..`、尾部斜杠或符号链接。声明所在目录本身也在检查之列。
- `ignore` 可选，为单段名称（如 `.DS_Store`），在这些根下跳过同名条目。`.git` 始终跳过。
  文件按工作区实况枚举，包括未跟踪文件。

## 归属：每个单元必须有主

仓根、`packages/`、`tools/<某目录>/` 这类"容易长东西"的位置应声明为 `scope_roots`。
它们的直接子项要么在 `units` 里归属一条已声明职责，要么是已登记的 `legacy`，否则就是 `NEW UNASSIGNED`（`CTR-RS-002`）。
归属之下的内容归该单元，其中的业务知识泄漏由边界协议负责。

### 移入准则

把任何东西（目录、文件、业务流程、工单、vendoring、合仓）移入本仓之前：

1. 读 `project`、`responsibilities` 与 `non_goals`，确认它属于其中一条职责且不触及 `non_goals`。
2. 确认落点在该职责名下的某个 `units` 之下。落在未归属位置，等于新增一个无人负责的单元。
3. 若不属于任何现有职责，**先修章程**：新增或修改 `responsibilities` 是 `AMEND`，按 [PREFLIGHT](../skills/spec-governance/modes/PREFLIGHT.md)
   走权威路线并独立评审，再移入。内核仓还必须通过边界协议的陌生团队测试。
4. 把"移入后，这个仓是什么项目"当作同一次变更的内容一起维护：`project` 与 `README` 的用途说明必须仍然成立。

不得先把东西搬进来再补章程，也不得把章程写成能装下任何东西的空话（"平台相关的一切"）。以上四条即 `CTR-RS-003`。
工具阻断的是第 2 条的位置；第 1、3、4 条的判断由 PREFLIGHT 记录 `SCOPE_CHECK`、REVIEW 独立复核，见[模型与证据](#模型与证据)。

## 文档各归其位

一种工件只有一个法律效果，因此只有一个家。`docs` 类根下，**每个直接子目录**是一种文档的家，`owner` 为其种类：

| 种类 | 内容 | 种类 | 内容 |
|---|---|---|---|
| `authority` | 已接受的规范 | `assurance` | 评审、验收与审计结论 |
| `contract` | 接口、数据与服务契约 | `conformance` | 符合性记录 |
| `product` | 产品方向与边界 | `investigation` | 调查与诊断 |
| `architecture` | 架构与设计说明 | `guide` | 操作指南与手册 |
| `proposal` | 提案 | `rationale` | 理由 |
| `decision` | 决策记录 | `evidence` | 证据 |
| `change` | 变更简报与交付记录 | `release` | 发布记录 |
| `plan` | 计划 | `archive` | 归档 |
| `reference` | 参考资料 | `entrypoint` | 入口 |

- Spec 进 `authority` 家，接口契约进 `contract` 家，历史决策进 `decision` 家，Change Brief 与交付记录进 `change` 家，证据进 `evidence` 家，依此类推。
  种类按内容判定，不为目录另找种类来回避重复：两个目录装的是同一种文档，其中一个是多出来的家，登记为存量。
- 每种类 MUST 只有一个家目录：同一种类声明在两个目录下，声明无效。家 MUST 是真实目录。
- `docs` 类根下只允许家目录和一个索引 `README.md`。根下直接放文件是 `NEW MISPLACED_DOC`，未声明的子目录是 `NEW MISPLACED_HOME`。
  索引既不是单元也不是存量，不能登记。
- 仓根只放 `entrypoint_owner` 名下的入口文件（`README`、许可、贡献、版本等）。其他文档一律进家。
  模型结论：根目录文档都归位时只能是入口类；入口名字取自一份不重复的名单时，根目录文档数不超过名单长度（`root_docs_bounded`）。
  名单由评审维护，工具不持有。
- 家的种类与内容要一致由评审负责，工具只看位置。不要靠改后缀、机械分桶或空目录达标。以上即 `CTR-RS-004`。

## 存量与棘轮

首次采用时，先用空 `legacy` 扫描基线，逐条复核后登记已有越界项并写明原因。
不得把待审改动当作基线。登记只承认债务，不授权扩张（`CTR-RS-005`）。

在仓根执行。合并前用可信版本的检查器，`BASE` 指向已采用声明的、干净的变更前快照。

```sh
python3 -B .agents/tools/check_repository_scope.py . --require-scope
python3 -B .agents/tools/check_repository_scope.py . --require-scope --base "$BASE"
```

- 无声明：输出 `SKIP` 并返回 0，不代表已验收。带 `--require-scope` 或 `--base` 时，无声明是失败。
- 单快照：所有子项均已归属或已登记即 `OK`；未归属即 `SCOPE_VIOLATION`。
- 带基线，以下变化是越界（退出 1）：
  - 新增 `legacy` 条目，而它的路径在基线树里不存在，或在基线中不在范围内：`ADDED LEGACY`。在范围内的意思是基线的某个单元，或在某个单元之内且该单元不是受检位置；
    受检位置的每个子项在基线中是逐个判定的，新出现的文件不算在范围内。
  - 存量目录里新增了文件或指向目录的符号链接：`LEGACY GREW`，无论该目录是否被声明为受检位置、新增内容是否被声明；
    基线中的存量文件被替换成目录：`LEGACY FILE REPLACED BY A DIRECTORY`。
  - 存量项改记为单元，却归到一条已有职责：`RECLASSIFIED under an existing responsibility`，存量目录内部既有的内容被声明为单元时同样如此。
    职责没变，判断却被改写，这是把存量洗白。
  - 声明的单元已不存在（`STALE`）或存量项已消除而登记未删（`RESOLVED`）。这两类登记为将来同路径的内容预留了豁免。
    单快照且不带 `--require-scope` 时只提醒，供首次起草使用。
- 带基线，以下是收紧或章程修订，工具标出供评审核对，本身不是失败：
  - 降级：基线中在范围内的单元，或其内部内容，改记为存量：`DEMOTED`。这是更严的判断，不是新增债务。
  - 删除职责：`REMOVED RESPONSIBILITY`。职责不是覆盖面，删掉只会让章程更严；覆盖面由 `scope_roots` 守住。
  - 退役受检位置：基线中的受检位置，其目录在候选树中已不存在，移除它：`ROOT RETIRED`。没有子项逃出清点；目录仍在时移除仍是缩减。评审核对该目录确已不存在。
  - 新增职责：`ADDED RESPONSIBILITY`。存量项随新增职责一起被认领时另标 `RECLASSIFIED under the added responsibility`。
  - 更换 `entrypoint_owner`：根目录的存量文件随新入口职责被认领时标 `RECLASSIFIED under the amended entry-point owner`；只限根目录的文件。
  - 打开基线中不是受检位置的单元：其内部既有内容声明为单元时标 `OPENED from inside`；存量目录逐项登记时标 `SPLIT from legacy`。
  - 单元改主：`OWNER CHANGED`。`project`、`responsibilities`、`non_goals` 或 `entrypoint_owner` 变化：`CHARTER TEXT CHANGED`。
- 带基线，以下是声明错误（退出 2）：目录仍在时移除受检位置、改型 `scope_roots`、扩大 `ignore`、基线未采用声明、`--base` 指向同一检出。
- `UNASSIGNED_RESPONSIBILITY`（职责下没有单元）和 `IGNORED`（忽略名单实际命中的条目）始终只是提醒。
- 退出 0 表示无新增或明确跳过，1 表示越界，2 表示声明、基线或扫描错误。工具只读，不输出源码行（`CTR-RS-006`）。
- 消费仓须实际执行门禁才能阻断合并。[REVIEW](../skills/spec-governance/modes/REVIEW.md) 复核归属与种类是否名副其实，即使扫描为零也要做语义审查。

## 与边界协议的分工

| | 边界 V1 | 职权与归位 V1 |
|---|---|---|
| 管什么 | 代码里的业务知识泄漏 | 单元的归属与文档的位置 |
| 机制 | 正则黑名单 + 存量棘轮 | 闭世界章程 + 存量棘轮 |
| 回答 | 内核里有没有业务词 | 这个单元该不该在这个仓 |

两者互补：本协议保证每个单元有主，边界协议保证有主的单元里没有别人的业务。同一仓建议两者都声明，职责描述与边界的 `owns`/`non_goals` 保持一致。

## 模型与证据

Module 26（`formal/RepositoryScopeAndPlacement.lean`）与 Module 27（`formal/ScopeRootRetirement.lean`，受检位置的清点与退役）用 Lean 4 核心库证明，无 `sorry`、无自定义公理。
模型是抽象的：职责、单元、章程都是类型上的函数，文档与债务是列表。它证明的是闭世界规则本身的性质，
不是任何仓库的实际布局。检查器把这些规则落到文件系统上，下表给出确切的对应：

| 模型 | 检查器 |
|---|---|
| `within`：单元的关注点全在章程内 | 子项在 `units` 里归属一条已声明职责，或在正确的家 |
| `admit` 只在 `within` 时合法；`scoped_step`、`scoped_run` | 新子项未归属即 `NEW`，合并被阻断 |
| `amend` 是改变章程的唯一转移 | 新增职责标 `ADDED RESPONSIBILITY`，其余章程文本变化标 `CHARTER TEXT CHANGED` |
| `ratchet_step_iff_no_added_debt`：`addedDebt before after = [] ↔ RatchetStep before after` | `addedDebt` 列出新登记里基线没有的路径；其中不在基线范围内的报 `ADDED LEGACY`，在基线范围内的报 `DEMOTED` |
| `debt_never_grows`、`no_new_debt` | 没有降级时存量只减不增；基线范围之外的路径永远进不了登记 |
| `Placed`、`RootDocs`、`root_docs_are_entrypoints` | `MISPLACED_DOC`、`MISPLACED_HOME`、`MISPLACED_ROOT_FILE` |
| `denylist_sound_iff_covers_complement` | 无对应实现；它说明为什么本协议不用黑名单 |
| Module 27 的 `census_retire_empty`、`census_retire_loses_child` | 目录已不存在的受检位置移除时标 `ROOT RETIRED` 并通过；目录仍在时移除退出 2 |

模型不覆盖的部分，是检查器与评审的实现选择，由 `tests/test_repository_scope.py` 和评审核对，不由定理背书：
存量在范围不变式中的位置、单元的内容、`ignore`、文档索引与种类、`entrypoint_owner`、入口名单、
`STALE`/`RESOLVED`/`RECLASSIFIED`/`DEMOTED` 的具体规则、存量目录的内部，以及一种文档是否名副其实。
