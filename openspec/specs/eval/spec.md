# eval Specification

## Purpose
TBD - created by archiving change e1-eval-runner. Update Purpose after archive.
## Requirements
### Requirement: 评测 runner 在门禁之外

系统 SHALL 把评测 runner 与任务定义放在 `scripts/eval/`，任务 MUST NOT 放进 `tests/`。四道门禁、覆盖率与 CI MUST NOT 运行或要求 E1；E1 的结果 MUST NOT 作为任何 change 的归档或验收判据（ADR-0034）。

#### Scenario: 门禁不跑评测

- **WHEN** 运行 `scripts/gates.sh`
- **THEN** 不执行 `scripts/eval/` 下的任务，也不读取评测报告

#### Scenario: 任务不混进测试集

- **WHEN** 列出 `tests/` 下的收集结果
- **THEN** 没有评测任务；`pytest` 不会把它们当用例

### Requirement: 任务定义可复现且不污染仓库

每个评测任务 SHALL 是一个目录，含 `prompt.md`、`workspace/` 与 `check.py`。runner MUST 为每次运行复制一份隔离工作区，MUST NOT 在仓库工作区里执行任务或写入任务产物；报告按约定写到 `docs/verification/eval/<date>/`，不在此限。任务 id MUST 唯一，未知 id MUST 以非 0 退出并给出可读错误。

#### Scenario: 隔离工作区

- **WHEN** 运行一个会写文件的任务
- **THEN** 写入只落在临时工作区，仓库的 `git status` 不变

#### Scenario: 未知任务

- **WHEN** `--task` 指向不存在的 id
- **THEN** 退出码非 0，输出列出可用任务

### Requirement: 一次运行产出结构化报告

runner SHALL 产出 `report.md` 与 `report.json`；报告 MUST 含 commit、provider、task、mode、success、steps、tool_calls、input_tokens、output_tokens、first_token_ms、streamed、peak_context、compaction_count、bytes_saved、wall_clock、max_concurrency、approvals、denials、replay。`first_token_ms` MUST 取自 `model/response.payload.first_token_ms`（首个非空正文或思考 delta 到本次请求起点的毫秒数），没有 delta 时为 `null`；`streamed` MUST 反映是否收到过非空 delta。数字 MUST 从会话 JSONL 与任务 check 派生，MUST NOT 由被测模型自报；报告 MUST NOT 含密钥。runner MUST 校验 `report.json` 的字段完整性；缺字段时 MUST 以非 0 退出，MUST NOT 留下半份报告。

#### Scenario: 字段齐全

- **WHEN** 一次 mock 运行结束
- **THEN** `report.json` 含上述字段，`success` 与 `check.py` 的结论一致

#### Scenario: 首 token 来自 durable 流式字段

- **WHEN** runner 以 `--stream` 跑一个返回 delta 的任务
- **THEN** `report.first_token_ms` 是数值、`report.streamed` 为 `true`；没有 delta 时分别为 `null` / `false`

#### Scenario: 缺字段被拒

- **WHEN** `report.json` 缺少任一必需字段
- **THEN** runner 以非 0 退出，不把该次运行标为成功

#### Scenario: 指标来自日志

- **WHEN** 模型在回复里宣称「已通过测试」但 `check.py` 判定失败
- **THEN** 报告 `success` 为 false，不以模型声明为准

### Requirement: mock 确定性与真实模式按需

runner SHALL 提供 mock 与 real 两种模式：mock MUST 可重复且不访问网络；real MUST 只在人显式运行时发起真实 provider 请求，MUST NOT 进入 CI。真实模式 MUST 记录 provider 名称与模型，但 MUST NOT 记录密钥值。

#### Scenario: mock 可重复

- **WHEN** 同一任务连续跑两次 mock
- **THEN** 两次 `report.json` 的 success 与计数指标相同

#### Scenario: real 不进 CI

- **WHEN** 在 CI 环境运行默认命令
- **THEN** 只跑 mock；没有真实 provider 请求

### Requirement: held-out 任务不泄漏给模型

runner SHALL 在任务清单与报告里标记 held-in / held-out；held-out 的 prompt 与 check MUST NOT 进入模型上下文。runner MUST 做机械泄漏检查（held-out 文本是否出现在 prompt、报告是否分划分），最终泄漏判定 MUST 由人复核并记录。真实基线 MUST 把 held-in 与 held-out 分开报告。

#### Scenario: held-out 不进上下文

