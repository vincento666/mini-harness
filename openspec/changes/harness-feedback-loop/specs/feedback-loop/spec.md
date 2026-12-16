## ADDED Requirements

### Requirement: 反馈台账只追加且字段完整

系统 SHALL 以 `docs/feedback/ledger.jsonl` 为反馈唯一真源，一行一个 JSON 对象，只追加、不改写、不删除。每条 `report` MUST 含 `schema`、`kind`、`id`、`created_at`、`channel`（`agent`/`user`）、`reporter`、`scope`、`component`、`symptom`、`severity`、`confidence`、`fingerprint` 与至少一条非 `url` 的 `evidence`；缺少证据或 `confidence=measured` 但没有日志/命令/测试/report 证据时 MUST 拒绝写入。`status` 记录 MUST 带 `fingerprint`、`status`、`by`、`reason`；`accepted`/`dismissed`/`fixed` 只能由 `by=human` 写入。

#### Scenario: 记录带证据写入

- **WHEN** agent 用 `feedback.py agent` 提交 `scope=scaffold`、`component=eval`、`symptom` 与 `--session-log sessions/a.jsonl --session-seq 42`
- **THEN** 台账追加一条 `channel=agent` 的 `report`，`evidence` 含 `session-log` 引用与文件 digest，`fingerprint` 为 `sha256(scope|component|normalized_key)[:16]`

#### Scenario: 无证据拒绝

- **WHEN** 提交只有 `--evidence url=https://example.com` 且没有其他证据
- **THEN** 命令以非零退出，台账不新增记录

### Requirement: 去重与复发计数

系统 SHALL 按 `fingerprint` 聚合；同一 fingerprint 且证据集合相同的记录在 24 小时内 MUST 判为 `duplicate` 且不追加。不同证据 MUST 追加并计入复发。读模型 SHOULD 把「14 天内 ≥3 次且跨天/跨会话」「双渠道各出现且 ≥2 次」「存在 blocker」标为 `candidate`。

#### Scenario: 同证据不膨胀

- **WHEN** 同一 fingerprint、同一证据在 24 小时内提交两次
- **THEN** 台账只有一条 `report`，第二次返回 `duplicate`

#### Scenario: 双渠道累计成候选

- **WHEN** 同一 fingerprint 有 2 条 agent 记录和 1 条 user 记录，且证据不同
- **THEN** `stats` 的 `count=3`、`channels=["agent","user"]`、`state=candidate`，并给出「双渠道复现」原因

### Requirement: agent 自报技能有边界

系统 SHALL 提供 `harness-feedback` 技能，指导 agent 在任务中/结束时只报告 harness 自身（内核、脚手架、评测、流程）的问题；MUST NOT 把用户工作内容、业务 bug 或无 harness 证据的模型口味写进台账。技能 MUST 要求证据，并说明 `candidate` 只是候选、不得自行创建 change/PR。

#### Scenario: 技能被发现

- **WHEN** 在仓库根目录运行技能发现
- **THEN** 结果包含 `harness-feedback`，`source=project`，`rank=100`

### Requirement: 用户反馈入口与双渠道汇合

系统 SHALL 提供 issue 表单与 `feedback.py user` 作为用户渠道；issue 表单 MUST 含组件、症状、期望、实际、证据、严重度字段。`feedback.py import-issue` SHOULD 把 issue 表单导入台账，`channel=user`、`origin` 带 issue URL/number。两个渠道 MUST 使用同一 `normalize + fingerprint` 函数。

#### Scenario: 用户反馈入库

- **WHEN** 对含 `### 组件\nskills`、`### 症状\n同名技能没有覆盖`、`### 证据\nsessions/a.jsonl#3` 的 issue 事件执行 `import-issue`
- **THEN** 台账出现 `channel=user`、`component=skills`、`symptom=同名技能没有覆盖` 的记录，证据指向 issue URL

