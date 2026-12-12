# 从 8 个 Agent 项目看治理如何落到实际交付

2026-12-12 · 研究与复现笔记。选择同时覆盖编程助手、框架、SDK 与插件的公开样本。
下文链接固定到观察的源码版本，运行链接只说明对应的一次执行。项目规则、
分支保护、模型表现和消费者接受状态需要各自的证据。本文不授予新的治理权限。

## 第一问，Agent 拿到的内容和维护者以为的一致吗？

- **OpenAI Codex** 的[指令测试](https://github.com/openai/codex/blob/d5532b08a11d1af132be7c9e268511aac65172a8/codex-rs/core/tests/suite/agents_md.rs#L600-L645)
  同时看报告的指令来源和模拟服务端实际收到的输入。这个方法能发现组装错误，
  无法单独说明模型会遵循指令。我们在临时目录调用真实的 `vendor.py --apply`，
  沿安装后的索引打开文件，核对协议状态、采用模板和锁对应的工作流。
- **OpenClaw** 的[分层说明](https://github.com/openclaw/openclaw/blob/a022b7de15ae5ed462e27ca50e07bd9985f0431b/AGENTS.md#L22-L24)让子目录携带专门约束，
  [检查脚本](https://github.com/openclaw/openclaw/blob/a022b7de15ae5ed462e27ca50e07bd9985f0431b/scripts/check-agents-md-size.mts#L2-L30)直接取运行时的截断上限，
  使用相同的 UTF-16 计数。[CI 调用有前置条件](https://github.com/openclaw/openclaw/blob/a022b7de15ae5ed462e27ca50e07bd9985f0431b/.github/workflows/ci.yml#L4951-L4957)。
  本仓库保留短入口和按需读取模式。缺乏共同的运行时上限，照搬字符阈值无法验证用户实际可见的范围。
- **Aider** 的[贡献说明](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/CONTRIBUTING.md#L187-L202)列出 Python 3.9–3.12，
  同版本的[Ubuntu](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/.github/workflows/ubuntu-tests.yml#L3-L56)和[Windows](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/.github/workflows/windows-tests.yml#L3-L51)
  矩阵为 3.10–3.14。这是文档与执行漂移的实例。我们的 PR 字段取值同时对照
  安装后的 schema 和 CLI，保留错误值作反例，避免文档与机器各自自洽。

**本地反例**　用稳定版 `v1.1.0` 准备空仓，字节校验通过，索引仍指向已废弃的工作流 V0，
采用模板仍指向 Bootstrap V0。V0 的**格式**依旧有效。修复只把工作流和采用依据指向 V1。
已存在的索引由消费者维护。新模板不能替代当地的审查与接受。

## 第二问，谁来验证判断标准本身？

- **Gemini CLI** 的[评测指南](https://github.com/google-gemini/gemini-cli/blob/2ecf9dce45c43d3277b417a482ec70965cc66203/evals/README.md#L60-L108)强调先重现失败、按行为判断，
  [回归对照脚本](https://github.com/google-gemini/gemini-cli/blob/2ecf9dce45c43d3277b417a482ec70965cc66203/scripts/run_regression_check.js#L165-L210)用基线判断问题是否已有。
  [编排脚本](https://github.com/google-gemini/gemini-cli/blob/2ecf9dce45c43d3277b417a482ec70965cc66203/scripts/run_eval_regression.js#L92-L107)常规路径报告回归后仍可退出 0。
  我们保留旧版失败、相同任务的新结果和两版共同存在的问题，单独记录无法判断的情形。
- **OpenHands** 对验证技能设置[独立变更边界](https://github.com/OpenHands/OpenHands/blob/7ff6819a0cb4d110abcb5e49996f298eda09e1c0/AGENTS.md#L69-L73)。
  [工作流](https://github.com/OpenHands/OpenHands/blob/7ff6819a0cb4d110abcb5e49996f298eda09e1c0/.github/workflows/verify-skill-isolation.yml#L36-L89)核对前后 Head、Base、
  文件数量及重命名两端。[测试](https://github.com/OpenHands/OpenHands/blob/7ff6819a0cb4d110abcb5e49996f298eda09e1c0/.github/scripts/tests/verify-skill-isolation.cjs#L6-L16)
  取用工作流里的实现。我们的 PR 模板提示说明评判标准的独立来源。本次保留原路由校验器、
  schema 和已接受的协议，用它们直接检查新模板，未引入强制拆分 PR 的规则。

**本地反例**　针对只改回执的 Head，`review.scope=DELTA` 表示重新审查最终差异，
符合性表中的 `REVIEW_SCOPE=AFFECTED` 表示只覆盖受影响合同。把 `AFFECTED` 直接传给
路由 CLI 会失败。用两个问题分别填写可避免同名混用。

## 第三问，绿色结果究竟覆盖了什么？

- **OpenAI Agents Python SDK** 通过[独立任务](https://github.com/openai/openai-agents-python/blob/2e9813914c7b4bdcfa0084fe586d04d868f17c60/.github/workflows/repo-skills.yml#L3-L41)
  运行仓库技能测试。[运行器](https://github.com/openai/openai-agents-python/blob/2e9813914c7b4bdcfa0084fe586d04d868f17c60/.github/scripts/run_repo_skill_tests.py#L13-L65)限制子进程环境和
  Git 传输，发现零模块会报错。[一次执行记录](https://github.com/openai/openai-agents-python/actions/runs/46818401220/job/143245696452)
  来自另一提交。我们的子进程只继承必要路径，Git 只允许本地文件传输。
  清单为空或重复时立即失败。这些措施降低宿主设置的影响，仍需信任被执行的代码。
- **Anthropic 官方插件库** 的 `code-modernization` 插件说明了
  [独立复跑](https://github.com/anthropics/claude-plugins-official/blob/c976f697a0dd0ea98e9836908c6954f490674239/plugins/code-modernization/README.md#L51-L62)，
  [证据处理](https://github.com/anthropics/claude-plugins-official/blob/c976f697a0dd0ea98e9836908c6954f490674239/plugins/code-modernization/scripts/proof_pack.py#L217-L250)区分结果文件、
  日志、声明值和跳过原因。这里仅借鉴这个插件。我们区分计划、实际完成、跳过和未知，
  把历史修复单列，避免一项修复成功掩盖其他样本没跑。
- **LangGraph** 按[依赖变化](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/.github/workflows/ci.yml#L25-L61)选择任务，
  [汇总条件](https://github.com/langchain-ai/langgraph/blob/2014475dc14a857e4bad5128cd64fd79ced7a427/.github/workflows/ci.yml#L200-L237)检查失败与取消。
  一次 PR 的 [SDK 集成任务跳过](https://github.com/langchain-ai/langgraph/actions/runs/48357137960/job/148493496853)，
  [汇总成功](https://github.com/langchain-ai/langgraph/actions/runs/48357137960/job/148499768344)。
  对照 Codex 的[汇总检查](https://github.com/openai/codex/blob/d5532b08a11d1af132be7c9e268511aac65172a8/.github/scripts/check_ci_results.py#L13-L28)要求列入的依赖成功。
  本仓库使用两个合成输入。选定的每个输入都要有基线和候选两个完成结果才算覆盖。

**直接核验一次运行**　OpenHands 的[测试条件](https://github.com/OpenHands/OpenHands/blob/7ff6819a0cb4d110abcb5e49996f298eda09e1c0/.github/workflows/ci.yml#L28-L103)限定平台。
同一次运行中，[Windows 任务](https://github.com/OpenHands/OpenHands/actions/runs/48862396013/job/150256628667)
成功且 `Test` 跳过，[Ubuntu 任务](https://github.com/OpenHands/OpenHands/actions/runs/48862396013/job/150256628533)
的 `Test` 已执行成功。跳过可以符合设计。只有已选择的检查缺失，才会让本次计划不完整。

## 在本仓库复核

1. 用干净的已提交源码执行 `python3.12 -m unittest discover -s tests -p 'test_agent_entrypoints.py' -v`。
   [安装测试](../../../tests/test_agent_entrypoints.py)覆盖实际入口和路由，[对照测试](../../../tests/test_consumer_replay.py)覆盖遗漏和超时。
2. 按[回放说明](../../guides/DELIVERY_REPLAY.md)查看每个输入的 `entrypoints`、完成数量、分类和回滚树。
   索引提到某个文件仅代表字面引用，不能据此自动迁移或认定采用状态。
3. 可给独立 Agent 一份干净安装包和同一版源仓 PR 模板，询问工作流、外部依据、回执复核范围与接受状态。
   对照[检查方法](../../changes/DECISION_REVIEW.md)记录各项观察。单次答对无法推算跨模型成功率。