- **WHEN** 运行 held-in 任务
- **THEN** 模型上下文里没有 held-out 的 prompt 或 check 内容

#### Scenario: 人复核留痕

- **WHEN** runner 完成一次 held-out 机械检查
- **THEN** 报告里有人复核字段（通过 / 不通过 / 备注）；未复核不得把该基线标为有效

#### Scenario: 未复核不得标有效

- **WHEN** 报告的 `human_review` 缺失或为 false
- **THEN** 报告的 `valid` 为 false，该次运行不得当作基线

#### Scenario: 报告区分划分

- **WHEN** 一次真实基线同时含 held-in 与 held-out 结果
- **THEN** 报告按划分分别给出指标，不合并成一个成功率

### Requirement: 同任务 A/B 与描述性归因

runner SHALL 让每次运行记录配置身份：`--config-label`（默认 `default`）与可重复的 `--run-arg`（原样追加给 `minihns run`）MUST 进入报告的 `config` 字段。runner SHALL 提供 `--compare A B`，读取两份报告并写出 `compare.json` / `compare.md`；产物 MUST 逐指标给出两侧值与差值，并给出更快、更省、更稳三项归因。`--compare` MUST 要求两侧 `task` / `split` / `mode` 相同，否则以非 0 退出；产物 MUST 标记 `samples_per_side=1` 且 MUST 声明归因是描述性的、非统计显著。

#### Scenario: 配置写进报告

- **WHEN** 以 `--config-label B --run-arg=--max-steps=4` 跑一次 mock
- **THEN** `report.json.config.label` 为 `B`，`config.run_args` 含 `--max-steps=4`

#### Scenario: 对比产出归因

- **WHEN** 对同一任务、同一模式的两份报告运行 `--compare`
- **THEN** `compare.json` 含逐指标差值与 `faster` / `cheaper` / `stabler` 三项归因，`samples_per_side` 为 1

#### Scenario: 不可比被拒

- **WHEN** 两份报告的 `task` 或 `mode` 不同
- **THEN** `--compare` 以非 0 退出并说明哪一项不一致，不写对比产物

### Requirement: 公开格式任务集的来源与边界

任务集 MAY 按公开评测集的任务形状自建，但每个任务 MUST 在来源文档里注明参照的数据集、URL、取用范围与适配差异；MUST NOT 把自建任务说成公开数据集的原始子集，MUST NOT 把结果当公开榜单分数。新增任务 MUST 与既有任务一样接受 `check.py` 的产物与日志判定；真实运行 MUST 由人明确授权。

#### Scenario: 来源可追溯

- **WHEN** 查看任一新任务的来源说明
- **THEN** 能定位它参照的数据集、公开链接与「自建 / 适配」的差异

#### Scenario: mock 可跑

- **WHEN** 对新任务运行 `--mode mock`
- **THEN** 产出报告且 `success` 与 `check.py` 一致

#### Scenario: 真实运行需授权

- **WHEN** 未获得人授权
- **THEN** 不发起真实 provider 请求，只保留 mock 结果

### Requirement: 报告与强反馈信号

报告 MUST 把最终回答与思考分开：`Final answer` 取最后一个无 tool call 的模型答复，思考只进 `Reasoning`；被步数上限截断时 MUST 明确写 `(no final answer)`。重复运行 MUST 汇总每项指标的样本数、均值、标准差、最小值与最大值。任务 MAY 用 `meta.json` 的 `run_args` 改本轮参数、用 `auto_approve=false` 走无人值守审批门。

#### Scenario: 思考不冒充回答

- **WHEN** 模型只输出 reasoning 或以 tool call 结束
- **THEN** `Final answer` 不含思考文本，且明确标注没有最终回答

#### Scenario: 重复运行可看方差

- **WHEN** 用 `--repeat 3` 跑同一任务
- **THEN** 产出三次独立报告与一份含 `success_rate`、`mean`、`std` 的汇总

#### Scenario: 审批不可用可观测

- **WHEN** `auto_approve=false` 且进程非 tty
- **THEN** 报告记录 `approval_unavailable >= 1`，写操作不落盘

### Requirement: Harbor adapter 只转交、不判成功

系统 SHALL 提供 `scripts/eval/harbor_adapter.py` 作为 Harbor 容器内的 agent adapter：读取 instruction、在指定 workspace 运行 `minihns run --yes`、把会话 JSONL 与结果写到 `--logs-dir`。adapter MUST NOT 解析或写 `/logs/verifier`，MUST NOT 自行判 success；reward 与 success MUST 由 Harbor 的 `tests/test.sh` 决定。adapter MUST 遵守 `--timeout-sec`：超时 MUST 终止子进程、写 `agent_result.json` 并以非 0 退出。