### Requirement: issue 自动分流只打两族标签

`issue-triage` workflow SHALL 只在 issue `opened`/`reopened` 时运行，权限 MUST 仅为 `contents: read` 与 `issues: write`。分类器 MUST 只输出 `component/*` 与 `route/*` 标签；安全面/blocker MUST 只路由到 `route/needs-human`，不得自动进入 `route/candidate`；论文/方法类 MUST 路由到 `route/needs-repro`。workflow MUST NOT 自动开 issue、自动关闭、自动指派、自动接受；`triage/accepted` MUST 只能由人添加，代码 MUST 断言 workflow 不产出该标签。

#### Scenario: 安全 issue 不进候选

- **WHEN** issue 标题/正文命中密钥、token、越权、围栏等安全词
- **THEN** 分类结果为 `route/needs-human`，标签只有 `component/*` 与 `route/*`，不出现 `route/candidate` 或 `triage/accepted`

#### Scenario: 工作流权限最小

- **WHEN** 读取 `.github/workflows/issue-triage.yml`
- **THEN** 存在 `issues: write` 与 `contents: read`，不存在 `contents: write` 或 `pull-requests: write`

### Requirement: 候选生命周期与人的接受权

系统 SHALL 把 `candidate → accepted` 保留给人；`feedback.py status --status accepted|dismissed|fixed --by human` 是唯一接受/驳回/修复路径。agent MUST NOT 写 `accepted`/`dismissed`/`fixed`。候选被接受后 MUST 走现有 OpenSpec `propose → apply → PR → 三端 gates → 独立 UAT → 人合并`，MUST NOT 存在自动合并或自动改 `main` 的路径。

#### Scenario: agent 不能接受

- **WHEN** agent 执行 `feedback.py status --status accepted --by agent`
- **THEN** 命令以非零退出，台账不新增 `status` 记录

### Requirement: 收敛指标可执行

`feedback.py metrics` SHALL 以滚动窗口（默认 28 天）计算同类问题复发率、候选接受率、修复后回归率。每项 MUST 输出 `numerator`、`denominator`、`formula`；分母为 0 时 `value` MUST 为 `null`。复发率 MUST 按窗口内跨 ≥2 个 ISO 周出现的 fingerprint / 有报告的 fingerprint 计算；接受率 MUST 按有 `accepted`/`fixed` 状态的候选 / 候选计算；回归率 MUST 按 `fixed` 后 `reopened` 的 fingerprint / 曾 `fixed` 的 fingerprint 计算。指标每周跑一次，只用于趋势与复盘，MUST NOT 自动改阈值或预算。

#### Scenario: 每周指标可复算

- **WHEN** 用含跨周报告、`fixed` 后新报告、`accepted` 状态的台账执行 `feedback.py metrics --window-days 28 --format json`
- **THEN** 输出复发率 2/3、接受率 1.0、回归率 1.0，且每项带公式与分子分母

#### Scenario: 分母为零不伪造

- **WHEN** 窗口内没有 `fixed` 记录
- **THEN** 回归率 `value=null`、`denominator=0`，不写成 0

### Requirement: 已批准策略配置不可自行放宽

系统 SHALL 从 `scripts/feedback/policy.toml`（`mini.feedback.policy.v1`）读取预算、配额、频率、自动标签范围、HF 镜像、台账路径与论文复现门槛。配置缺失或 schema 不符时 MUST 直接失败，不得回退到更宽松的默认值。预算/配额/频率/标签范围的任何放宽 MUST 经新的 L3 裁决。

#### Scenario: 策略被钉住

- **WHEN** 运行 `scripts/feedback/tests`
- **THEN** 断言 `weekly_usd=10.0`、`daily_real_trials=30`、`max_repeat=3`、`mock=daily`、`real=weekly`、`auto_labels=["component/*","route/*"]`、`hf=mirror`、台账路径为 `docs/feedback/ledger.jsonl`
