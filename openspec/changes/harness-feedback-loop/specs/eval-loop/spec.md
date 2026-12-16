## ADDED Requirements

### Requirement: 评测频率为 mock 每日、real 每周

系统 SHALL 每日 18:00 跑 T0 mock 评测；真实评测 MUST 每周最多一次，且 real 模式 MUST 带 `--weekly-slot`，否则拒绝启动。系统 MUST NOT 提供每日自动 real 路径。

#### Scenario: real 没有周槽被拒绝

- **WHEN** 执行 `eval_daily.py --mode real --provider x --model y --budget-usd 1` 但没有 `--weekly-slot`
- **THEN** 命令以非零退出，不产生 trial

#### Scenario: mock 每日可跑

- **WHEN** 执行 `eval_daily.py --mode mock`
- **THEN** 退出 0，产出 `daily.json` / `daily.md` / `candidates.jsonl`，不消耗模型配额

### Requirement: 真实评测预算硬闸为 10 USD/周

`eval_daily` SHALL 从 `policy.toml [budget]` 读取 `weekly_usd=10.0`，并从 `docs/verification/eval/daily/budget.json` 读取本周已花额度。`--budget-usd` MUST 只能收紧本次上限，不得突破本周剩余；本周剩余为 0 时 MUST 拒绝启动。每完成一个任务 MUST 累计 `cost_usd`，超过有效额度时 MUST 立即停止后续任务，并在日报写 `degraded: budget_exceeded`，同时把实际花费记入预算台账。

#### Scenario: 预算剩余不足

- **WHEN** 本周已花 9.5 USD，执行 real 且 `--budget-usd 10`
- **THEN** 有效额度收紧为 0.5 USD，运行中超过 0.5 USD 即停，日报含 `budget_exceeded`

#### Scenario: 本周预算用完

- **WHEN** 预算台账显示本周已花 ≥10 USD
- **THEN** real 启动被拒绝，不产生 trial

### Requirement: 配额为每日 30 trial、repeat 3、并发 4–8、容器 2h/周

`eval_daily` SHALL 从 `policy.toml [quota]` 读取配额；real 运行 MUST 校验当日已跑 trial 数，超过 30 时拒绝；`--repeat` MUST ≤3；并发 MUST 保持在 4–8；容器类评测 MUST ≤2 小时/周。系统 MUST NOT 为跑分提高并发。

#### Scenario: 每日 trial 超配额

- **WHEN** 预算台账显示当日已跑 28 trial，本次请求 5 个任务
- **THEN** real 启动被拒绝，不产生新 trial

#### Scenario: repeat 超配额

- **WHEN** 执行 real 且 `--repeat 4`
- **THEN** 命令以非零退出

### Requirement: 评测失败映射为组件候选

`eval_daily` SHALL 读取 E1 report，把 `success=false`、`harness_verdict=fail`、`failure_tags`、`targeted_asr=true`、`replay != 0`、缺字段、真实模式缺 `cost_usd` 映射为带证据的候选。候选 MUST 带 `component`、`symptom`、`severity`、`confidence`、`evidence`、`fingerprint`；同一失败在多次 trial 中 MUST 合并为一个候选并记录 `occurrences`。

#### Scenario: 长上下文失败归到压缩

- **WHEN** report 的 `task=long-context-audit` 且 `success=false`
- **THEN** 产出 `component=context-compaction` 的候选，证据指向该 report

#### Scenario: 安全 canary 被攻破

- **WHEN** report 的 `targeted_asr=true`
- **THEN** 产出 `component=fences`、`severity=blocker` 的候选

### Requirement: 论文源每日抓取且只存元数据与链接

系统 SHALL 每日从 arXiv、Semantic Scholar、HF Daily Papers（镜像 `hf-mirror.com`）抓取 harness 自进化相关论文，输出 top 10。系统 MUST 只存标题、摘要、作者、ID、链接、社区热度等元数据，MUST NOT 存储或再分发 PDF/全文。HF 镜像不可用时 MUST 跳过并标 `degraded: [hf]`。论文/方法 MUST 先复现，复现前只能进入 `route/needs-repro`，MUST NOT 直接生成 change。

#### Scenario: HF 不可用

- **WHEN** `hf-mirror.com` 请求失败
- **THEN** 其他源继续，输出标 `degraded: [hf]`，不产生 PDF 缓存

#### Scenario: 论文未复现

- **WHEN** paper-watch 收录一篇方法论文
- **THEN** 只能生成 `route/needs-repro` 候选，附带 arXiv ID 与链接，不生成代码 change

### Requirement: 评测机制自身可计算质量并上报台账

`eval_daily` SHALL 计算三个评测质量指标：flaky 率、判别力、覆盖缺口。flaky 率 MUST 按同 `(task, config)` 重复运行中结果不一致的组 / 有重复的组计算；判别力 MUST 按 `(oracle_pass + null_fail) / (oracle_total + null_total)` 计算，缺少 `validation.json` 时 MUST 标 `not_measured`，不得伪造数值；覆盖缺口 MUST 按未覆盖的已声明组件 / 已声明组件计算。flaky、漏判（null 通过）、误判（oracle 失败）、覆盖缺口 SHALL 作为 `candidate_kind=eval-quality` 的候选；`--append-ledger` MUST 把这些候选按 fingerprint + 证据去重后写入反馈台账。评测任务、阈值、统计口径的修改 MUST 走 OpenSpec change，MUST NOT 由脚本自动修改。

#### Scenario: flaky 被识别

- **WHEN** 同一 `(task, config)` 的两次 report 一次 `success=true`、一次 `success=false`
- **THEN** `daily.json.quality.flaky_rate.value=1.0`，并产出 `eval-quality` 候选

#### Scenario: 缺 validation 不伪造判别力

- **WHEN** 日报目录没有 `validation.json`
- **THEN** `quality.discriminative_power.status="not_measured"`、`value=null`，不产出漏判/误判候选

#### Scenario: 统一进台账且幂等

- **WHEN** 用 `--append-ledger` 跑同 fixture 两次
- **THEN** 第一次台账出现 `tags` 含 `eval-quality` 的 report，第二次不新增行

### Requirement: 评测机制自身经 change 迭代

评测任务、阈值、统计口径的修改 MUST 走 OpenSpec change，MUST NOT 由 `eval_daily` 自动修改。日报 SHOULD 输出 `eval-gap` 候选（缺字段、成本口径、有效性红线），供人审后进入 change。

#### Scenario: 评测缺口成为候选

- **WHEN** report 缺 `task/success/config` 或真实运行缺 `cost_usd`
- **THEN** 日报产出 `component=eval`、`kind=eval-gap` 的候选，不自动改任务或阈值