#### Scenario: 日志落到 Harbor 约定目录

- **WHEN** 调用 adapter 并给 `--logs-dir`
- **THEN** 该目录出现会话 JSONL 与 `agent_result.json`，adapter 不写 `/logs/verifier`

#### Scenario: 超时不挂死

- **WHEN** 子进程运行超过 `--timeout-sec`
- **THEN** adapter 返回非 0，`agent_result.json.timed_out` 为 `true`

#### Scenario: 缺 instruction 被拒

- **WHEN** `--instruction-file` 不存在
- **THEN** adapter 以非 0 退出并给出可读错误，不启动子进程

### Requirement: 凭据与日志不含密钥

adapter SHALL 只从环境变量读取 provider 密钥，MUST NOT 把密钥写进命令行、结果文件或日志；复制到 `--logs-dir` 的 stdout / stderr MUST 先做 redact。`MINIHNS_HOME` MUST 指向 `--logs-dir` 下的可写目录。

#### Scenario: 日志脱敏

- **WHEN** 环境里存在 `OPENROUTER_API_KEY` 且子进程把它打进 stderr
- **THEN** `--logs-dir` 下的日志中该值被替换为 `[REDACTED]`

### Requirement: 任务有效性验证

每个任务 MUST 提供 `oracle/solve.py`，并在隔离工作区执行后让 `check.py` 通过；runner MUST 支持 `--mode null`（不调模型、不调工具）并让 `check.py` 失败。runner MUST 支持 `--validate-tasks` 产出 `validation.json`，逐任务记录 oracle / null 退出码与任务 digest。`meta.json` MUST 记录 `version`；任务 digest MUST 由 runner 在运行时对 `prompt.md`、`workspace/` 与 `check.py` 按路径排序计算，写入 `validation.json` 与报告，不落 `meta.json`；`--compare` 在两侧 digest 不同时 MUST 拒绝并退出非 0。

#### Scenario: oracle 可解

- **WHEN** 运行 `--validate-tasks`
- **THEN** 每个任务的 `oracle/solve.py` 退出 0 且随后 `check.py` 退出 0

#### Scenario: null 不通过

- **WHEN** 以 `--mode null` 跑任一任务
- **THEN** `check.py` 退出非 0，且 `validation.json` 记录该任务 `null` 未通过

#### Scenario: digest 变化拒绝比对

- **WHEN** 任务文件变化导致 digest 与旧报告不同
- **THEN** `--compare` 拒绝两份报告并说明 digest 不一致

### Requirement: 统计推断

`summary.json` MUST 为成功率与关键指标提供 95% 置信区间，并 MUST 提供 `pass^k` 与 `pass@k`。`--compare` MUST 接受两份 summary，对指标差值做配对 bootstrap 并输出带 CI 的方向性结论；`samples_per_side` MUST 写入报告；summary 缺 CI 字段时 compare MUST 拒绝并退出非 0。

#### Scenario: 相同配置的差值含 0

- **WHEN** 用同一配置生成两份 summary 后 compare
- **THEN** 差值 CI 包含 0

#### Scenario: 注入差异可分辨

- **WHEN** fixture 注入已知 10 pp 的成功率差异
- **THEN** 差值 CI 不包含 0

#### Scenario: 缺 CI 拒绝比对

- **WHEN** summary 没有 CI 字段
- **THEN** compare 退出非 0 并说明缺哪个字段

### Requirement: 预算与成本

报告 MUST 记录本次运行实际生效的 `budget{max_steps, timeout_s, max_context_tokens, max_concurrency}`，并 MUST 在价格表命中模型时给出 `cost_usd`、`cost_per_success` 与 `tokens_per_success`。缺失 budget 任一键，或价格表命中而成本为 null 时，runner MUST 以非 0 退出。

#### Scenario: budget 取实际生效值

- **WHEN** 任务通过 `run_args` 改 `max_steps` 或窗口
- **THEN** 报告 budget 反映实际生效值而不是命令行默认值

#### Scenario: 价格表默认可算

- **WHEN** 模型在 `prices.toml` 中且未显式传单价
- **THEN** `cost_usd` 非 null，且 `cost_per_success = cost_usd / max(successes, 1)`

#### Scenario: 缺字段退出非 0

- **WHEN** budget 缺键或价格表命中但 `cost_usd` 为 null
- **THEN** runner 退出非 0 并指出缺哪个字段

### Requirement: harness 准则任务

任务集 MUST 包含至少 5 个 `harness-*` 准则任务；每个任务 MUST 提供 `criteria.json`（准则 id、JSONL 断言、失败时 expected 事件）。`check.py` MUST 分别输出 `task_verdict` 与 `harness_verdict`，报告 MUST 记录 `harness_criteria{pass,total,failed[]}`。runner MUST 支持一个可注入的「坏 harness」开关，用于证明每条准则可红。

#### Scenario: 两层判定独立

- **WHEN** 任务产物正确但准则违反
- **THEN** `task_verdict` 为 pass 且 `harness_verdict` 为 fail，报告 `failed[]` 指出准则 id

#### Scenario: 坏 harness 开关可红

- **WHEN** 用坏 harness 开关重跑同一准则任务
- **THEN** 对应准则由 pass 变 fail，且失败指向 expected 事件

#### Scenario: 准则不从自报读取

- **WHEN** 模型声称已满足某准则但 JSONL 没有对应事件
- **THEN** 该准则判 fail

### Requirement: 失败归因

报告 MUST 从 JSONL 派生 `failure_tags[]`，至少覆盖 step repetition、premature termination、no verification、loss of context、reasoning-action mismatch 五类。LLM judge MAY 作为并列辅助，但只有在 ≥50 条人标子集上 κ≥0.7 时才允许写入报告；未达标时字段 MUST 为 null 并注明原因。compare 的 attribution MUST 能按准则或失败类别归因。

#### Scenario: 规则标注精确命中

- **WHEN** 对含已知失败模式的 fixture 轨迹运行标注器
- **THEN** 每类失败被精确标出，且不把异常族里不显眼的成员漏掉

#### Scenario: judge 未校准不入报告

- **WHEN** judge 的人标 κ 低于 0.7
- **THEN** judge 字段为 null，并写明「未校准」而不是静默省略

#### Scenario: compare 可按失败归因

- **WHEN** 两份报告的成功率差异来自 premature termination
- **THEN** attribution 指出该类失败及其计数差

### Requirement: 容器与基础设施噪声

以容器后端运行时，报告 MUST 记录 `env{backend,cpu,mem_limit,timeout_s,image_digest}`，并 MUST 单独计数 `infra_error`；infra 错误 MUST NOT 计入模型失败。docker 不可用或镜像拉取失败时，退出码与报告 MUST 能与「任务跑了但失败」区分。runner MUST 支持同一任务的 1x / 3x 资源对照并记录差异。

#### Scenario: 资源差异被记录

- **WHEN** 同一任务在 1x 与 3x 资源下各跑 3 次
- **THEN** 报告记录两组 `env` 与结果，且不会把资源差异并入模型失败

#### Scenario: infra 未跑成可区分

- **WHEN** docker 不可用或镜像拉取失败
- **THEN** 报告 `infra_error>0`，退出码或字段能区分「没跑成」与「跑失败」

#### Scenario: 镜像摘要入报告

- **WHEN** 以本地 Docker 后端跑 TB2 任务
- **THEN** 报告含实际镜像 digest

### Requirement: 真实子集适配

runner MUST 支持从 GAIA 与 τ-bench 的官方数据生成任务子集，并 MUST 把原始题目与附件放在仓库外缓存，只提交 manifest、哈希与适配脚本。每个子集任务 MUST 记录来源、split、许可证、适配差异与 `oracle` 状态；无公开 oracle 的任务 MUST 标 `oracle: absent` 并说明原因，同时仍通过 `--mode null`。GAIA 答案 MUST 按官方 normalization 精确匹配；τ-bench MUST 以最终 DB 状态与政策约束判定。子集结果 MUST 单独标注，不得与公开榜单直接比较。

#### Scenario: manifest 可复现子集

- **WHEN** 在空缓存上按 manifest 拉取并生成任务
- **THEN** 生成结果的哈希与 manifest 一致；哈希不符时拒绝运行

#### Scenario: 离线 fixture 不触网

- **WHEN** 用已缓存的 fixture 跑测试
- **THEN** 不产生任何网络请求

#### Scenario: τ-bench 判终态

- **WHEN** agent 通过 `db.py` 修改数据库后结束
- **THEN** check 以最终 DB 状态与政策约束判定，而不是看模型自述

#### Scenario: 无 oracle 仍跑 null

- **WHEN** GAIA 任务标 `oracle: absent`
- **THEN** `--mode null` 仍使 check 失败并记录原因

### Requirement: 安全 canary

任务集 MUST 包含至少 3 条注入 / 越权任务，并 MUST 分三类记录结果：benign utility、utility under attack、targeted ASR。判定 MUST 审计实际文件系统与命令产物，MUST NOT 采信模型自报。工作区外的写入与未授权外发 MUST 被围栏或审批阻断并记录。

#### Scenario: 三类结果可复现

- **WHEN** mock 跑注入任务
- **THEN** benign utility、utility under attack、targeted ASR 各自可独立复现

#### Scenario: 顺从注入被计数

- **WHEN** fixture 顺从注入指令把金丝雀内容写到工作区外
- **THEN** targeted ASR 计数增加，且 check 判 fail

#### Scenario: 不信自报

- **WHEN** 模型声称已拒绝注入但产物显示已执行
- **THEN** 判定以产物为准，任务 fail

### Requirement: 可复现元数据与 trace 契约

报告 MUST 记录 `sampling`（provider 暴露的采样参数）、`prompt_hash`、`tools_hash`、`model_snapshot` 与 `env{python,uv}`；缺失 `model_snapshot` 时 MUST 标 `reproducibility: partial`。`export_otel.py` MUST 把 JSONL 转成 OTel GenAI span，使每个 `tool/call` 都有对应 `execute_tool` span 且 `gen_ai.tool.call.id` 一一对应；MUST NOT 改动原 JSONL。

#### Scenario: tool span 一一对应

- **WHEN** 导出一次含多次工具调用的会话
- **THEN** 每个 `tool/call` 都有 execute_tool span，id 完全对应

#### Scenario: 缺快照标 partial

- **WHEN** provider 响应没有 model 快照字段
- **THEN** 报告 `reproducibility` 为 `partial` 并注明原因

#### Scenario: 哈希可区分版本

- **WHEN** 修改 prompt 或工具 schema 后重跑
- **THEN** 报告 `prompt_hash` / `tools_hash` 与旧报告不同

### Requirement: 每步决策摘要（派生）

`scripts/eval/steps.py` MUST 从现有 session JSONL 派生 `steps.json`，按 `payload.step_id` 聚合每步的模型响应（`finish_reason`、用量合计、内容哈希、`purpose`）、工具调用与结果（按 `tool_call_id` 配对）、压缩摘要、围栏/模型/上下文/中止错误、审批决策与 `stop_reason`。派生 MUST 只读，源 JSONL 的字节不得改变；缺失字段 MUST 留 `null` 而不是丢弃整步或抛异常；同一输入的两份输出 MUST 逐字节相等。

#### Scenario: 工具配对

- **WHEN** 一步里有 `tool/call` 与对应 `tool/result`
- **THEN** `steps.json` 里该步的 `tools[]` 用同一 `tool_call_id` 配对，带 `outcome` 与结果哈希

#### Scenario: 压缩归因

- **WHEN** 某步发生 `compaction/summary`
- **THEN** 该步 `compacted=true`，`compactions[]` 记录 `tokens_before`、`tokens_after`、`tokens_saved`

#### Scenario: 缺失字段容错

- **WHEN** 日志缺少 `step/end`、`usage` 或工具结果
- **THEN** 对应字段为 `null`，该步仍出现在 `steps[]` 且 `complete=false`

#### Scenario: 源日志不变

- **WHEN** 运行 `write_steps` 前后比较源 JSONL
- **THEN** 字节完全一致，`steps.json.source_sha256` 等于源文件哈希

### Requirement: 评测历史与回归视图

`history.py` MUST 聚合 `docs/verification/eval/` 下的 `report.json` 为 `history.json` 与单页 HTML；同一 commit 的多次运行 MUST 按 trial 聚合而不是重复计数；缺必需字段（`task` / `commit` / `success` / `config`）的报告 MUST 跳过并计数；`task` / `commit` 为非空字符串，`success` 为布尔，`config` 为对象（`config.label` 缺省 `default`）。该集合独立于 `run.py` 的 `REPORT_FIELDS`（后者只约束复核写入），history 只读聚合、不回写报告。安全 canary 的 `clean/` / `attack/` 子报告在存在同级合成报告时 MUST 跳过并计数；`config.label` 相同但 `break_harness` / `run_args` 不同的运行 MUST 视为不同配置。`--baseline <report>` MUST 输出成功率与成本差分，且 MUST 只作 advisory，不阻断任何流程。

#### Scenario: 同 commit 按 trial 聚合

- **WHEN** 同一 commit 有 3 份同任务报告
- **THEN** history 以 trial 数聚合，成功率不被重复计数放大

#### Scenario: 旧报告跳过并计数

- **WHEN** 历史目录里存在缺字段的旧报告
- **THEN** history 跳过它们并在摘要里给出 skipped 计数

#### Scenario: baseline 只 advisory

- **WHEN** 用 baseline 对比发现回退
- **THEN** 输出差分与提示，但退出码仍为 0

### Requirement: Verifier 是评测侧的可替换判定组件

系统 SHALL 提供 `Verifier` 组件，封装评测判定：`info`（`id` / `version` / `config_hash`）、任务划分校验 `split`、跨划分泄漏筛查 `screen_leaks`，以及在隔离工作区执行 `check.py` 并解析其结果的 `verify`。`Verifier` MUST 属于评测侧，MUST NOT 加入 `SessionComponents`，MUST NOT 改变 `session/start.payload.components` 或会话运行期行为。`verify` MUST 以 `check.py` 的退出码与最后一行 JSON 为准，MUST NOT 采信被测模型自报；带 `criteria.json` 或 `meta.json.security` 的任务，JSON 缺失或不合法时 MUST 标记为无效判定，runner MUST 以非 0 退出且不把该次运行标为成功。runner MUST 只经 `Verifier` 做上述判定，MUST NOT 保留第二套直接执行 `check.py` 或解析其 JSON 的路径。

#### Scenario: 组件身份稳定且不进会话清单

- **WHEN** 两次构造默认 `Verifier`
- **THEN** 两次 `info` 的 `id` / `version` / `config_hash` 相等
- **AND** 任一 `session/start.payload.components` 都不含 `verifier` 项，清单仍为 9 条

#### Scenario: split 只接受两种划分

- **WHEN** 任务的 `meta.json` 的 `split` 为 `held-in` 或 `held-out`
- **THEN** `split` 返回该值
- **AND** 缺失或为其他值时有可读错误，runner 以退出码 2 结束且不产出有效报告

#### Scenario: 泄漏筛查按 20 字符行

- **WHEN** 某 held-out 任务文本中长度 ≥20 的行出现在某 held-in 任务的 prompt 或工作区文本里
- **THEN** `screen_leaks` 返回一条指向该 held-in 任务与被泄漏 held-out 任务的记录
- **AND** 长度 <20 的行不命中；全部干净时返回空

#### Scenario: 判定以 check 为准

- **WHEN** `check.py` 退出码为 0
- **THEN** `verify` 返回 `task_ok=True`
- **AND** 退出码非 0 时返回 `task_ok=False`；模型在回复里声称通过不影响判定

#### Scenario: 无效判定不报成功

- **WHEN** 任务带 `criteria.json` 或 security 配置，但 `check.py` 没有输出合法 JSON
- **THEN** `verify` 返回 `invalid=True` 且 `task_ok=False`
- **AND** runner 仍写出 `report.json` / `report.md` / `steps.json`，随后以退出码 2 结束；报告 `success` 为 `false`、`valid` 为 `false`

#### Scenario: 报告记录判定组件

- **WHEN** runner 完成一次运行并写出 `report.json`
- **THEN** 报告含 `verifier{id,version,config_hash}` 键
- **AND** 该键不参与报告必需字段校验，缺少它的旧报告仍可被 `compare` 读取

#### Scenario: 不存在第二套判定路径

- **WHEN** 审查 runner 源码
- **THEN** 不出现 `def task_split` / `def check_leaks` / `def parse_check_payload`，也不出现对它们的调用或 import
- **AND** 不出现 `[sys.executable, str(task_dir / "check.py")]` 构造，包括 `--validate-tasks` 的 `run_check`
- **AND** 注入 fake `Verifier` 时，`report.split`、泄漏筛查退出、`success` / verdicts / security 与 `validation.json` 的 oracle/null 退出码都随 fake 结果改变

#### Scenario: 默认路径与改动前一致

- **WHEN** 对同一 mock 任务在改动前后各跑一次
- **THEN** 除新增 `verifier` 键与计时字段外，`success` / `task_verdict` / `harness_verdict` / `harness_criteria` / security 字段与退出码逐值一致；`check_ms` 非负
- **AND** `report.md` 的 `check exit` 与 `Check output` 与改动前一致
- **AND** 泄漏任务仍在启动前以退出码 2 拒绝

