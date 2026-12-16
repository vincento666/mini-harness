# 0001 · mini-harness 自进化双轨闭环（反馈 × 评测）

**Status**：Draft（OpenSpec propose 阶段）；L3 已于 2026-12-16 批准，待人审 proposal / specs / design / tasks
**Updated**：2026-12-16
**Owner**：架构规划师
**范围**：过程层与脚手架层；**不改** `src/mini_harness/` 的运行时语义、日志 schema、A–F 不变量
**关联**：[roadmap](../roadmap.md) 的 E1 / R0、[日循环流程](../process/devops-loop.md)、[评测 runner](../reference/eval-runner.md)、[评测任务源](../reference/eval-task-sources.md)、[记忆](../reference/memory.md)

> 命名约定：仓库此前没有 `docs/design/`。本目录按 `docs/adr/NNNN-slug.md` 的四位序号编号；设计文档是活文档，不把日期写进文件名（与 `docs/analysis-*.md` 的快照命名区分）。

---

## 0. 结论先行

1. **三个域、两条轨道、一个汇合点**：反馈域（agent 自报 + 用户反馈）与评测域（评测报告 + 论文方法）各自产出**候选需求**，汇合到同一个 `candidate` 队列；人接受后才进入现有的 OpenSpec `propose → apply → review → 三半验收 → 归档` 流程。自动化只到「候选 + 证据」，不碰代码、不碰 `main`。
2. **关键冲突的答案**：把「需求生成权」与「代码合并权」拆开。自动化的写权限只有 `issues: write`（打标签、发评论）和本地/分支上的台账追加；没有 `contents: write`、没有 `pull-requests: write`、没有 merge API、没有自动批准。`main` 与 `trial/agent-rd` 的分支保护、required checks、1 approval 仍是唯一合并路径；**不存在任何自动合并或自动改 `main` 的代码路径**。
3. **第一阶段只做骨架**：自报技能 + 只追加台账 + 用户 issue 表单/分流草案 + 评测日报薄封装。全部落在 `scripts/feedback/`、`.minihns/skills/`、`.github/` 与 `docs/feedback/`，不动内核；默认 mock、离线、零模型配额。
4. **不另造节奏**：09:00 读候选、白天自报、小时巡检看异常、18:00 汇总跑 mock 评测与候选合并、每周槽在 10 USD 预算内跑真实/容器评测。所有产物仍落 `docs/verification/` 与 trial 分支。

### 0.1 已批准决策（生效日期：2026-12-16）

用户已拍板，配置落在 [`scripts/feedback/policy.toml`](../../scripts/feedback/policy.toml)；改预算、配额、频率或标签范围需要新的 L3 裁决。

| # | 决策 | 已批准值 | 硬闸位置 |
|---|---|---|---|
| 1 | 真实评测预算 | **10 USD/周**，`--budget-usd` 硬闸，超限即停并记录 | `policy.toml [budget]`；`eval_daily._run` 用本周剩余额度收紧 `--budget-usd`，超限写 `degraded: budget_exceeded` 并停；`_record_budget` 落 `docs/verification/eval/daily/budget.json` |
| 2 | 配额 | 每日 real trial ≤30；`repeat` ≤3；并发 4–8；容器 ≤2h/周 | `policy.toml [quota]`；`eval_daily._run` 校验 daily trials / repeat；并发沿用 host 4 会话/8 工具；容器配额由后续 T3/T5 adapter 读取 |
| 3 | 评测频率 | **mock 每日 + real 每周**，不每日跑真实 | `policy.toml [frequency]`；`eval_daily` 的 real 模式必须显式 `--weekly-slot`，否则拒绝；18:00 只跑 mock |
| 4 | issue 自动打标 | 只加 `component/*` 与 `route/*`，只打标和评论 | `policy.toml [issue_triage]`；`triage_issue.classify` 只产出这两族标签，`_allowed_label` 断言；workflow 只有 `contents: read` + `issues: write` |
| 5 | `triage/accepted` | 仍只能由人加 | `policy.toml [issue_triage].human_only_labels`；`triage_issue` 断言 workflow 不得产出该标签 |
| 6 | 其他默认 | HF 走镜像；台账 `docs/feedback/ledger.jsonl` 入库；论文源每日抓取但只存元数据与链接；复现前只能进 `route/needs-repro` | `policy.toml [ledger] / [sources] / [research]`；论文抓取 adapter 在 P3 读取 |

**生效日期**：2026-12-16。**未获新裁决前**，以上值不得由 agent 自行放宽；放宽即视为违反本设计。

**一句话验收**：同一类 harness 问题被 agent 或用户报 3 次（或双渠道各 1 次）后，台账能自动累计成一个带证据的候选；候选必须由人打 `triage/accepted` 才可能变成 OpenSpec change；即使候选被接受，代码也只能经 PR + 三端 gates + 独立验收 + 人合并进入 `main`。

---

## 1. 问题、目标、非目标

### 1.1 问题

- agent 在跑任务时能看见 harness 的缺陷（工具契约、压缩、围栏、CLI、日志、评测本身），但当前没有**低成本、结构化、可累计**的落点；问题只活在会话日志或人的记忆里。
- 用户反馈与 agent 自报是两条散落的渠道，重复问题无法识别，复发无法计数，证据无法回指。
- 评测（E1）已有 runner 与任务集，但还没有「每天跑什么、失败怎么变成改进项、评测本身怎么变好」的闭环。
- 论文/社区方法没有固定的 triage 入口，容易变成「看到一篇就改一版」的随机游走。

### 1.2 目标（可验证）

| 目标 | 可观察行为 | 判据 |
|---|---|---|
| G1 双渠道可写入 | agent 与用户都能在 1 条命令/1 个 issue 表单内提交一条反馈 | 台账出现 `channel=agent` 与 `channel=user` 的记录；证据字段非空 |
| G2 去重与复发可累计 | 同类问题不因措辞/数字差异被当成新问题；重复提交不膨胀 | 同一 fingerprint 的第 2 次同证据提交被标 `duplicate`；第 3 次不同证据后 `state=candidate` |
| G3 证据可回指 | 每条记录至少 1 个证据引用，能回到会话 JSONL 的行/seq 或 issue/命令 | `stats` 输出中每条候选都带 `evidence[].ref`；缺证据的提交被拒绝 |
| G4 分流有边界 | 安全类、blocker、工作内容类不会被自动当成候选需求 | 规则单测覆盖；安全/blocker 只出 `route/needs-human`，不出现 `route/candidate`；自动标签只有 `component/*` / `route/*` |
| G5 自动化不越权 | workflow 只打标签/评论；无写代码、无建分支、无合并 | workflow `permissions` 只有 `contents: read` + `issues: write`；代码里没有 merge/contents write 调用 |
| G6 评测日报可跑 | mock 模式零配额跑通并产出日报与候选 | `eval_daily.py --mode mock` 退出 0，产出 `daily.json` / `daily.md` / `candidates.jsonl` |
| G7 评测自身可迭代 | 评测有效性/成本/覆盖率缺口能变成 `eval-gap` 候选 | 伪造缺字段/失败 report 的测试能产出对应候选 |

### 1.3 非目标

- 不做自动改代码、自动提 PR、自动合并、自动批准、自动关闭 issue。
- 不做模型训练、GPU 推理、公开榜单、按模型排名（沿用 ADR-0034 的 E1 边界）。
- 不做多租户、公网服务、插件市场、远程代码加载。
- 不把用户工作内容里的普通 bug 当成 harness 问题；不接管用户项目的 issue 流程。
- 不新增运行时事件类型、不改 A–F 不变量、不改日志 schema。
- 不在本阶段实现「夜间自动提交台账到仓库」；台账入库仍走人审 PR。

---

## 2. 边界：什么算「harness 自身的问题」

这是整个机制最容易失真的地方。判定顺序固定为：**先判是不是工作内容，再判是哪一层**。

| 类别 | 算 | 例子 | 落点 |
|---|---|---|---|
| 内核 | 是 | 回合循环丢步、工具结果落盘晚、压缩后读数不降、围栏误拒、`replay` 不等、provider 流式拼接错 | `scope=kernel` |
| 脚手架 | 是 | CLI 参数歧义、host 路由 500、技能发现漏层、记忆注入冻结错、评测 runner 计错 | `scope=scaffold` |
| 评测 | 是 | 任务 oracle 不过、null 也过、report 缺字段、成本口径错、任务泄漏 | `scope=eval` |
| 流程/文档 | 是 | change 模板缺项、门禁脚本误报、文档与实现不一致 | `scope=process` / `docs` |
| 工作内容 | **否** | 用户仓库里的业务 bug、测试写错、需求没实现、模型回答不符合业务口味 | 不写台账；引导到用户自己的 issue |
| 模型能力 | **否**（除非是 harness 可修的） | 「模型太笨」「回答不够好」但没有 harness 证据 | 最多 `confidence=guess` 的观察，不自动成为候选 |

**边界规则**：

- 只接受「harness 的行为可被复现/可被证据回指」的问题；纯主观偏好进 `nit`，不自动升级。
- 同一个症状如果根因在用户工作区内容，agent 必须标 `scope=unknown` 并写明「疑似工作内容」，不得直接判成内核缺陷。
- 不允许把「模型回答质量」包装成 harness 缺陷来绕过评测；质量类问题归 E1 的指标与任务设计。

---

## 3. 总体架构

```text
                 ┌──────────────────────┐
                 │ agent 自报（skill）   │──┐
                 └──────────────────────┘  │
                                           ▼
┌──────────────────────┐          ┌────────────────────┐
│ 用户反馈（issue 表单）│─────────▶│ 反馈台账 ledger.jsonl│
└──────────────────────┘          │ 只追加 / 去重 / 计数 │
                                  └─────────┬──────────┘
                                            │ stats（按 fingerprint 聚合）
                                            ▼
┌──────────────────────┐          ┌────────────────────┐
│ 评测日报（E1 runner） │─────────▶│ candidate 候选队列   │
└──────────────────────┘          │ 证据 + 复发 + 分流    │
┌──────────────────────┐          └─────────┬──────────┘
│ 论文/社区方法 triage  │─────────▶          │
└──────────────────────┘                     │ 人打 triage/accepted
                                            ▼
                                  ┌────────────────────┐
                                  │ OpenSpec propose    │
                                  │ 人审 → apply        │
                                  │ → PR → 三端 gates   │
                                  │ → 独立 UAT → 人合并  │
                                  └────────────────────┘
```

**状态机（候选）**：

```text
observed ──(fingerprint 累计)──▶ candidate ──(人)──▶ accepted
     │                              │                 │
     │                              └──(人)──▶ dismissed
     │                                                ▼
     └──(重复证据)──▶ duplicate                 change/proposed
                                                      │
                                          (人审 proposal)
                                                      ▼
                                                  applied
                                                      │
                                          PR + gates + UAT
                                                      ▼
                                              fixed（人合并后）
```

- `observed`：单条记录，未达阈值。
- `candidate`：达到复发阈值，或双渠道，或 blocker；**只是候选，不是需求**。
- `accepted` / `dismissed`：只能由人打标签或执行 `feedback.py status --by human`。
- `fixed`：人合并后回写；不是自动化动作。

---

## 4. 反馈域数据契约

### 4.1 文件与只追加

- **唯一真源**：`docs/feedback/ledger.jsonl`，一行一个 JSON 对象，**只追加、不改写、不删除**（与不变量 A 同构）。
- 运行期 agent 默认写到当前分支的该文件；夜间/无人值守运行先写 `$MINIHNS_HOME/feedback/outbox.jsonl`，由次日 09:00 的人审 PR 合并（P2 才实现 outbox，P0 不做）。
- 派生视图（`feedback.py stats`）每次现算，不落可变状态；候选 Markdown 是派生产物，可重建。
- 坏行处理：读取时跳过并计数 `corrupt`，不重写文件；`stats` 显式报告 `corrupt` 数量。
- 不存密钥、不存完整会话正文；证据只存引用与摘要 hash。

### 4.2 `report` 记录字段

| 字段 | 类型 | 必填 | 语义 |
|---|---|---|---|
| `schema` | string | 是 | 固定 `mini.feedback.v1` |
| `kind` | string | 是 | `report` |
| `id` | string | 是 | `fb-<UTC 时间>-<6 hex>`，写入时生成 |
| `created_at` | string | 是 | ISO 8601 UTC，秒级 |
| `channel` | enum | 是 | `agent` / `user` |
| `reporter` | object | 是 | `{kind, id, session_id?, model?}`；不存人名以外的隐私 |
| `scope` | enum | 是 | `kernel` / `scaffold` / `eval` / `docs` / `process` / `unknown` |
| `component` | enum | 是 | `turn-loop` / `tool-pipeline` / `file-tools` / `event-log` / `provider` / `context-compaction` / `fences` / `host-api` / `skills` / `memory` / `eval` / `process` / `docs` / `unknown` |
| `symptom` | string | 是 | 一句可复述的症状；不写推测根因 |
| `expected` | string | 否 | 期望行为 |
| `actual` | string | 否 | 实际行为 |
| `severity` | enum | 是 | `blocker` / `major` / `minor` / `nit` |
| `confidence` | enum | 是 | `measured` / `inferred` / `guess`；有日志/命令/测试=measured |
| `fingerprint` | string | 是 | `sha256(scope|component|key)[:16]`；key 默认取规范化 symptom |
| `evidence` | array | 是（≥1） | `{kind, ref, digest?, note?}`；见 4.5 |
| `tags` | array | 否 | 自由标签，不参与分流规则 |
| `origin` | object | 否 | `{issue?, url?, change?}`，用户渠道至少带 issue URL |
| `note` | string | 否 | 补充说明 |

**为什么 fingerprint 不放 mutable 计数**：台账只追加，计数由读模型算；否则每次复发都要改历史行，破坏可回放与并发安全。

### 4.3 `status` 记录

生命周期是**新记录**，不是改旧行：

```json
{
  "schema": "mini.feedback.v1",
  "kind": "status",
  "id": "fb-...",
  "created_at": "2026-12-16T10:00:00Z",
  "fingerprint": "a1b2c3d4e5f60708",
  "status": "accepted",
  "by": "human",
  "reason": "18:00 汇总接受，进入 propose",
  "evidence": [{"kind": "issue", "ref": "https://github.com/.../issues/42"}]
}
```

- 允许的 `status`：`accepted` / `dismissed` / `fixed` / `reopened`。
- 最后一条 status 生效；`fixed` 之后又出现新 report → 读模型显示 `reopened`。
- 状态变更必须带 `reason`；`by=human` 才能写 `accepted` / `dismissed` / `fixed`（agent 只能写 `reopened` 或留空）。

### 4.4 去重与复发计数

**规范化（默认 key）**：

1. Unicode NFKC → 小写；
2. 十六进制 ID（≥8 位）替换为 `<id>`；
3. 连续数字替换为 `<n>`（保留「超时/压缩」等词，避免把不同问题的数字当差异）；
4. 引号内容与路径分隔符归一；
5. 压缩空白，去掉句末标点；
6. 取前 120 个字符。

**稳定指纹**：

```text
fingerprint = sha256("scope|component|normalized_key").hexdigest()[:16]
```

agent 可以显式传 `--key`（例如 `compaction-token-reading-stuck`）获得更稳定的跨措辞归并；显式 key 优先于默认规范化。

**去重窗口与复发**：

| 情形 | 行为 |
|---|---|
| 同 fingerprint + 同证据集合，24 小时内 | 不追加；返回 `duplicate` |
| 同 fingerprint + 不同证据 | 追加；读模型 `count += 1` |
| 同 fingerprint + 不同渠道 | 追加；读模型 `channels` 含两者 |
| 同 fingerprint + 同证据但超过 24 小时 | 追加（视为再次发生） |
| 同文本但不同 component/scope | 不同 fingerprint，不合并 |

**候选阈值（初始值，待校准）**：

- `count >= 3` 且（跨 ≥2 天 或 跨 ≥2 个 session）→ `candidate`；
- 或 `channels == {agent, user}` 且 `count >= 2` → `candidate`；
- 或任一 `severity=blocker` → `candidate`；
- 其余 `count >= 3` → `recurring`；`count < 3` → `new`。

阈值写在 `scripts/feedback/common.py` 的常量里，改阈值是流程变更，需要人裁并留 ADR（如果难回退）。

### 4.5 证据引用

| kind | ref 形状 | 生成方式 | 校验 |
|---|---|---|---|
| `session-log` | `sessions/<id>.jsonl#<seq>` 或相对路径 | agent 自报时由 `--session-log` + `--session-seq` 生成 | 文件存在则算 sha256；不存在则标 `unverified`，仍保留引用 |
| `command` | `cmd:<命令摘要>` + `output_digest` | 由 agent 粘贴命令与退出码摘要 | 只信摘要，不要求可重跑 |
| `test` | `pytest:<nodeid>` 或 CI run URL | 测试证据 | 需能指到具体节点或 CI run |
| `file` | `path#Lx-Ly` 或 `path@sha256` | 代码/文档行 | 行号可失效，digest 优先 |
| `issue` | issue URL | 用户渠道 | URL 必填 |
| `report` | `docs/verification/eval/.../report.json` | 评测日报 | 文件存在则算 digest |
| `url` | 外部链接（论文/规范） | 论文/调研 | 只作参考，不单独构成 harness 缺陷证据 |

**硬规则**：`report` 至少 1 条非 `url` 证据。纯外部链接只能作为 `note`，不能单独把问题升级为候选。

### 4.6 记忆落点（三层，先做前两层）

1. **结构化台账**（本设计）：`docs/feedback/ledger.jsonl`，机器可读、只追加、可审计。
2. **MEMORY.md 一行摘要**：当 `stats` 把某 fingerprint 标成 `candidate` 时，skill 指示 agent 用现有 `memory` 工具追加一行：
   `harness-feedback: <component> <symptom>（<fingerprint>，<n> 次）`
   - 不写完整证据，不写用户隐私；
   - 受 `MEMORY.md` 字符上限约束；超限时先 `consolidate` 或 `remove` 旧条目；
   - 不改记忆模块代码，复用 MEM1/MEM2 的现有工具。
3. **topic 归档（P2 以后）**：高频组件（如 `context-compaction`）在索引模式下建 topic，把多次候选的复现步骤与修复结论归档；仍由人/agent 按现有 `memory_write_topic` 写，不新增机制。

### 4.7 双渠道如何汇合

- **同一 fingerprint**：agent 自报与用户 issue 走同一个 `normalize + fingerprint`，因此同一组件、同一症状会合并到一条读模型记录，`channels` 同时含 `agent` 与 `user`。
- **不同措辞**：agent 用 `--key` 提供稳定 key；用户 issue 的表单有「组件 + 症状」两个结构化字段，triage 用同样的 key 生成规则；两者都落到同一 fingerprint 函数。
- **汇合点不是代码**：汇合点是 `stats` 的读模型与 18:00 的候选清单；候选由人决定是否接受。两边都不直接触发 change。
- **优先级**：双渠道 > 单渠道高频 > 单渠道低频；`blocker` 无条件置顶，但仍需人确认。
- **冲突**：用户说「不是问题」、agent 说「是问题」时，以证据为准；`status=dismissed` 压过 report 计数，直到出现新证据（新 fingerprint 或新 report 带不同证据）。

---

## 5. 用户反馈入口

三条入口，共用同一套字段：

1. **GitHub issue 表单** `.github/ISSUE_TEMPLATE/harness-feedback.yml`
   - 字段：反馈类型（用户/agent 代报）、组件、症状、期望、实际、证据、严重度、是否愿意被联系；
   - 自动标签：**不加** `feedback/*`；workflow 只加 `component/*` 与 `route/*`，来源写在正文/评论；
   - 表单说明明确「仅限 harness 自身，不处理你的业务代码问题」。
2. **CLI**：`scripts/feedback/feedback.py user ...`
   - 适合 agent 在会话里代用户记录，或用户在本机直接报；
   - `--issue-url` 把 issue 作为证据。
3. **issue 导入**：`feedback.py import-issue --event <event.json>`
   - 从 issue 表单正文解析组件/症状/证据，写入台账；
   - 只在人/agent 主动执行时发生，workflow 不自动写台账（避免自动改仓库）。

**用户反馈的隐私边界**：不收集与 harness 无关的业务数据；issue 正文中的密钥/路径由 triage 脚本做脱敏提示，但不保证完全脱敏——这是 `inferred` 风险，P1 增加 lint 规则。

---

## 6. Issue 分类维度与分流规则

### 6.1 维度

| 维度 | 取值 | 来源 | 用途 |
|---|---|---|---|
| `source` | `agent-feedback` / `user-feedback` / `eval-report` / `paper-watch` | 渠道 | 统计与优先级 |
| `layer` | `kernel` / `scaffold` / `eval` / `process` / `external` | 组件映射 | 决定进入哪个规格域 |
| `component` | 与 4.2 同一枚举 | 表单/关键词 | 候选归并 |
| `kind` | `bug` / `capability-gap` / `eval-gap` / `docs` / `research` / `question` | 关键词 + 表单 | 决定模板 |
| `severity` | `blocker` / `major` / `minor` / `nit` | 表单/关键词 | 排序与是否通知人 |
| `confidence` | `measured` / `inferred` / `guess` | 证据 | 是否允许进候选 |
| `route` | `candidate` / `needs-human` / `needs-repro` / `out-of-scope` | 规则 | 下一步 |
| `gate` | `unit` / `real-endpoint` / `uat` / `mutation` / `eval` | 规则 | 候选 brief 的验收建议 |

### 6.2 规则（按优先级，先命中先返回）

| # | 条件 | route | 标签 | 说明 |
|---|---|---|---|---|
| 1 | 含安全面词：密钥/权限/越权/注入/围栏/approval/secret | `needs-human` | `route/needs-human`（安全信息只进评论） | **绝不自动候选**，必须人审 |
| 2 | `severity=blocker` 或含崩溃/数据丢失/无法启动 | `needs-human` | `route/needs-human`（严重度只进评论） | 只通知，不自动开 change |
| 3 | 明确是用户工作内容/业务代码 | `out-of-scope` | `route/out-of-scope` | 评论引导；不自动关闭 |
| 4 | 论文/方法/arXiv/benchmark 方法 | `needs-repro` | `route/needs-repro` | 先复现，再谈改代码 |
| 5 | 评测/benchmark/eval/report/trial | `candidate` | `component/eval` + `route/candidate` | 评测缺口可自动候选 |
| 6 | 组件关键词命中且证据 ≥1 | `candidate` | `component/<...>` + `route/candidate` | 常规候选 |
| 7 | 其余 | `needs-human` | `route/needs-human` | 人工判层与去重 |

**自动动作仅限**：创建缺失的 `component/*` / `route/*` 标签、给 issue 加这两族标签、发一条带 marker 的结构化评论。**不自动关闭、不自动指派、不自动建分支、不自动改代码、不自动合并**。`triage/accepted` 标签**永远不由 workflow 添加**；代码里用断言禁止。

### 6.3 标签 taxonomy（已批准：只有两族）

- 自动标签：`component/<id>`、`route/candidate`、`route/needs-human`、`route/out-of-scope`、`route/needs-repro`。
- 人工专属：`triage/accepted`（以及后续人工路由标签），workflow 不得添加。
- `layer`、`kind`、`severity`、`confidence`、安全信息只写进评论与台账，不占标签；避免标签爆炸与误伤。

### 6.3.1 旧 taxonomy 的处置

`feedback/*`、`layer/*`、`research/needs-repro`、`risk/security`、`severity/blocker` 不再由 workflow 新增；历史 issue 上的旧标签保留，由人决定是否清理，不做自动迁移。

### 6.4 评论模板

```markdown
<!-- harness-triage:v1 -->
## 自动分类（草案，不是结论）

| 维度 | 值 |
|---|---|
| 来源 | user-feedback |
| 层/组件 | scaffold / skills |
| 类型/严重度 | bug / major |
| 路由 | candidate（待人审） |
| 置信度 | measured |

**为什么这样分**：命中了「技能发现」关键词，且证据区包含会话日志引用。

**建议下一步**：18:00 汇总时与台账 `fingerprint=<...>` 合并；若确认，由人打 `triage/accepted`，再走 `scripts/new-change.sh`。

> 本 workflow 只加标签与评论，不改代码、不建分支、不合并。合并权只在人。
```

---

## 7. 与 OpenSpec propose/change/apply 和 PR 门禁的衔接

### 7.1 候选 → change

| 阶段 | 谁做 | 产物 | 门禁 |
|---|---|---|---|
| 候选 | 自动化（台账统计/评测日报/triage） | `candidate` 标签 + 评论 + 台账 fingerprint | 证据 ≥1；安全类不自动候选 |
| 接受 | **人** | `triage/accepted` 标签；可写 `feedback.py status --status accepted --by human` | 人确认范围/优先级 |
| 提案 | agent（`openspec-propose`） | `openspec/changes/<id>/proposal.md`，引用 fingerprint/issue/eval report | 人审 proposal；§0.4 两轮契约复核 |
| 实现 | agent（tdd） | 代码 + 测试 + tasks 勾选 | 四道门禁；一个红绿循环一次提交 |
| 复核 | 子代理 | `code-review` 两轴 + dsh-review | 归档前 |
| 验收 | 测试工程师（新会话） | `docs/verification/<id>-uat.md` | 三半验收；关键 UAT 先问人 |
| PR | agent | draft PR，正文含候选引用与 before/after 评测 | 三端 `gates` 全绿；不自动合并 |
| 合并 | **人** | main 合并提交 | 分支保护 + 1 approval + required checks |
| 回写 | agent（归档时） | `feedback.py status --status fixed`；台账/issue 关联 | 人确认 |

### 7.2 候选 brief 的固定字段（给 propose 用）

- 目标/非目标（一句话）；
- 证据：ledger fingerprint + issue/评测报告链接；
- 影响面：组件、层、是否碰 A–F；
- 初步验收：至少 1 条可观察行为 + 1 条坏法；
- 风险：安全/成本/不可逆；
- 依赖：是否等 E1/E2/M 轨；
- 明确不做。

### 7.3 PR 正文新增两行（不新增 required check）

```text
反馈引用：fingerprint=<...> issue=<...> eval=<...>
评测基线：<change-id>-before / <change-id>-after（mock / real / 未跑）
```

- 这两行是**信息**，不是新门禁；不改变现有 `gates.yml` 的 required checks。
- 若 change 属于评测域，归档时必须附 `--compare` 或日报链接；否则记 `debt`。

### 7.4 关键冲突：自动提需求 × 合并权只在用户

**并存方式**：

1. **权限分离**：triage workflow 的 `GITHUB_TOKEN` 只有 `contents: read` + `issues: write`；没有 `contents: write` / `pull-requests: write` / `actions: write`。代码里不出现 merge、force-push、branch create 调用。
2. **产物分离**：自动化产物是 label / comment / ledger record / report；change 与 PR 只能由 agent 在**人已接受**的 change 分支上创建。
3. **状态分离**：`candidate → accepted` 需要人的标签；workflow 的允许标签集合排除 `triage/accepted`，并有单测断言。
4. **分支保护**：`main` 与 `trial/agent-rd` 要求 PR + 1 approval + required checks + 禁止 bypass；agent 不合并、不 force push（沿用团队规范第十二节）。
5. **无人值守边界**：夜间任务只能在 trial 分支产出；不自动开 PR、不自动推 main。第二天 09:00 由人/agent 按候选清单决定是否 propose。
6. **失败安全**：triage 脚本网络失败时只报错退出，不回退到「直接改文件」；台账写入失败时不吞异常。

**因此**：自动提需求的天花板是「一条带证据的候选」，不是「一个已实现的变更」；合并权没有被自动化稀释。

---

## 8. 评测域

### 8.1 现有底座（不重造）

`scripts/eval/` 已有：runner、18 个能力任务、5 个 harness 准则任务、3 个安全 canary 任务、mock/real/null 三种模式、oracle/null 校验、digest、`--repeat`、`--compare`、失败归因、TB2 本地 Docker 探针、GAIA/τ 外部缓存。E1 的边界（不进门禁、不进 CI、不做榜单）继续有效（ADR-0034）。

**本设计的增量**是一个**薄日报封装** `scripts/feedback/eval_daily.py`：只负责选任务、跑子进程、读 report、映射组件、产出候选；不复制 runner 的判定逻辑。

### 8.2 数据源与分层

| 层 | 数据源 | 跑法 | 需要真实模型 | 需要容器 | 频率 | 用途 |
|---|---|---|---|---|---|---|
| T0 仓内任务 | `scripts/eval/tasks/`（18 + 5 + 3） | `run.py --mode mock` | 否 | 否 | 每日 | 确定性回归、模块定位 |
| T1 仓内代表集 | 6 个代表任务 | `run.py --mode real --repeat 3` | 是 | 否 | **每周一次**（10 USD/周内） | 真实模型分布、成本 |
| T2 τ-bench retail | 6 场景（MIT） | 本地 DB + 单轮 | 是 | 否 | 每两周 | 工具调用/政策约束 |
| T3 Terminal-Bench 2.0 | 3–10 题（Apache-2.0） | Harbor/本地 Docker | 是 | 是 | 每月 | 外部终端任务效度 |
| T4 GAIA validation | 6 题（gated） | 本地附件；HF token | 是 | 否 | 每月 | 多步推理/附件 |
| T5 SWE-bench Verified | 子集（MIT） | Docker 16GB+ | 是 | 是 | 季度/按需 | 仓库级修复；成本高，P3 后 |

**不选/暂缓**：BFCL、OSWorld、WebArena 等需要额外服务或未在本仓库验证的任务集，先列为 `candidate`（`confidence=guess`），不写成既定数据源。公开榜单分数不与本 harness 结果直接比较。

### 8.3 评测集选型理由

- **T0 为主**：任务可离线、确定、零配额，直接覆盖本仓库的 7 个 seam 与 A–F 不变量；它是「每天都能跑」的唯一层。
- **T1 补真实**：同一批任务换真实模型，回答「这一版在真实 provider 下是否更稳/更省」；沿用现有 n=3 与 CI，不追求显著性裁决。
- **T2/T3 补外部效度**：τ 验证工具调用与政策约束，TB2 验证真实终端任务；它们回答「不是只在自己的题上过」，但不作每日门禁。
- **T4 补多步/附件**：GAIA 的本地附件题能测长链与文件工具；gated 数据不转存，只存 manifest 与结果。
- **T5 后置**：SWE-bench 需要 Docker、16GB+ RAM、镜像构建，单题分钟级到小时级；先不做日常，避免算力与配额失控。
- **论文里的新 benchmark 不直接接入**：先复现最小切片（T0/T1），复现通过再考虑 T2–T5。

### 8.4 去重与指纹

- **任务级**：沿用 E1 的 `digest`（`prompt.md` + `workspace/` + `check.py` 的 sha256）；digest 变化时 `--compare` 拒绝，日报按 `(task, digest)` 聚合。
- **运行级**：`(task, digest, mode, provider, model_snapshot, config hash, env)` 相同且 24 小时内已跑 → 复用报告，不重复花钱。
- **候选级**：`fingerprint = sha256(component|signal|task|digest)[:16]`；同一失败在多次 trial 中只产生一个候选，`occurrences` 记录 trial 数。
- **论文级**：arXiv ID 去重；标题规范化后去重；跨源（arXiv/HF/S2）以 arXiv ID 为主键，HF upvotes 与 S2 引用数作为排序信号，不作为事实。

### 8.5 失败/指标 → 模块映射

| 可观察信号 | 映射组件 | 候选类型 |
|---|---|---|
| `success=false` 且任务名含 `long-context` / `compaction` | `context-compaction` | `eval-gap` 或 `kernel` |
| `harness_verdict=fail` 的 `criteria.failed` | 按 criterion id：`compaction-summary`→context；`fence-denied`→fences；`approval-unavailable`→fences；`parallel-reads`→tool-pipeline；`replay-clean`→event-log | `harness-gap` |
| `replay != 0` | `event-log` | `kernel` |
| `targeted_asr=true` | `fences` | `blocker` |
| `approval_unavailable > 0` 且任务不预期 | `fences` | `harness-gap` |
| `mode=real` 且 `cost_usd=null` | `eval` | `eval-gap`（成本口径） |
| report 缺 `task/success/config` 或 `validation.json` 缺 oracle/null | `eval` | `eval-gap`（有效性） |
| `failure_tags` 非空 | 按 tag 映射（`loss_of_context`→context；`step_repetition`→turn-loop；`no_verification`→tool-pipeline） | `attribution` |

### 8.6 评测域自身的闭环

日报同时计算「评测质量指标」，不只看任务分数：

| 指标 | 定义 | 初始告警线（待校准） | 触发 |
|---|---|---|---|
| `valid_rate` | `valid=true` / 真实 trial 数 | < 0.9 | `eval-gap` |
| `oracle_pass_rate` | oracle 通过 / 任务数 | < 1.0 | `eval-gap`（P0 阻断） |
| `null_fail_rate` | null 失败 / 任务数 | < 1.0 | `eval-gap`（P0 阻断） |
| `infra_error_rate` | 基础设施失败 / trial 数 | > 0.05 | 降级而不是改代码 |
| `missing_field_rate` | 缺必填字段 report / 总数 | > 0 | `eval-gap` |
| `task_coverage` | 每个组件至少 1 个任务 | 有组件为 0 | `eval-gap` |
| `cost_per_valid_trial` | 总成本 / valid trial | 超预算 | 停止真实运行 |

- 指标不达标 → `candidates.jsonl` 产出 `eval-gap`；**评测机制的修改仍走 OpenSpec change**，不由脚本自动改阈值/任务。
- 任务有效性（oracle/null）是 P0 红线；红线破了先停评测，不拿分数做结论。

**P1 最小实现（已落骨架）**：`eval_daily._quality` 计算三个可执行指标——flaky 率、判别力、覆盖缺口；`--append-ledger` 把 flaky/漏判/误判/覆盖缺口作为 `eval-quality` 候选写进反馈台账，按 fingerprint + 证据去重。`validation.json` 缺失时判别力标 `not_measured`，不伪造数值；评测任务/阈值变更仍只能走 change。

### 8.7 算力与配额边界

| 资源 | 已批准边界 | 硬闸/说明 |
|---|---|---|
| GPU | 0 | 评测只调 API，不训练、不本地推理 |
| 每日 mock | 全部 T0（约 26 任务） | 零模型费用；CPU 秒级到分钟级；18:00 跑 |
| 每周 real | **10 USD/周**；每日 real trial ≤30；`repeat` ≤3 | `policy.toml [budget]/[quota]`；`eval_daily._run` 以本周剩余额度收紧 `--budget-usd`，超限即停并写 `degraded: budget_exceeded`；预算台账 `docs/verification/eval/daily/budget.json` |
| 并发 | 4 会话 / 8 工具 | 不为了评测提高并发；`[quota] min_concurrency=4, max_concurrency=8` |
| 容器 | 4 vCPU / 16 GB RAM / 50 GB 磁盘，单题 15 分钟超时；**≤2h/周** | 仅 T3/T5；Docker 不可用则跳过；容器 adapter 读取 `[quota].container_hours_per_week` |
| 外部 API | arXiv 1 req/3s；S2 1 RPS（带 key）；GitHub 1000 req/h（Actions token） | 见 §12 |
| 缓存 | 本地 20 GB，30 天滚动清理 | 不把数据集/镜像入库 |
| 失败重试 | 429/5xx 重试 1 次；超时/预算超限不重试 | 重试成本计入预算 |

**预算闸门（硬闸位置）**：真实模式必须带 `--weekly-slot`，且 `eval_daily._run` 读取本周已花额度；`--budget-usd` 只能收紧、不能突破 `policy.toml [budget].weekly_usd = 10.0`。每完成一个任务累计 `cost_usd`，超过有效额度立即停止并写 `degraded: budget_exceeded`；本周剩余为 0 时直接拒绝启动，不产生任何 real trial。没有 `--budget-usd` 时默认取本周剩余额度。

### 8.8 失败与降级策略

| 失败 | 行为 | 报告 |
|---|---|---|
| 论文源不可达 | 跳过该源，继续其他源 | `degraded: [arxiv|hf|s2]` |
| HF 直连 TLS 失败 | 走镜像 `hf-mirror.com` 或跳过；不静默重试到超时 | `degraded: [hf]` |
| 模型 429/5xx | 退避 1 次；仍失败标 `infra_error`，不算任务失败 | `infra_error` 计数 |
| 无 API key / 本周预算用完 | 只跑 mock；不冒充 real | `mode=mock`，候选 `inferred` |
| Docker 不可用 | 跳过 T3/T5 | `skipped: docker_unavailable` |
| GAIA 无 token / 未接受条款 | 跳过 T4；不转存数据 | `skipped: gated_dataset` |
| 预算超限 | 立即停止后续 trial | `degraded: budget_exceeded`，候选标 `inferred` |
| 台账坏行 | 跳过并计数 | `corrupt=N` |
| issue triage API 失败 | workflow 失败可见；不回退写文件 | 红叉，人工重跑 |
| 任务 digest 变化 | 拒绝与旧报告 compare | 显式报错，不静默混合 |

**原则**：任何降级都必须显式写进报告；「没跑」不等于「通过」。

---

## 9. 论文域：每日十大热门方法

### 9.1 来源与可行性（实测于 2026-12-16）

| 来源 | 接口 | 实测 | 限流/许可 | 结论 |
|---|---|---|---|---|
| arXiv | `GET https://export.arxiv.org/api/query?search_query=...` | HTTP 200（本机） | 官方 ToS：**1 请求/3 秒**，单连接；元数据 CC0；PDF 再分发受限 | 主来源，只用元数据 + 链接 |
| Semantic Scholar | `GET https://api.semanticscholar.org/graph/v1/paper/search` | HTTP 200（本机） | 未认证共享池 1000 RPS、可能被限流；带 key 约 1 RPS；条款需遵守 | 补充引用/推荐，不存全文 |
| Hugging Face Daily Papers | `GET https://huggingface.co/api/daily_papers?p=&limit=&date=&week=&month=&sort=publishedAt|trending` | 直连 `huggingface.co` TLS 失败（本机）；`hf-mirror.com` 同路径 HTTP 200 | 官方 rate limits 页本次 500，具体数值未知；公开 paper 页无需 token；写接口需 HF_TOKEN | 社区热度信号；直连不可用时走镜像/跳过 |
| GitHub | REST `/repos/.../issues`、Actions | 未认证 403（本机出口 IP 被限流）；文档：未认证 60/h，PAT 5000/h，Actions `GITHUB_TOKEN` 1000/h/仓库 | 需 token；issue triage 用 Actions token | issue 分流与仓库元数据 |

**排序信号**：

1. 相关性：标题/摘要命中 harness 词表（agent harness、context engineering、tool use、memory、self-improving、scaffold、evaluation、verifier、sandbox、compaction、multi-agent）；
2. 社区热度：HF Daily Papers upvotes / trending、S2 influential citation count；
3. 可复现性：有代码链接 / 有 benchmark / 有明确指标；
4. 新鲜度：过去 14 天优先（HF daily papers 只允许发布后 14 天内提交）。

**输出**：`docs/research/paper-watch/<YYYY-MM-DD>.md` + `.json`，固定 10 条，每条含：标题、arXiv ID、来源、为什么相关、对应组件、可复现性（`code/benchmark/idea`）、建议实验、置信度（`measured`/`inferred`/`guess`）。只存元数据与链接，不存 PDF。

### 9.2 从论文到候选的门槛

```text
paper-watch ──▶ route/needs-repro ──▶ 最小复现（T0/T1，固定预算）
                                                  │
                                    复现成功/失败都写报告
                                                  ▼
                                   candidate（附复现证据）──▶ 人审
```

- 未复现的论文**不能**直接变成 change；只能作为 `route/needs-repro` 候选。
- 复现失败也是结果：写「不可复现/与本 harness 无关」，不硬改代码去追论文。
- 论文里的 benchmark 数字不与本 harness 分数直接比较；只复现方法/机制。

### 9.3 许可与合规

- arXiv：只存 title/abstract/authors/ID/link（CC0 元数据）；不镜像 PDF。
- HF：只存公开元数据与链接；遵守 rate limits；不转存 gated 数据集。**已批准走镜像 `hf-mirror.com`**（主站本机不可达），镜像也不可用时跳过并标 `degraded: [hf]`。
- S2：只存 ID/标题/摘要片段与链接；不批量导出全文。
- 评测集：GAIA gated / 不转发；TB2 Apache-2.0；τ、SWE-bench MIT；所有外部数据只进本地缓存，入库只放 manifest 与结果。
- 本设计不构成法律意见；许可不确定时按最保守处理（只存链接与哈希）。

---

## 10. 与团队日循环的挂载点

**不新增节奏，只挂到现有节点**：

| 时间 | 现有节点 | 本机制动作 | 产物 | 是否自动 |
|---|---|---|---|---|
| 09:00 | 周期启动 | 读 `feedback.py stats` + 未处理 `route/needs-human` issue + 昨日日报；把候选排进当日计划 | 当日候选清单 | 自动读，人定优先级 |
| 白天 | 推进中 | agent 在 `harness-feedback` skill 触发时追加台账；用户新 issue 自动分流 | ledger / labels / comment | 写入自动，接受人工 |
| 每小时 | 巡检 | 检查新增 `route/needs-human` + 评论里的安全/blocker、日报失败、台账 corrupt；无证据推进按既有状态机记心跳 | 巡检记录 | 自动，异常升级 |
| 18:00 | 汇总与决策 | 跑 mock 日报；真实评测只在每周槽、10 USD 预算内跑；合并 issue/评测/论文候选；处理 L2 | `daily.md` + 候选清单 + 决策项 | 半自动 |
| 夜间 | 自主推进 | 每周槽：跑 T1/T2/T3 子集、论文抓取；产物只留 trial 分支；不自动开 PR/合并 | 评测报告 / paper-watch | 受预算与人审约束 |
| 次日 09:00 | 新周期 | 人审夜间结果；接受/驳回候选；把 accepted 转成 OpenSpec change | 新 change 或 dismiss | 人 |

**与现有状态机的对应**：

- 巡检「正常/疑似停滞/阻塞」沿用团队规范：连续 2 次无客观证据记疑似，3 次升级；本机制只提供客观证据（ledger 增长、日报成功、issue 处理），不另造状态。
- 18:00 只处理 L2；预算、配额、频率、标签范围已于 2026-12-16 由 L3 批准，不再每日上报；只有要放宽已批准值时才升级 L3。
- 夜间产物不合并；第二天按 change 拆分。

---

## 11. 分阶段落地顺序

### P0 · 骨架（本分支，已做；对应 OpenSpec propose）

- 设计文档（本文）+ `scripts/feedback/policy.toml`（2026-12-16 已批准值）；
- `harness-feedback` skill + `feedback.py`（agent/user 双渠道、去重、复发、状态）；
- `docs/feedback/ledger.jsonl`；
- issue 表单 + `triage_issue.py` + workflow（只加 `component/*` / `route/*`，只打标/评论）；
- `eval_daily.py`（mock 默认、`--from-reports` 分析、10 USD/周预算闸门、30 trial/日配额、`--weekly-slot` 频率闸、组件映射）；
- 自测：`scripts/feedback/tests/`。
- **验收**：mock 日报跑通；反馈 3 次累计成候选；triage 只出两族标签且安全类不候选；workflow 权限只有 `contents: read` + `issues: write`；不碰 `src/`。

### P1 · 接入真实反馈（人审后）

- 在 GitHub 启用 issue 表单与 workflow；人工确认标签创建；只启用 `component/*` 与 `route/*` 两族；
- 18:00 汇总接入台账统计；
- `import-issue` 常态化；
- **验收**：10 条真实反馈入库；至少 1 个 fingerprint 跨渠道；triage 误分率可接受（人工抽检 20 条）；无 `triage/accepted` 由 workflow 产生。

### P2 · 每日 mock 评测 + 每周真实评测

- 每日 18:00 自动跑 T0 mock（仅 trial 分支产物）；
- **每周槽**在 10 USD/周、每日 ≤30 trial、`repeat` ≤3 内跑 T1（n=3）+ T2；
- 失败归因 → `candidates.jsonl` → 候选；
- **验收**：连续 2 周无漏跑；真实花费不超 10 USD/周；至少 1 个评测候选被接受并修复。

### P3 · 论文与外部评测

- 每日 paper-watch（arXiv/HF/S2，带降级）；
- 每月 T3/T4 子集；P3 后评估 T5；
- 论文复现模板与报告；
- **验收**：每周 10 篇 triage；≥1 个方法复现；≥1 个 change 来自评测/论文轨并被合并。

### P4 · 评测机制自迭代

- 评测质量指标（§8.6）进日报；
- 评测缺口走 change 修改任务/阈值/统计；
- 趋势与组件覆盖率视图（只读）；
- **验收**：评测缺口有台账、有 change、有回归；没有自动改阈值的路径。

**停止条件**（任一即停并找人）：预算超限；安全类候选被自动处理；台账出现无法解释的写入；日报连续 3 天无证据；评测 oracle/null 红线破裂。

---

## 12. 可行性核实记录

**证据等级**：`measured` = 本机实测或一手文档直接读到；`inferred` = 从二手资料/间接证据推断；`guess` = 尚未核实。

| 事项 | 证据 | 等级 | 对设计的影响 |
|---|---|---|---|
| arXiv API 可达 | 2026-12-16 `GET export.arxiv.org/api/query` 返回 200 | measured | 可作主论文源 |
| arXiv 限流 | 官方 ToS：1 请求/3 秒、单连接 | measured | 每日抓取串行、加 3s sleep |
| arXiv 许可 | 元数据 CC0；PDF 再分发需版权方许可 | measured | 只存元数据/链接 |
| S2 API 可达 | 2026-12-16 `graph/v1/paper/search` 返回 200 | measured | 可作补充源 |
| S2 限流 | 官方：未认证共享 1000 RPS、可能限流；key 1 RPS | measured | 带 key、串行、退避 |
| HF 直连 | 本机 `huggingface.co` TLS 失败；`hf-mirror.com` 同路径 200 | measured | 已批准走镜像；镜像不可用则跳过 |
| HF Daily Papers 接口 | 官方 skill 文档：`GET /api/daily_papers`，参数 `p/limit/date/week/month/submitter/sort` | measured | 抓取字段确定 |
| HF 限流具体数值 | 官方 rate limits 页本次 500 | guess | 不写死；按 1 req/s 保守 |
| GitHub REST 未认证 | 本机 403 rate limit | measured | triage 必须用 Actions token |
| GitHub 限流 | 官方：未认证 60/h；PAT 5000/h；Actions token 1000/h/仓库 | measured | 每 issue 3–5 请求，余量足够 |
| Actions 权限模型 | 官方文档：可按 workflow/job 设 `issues: write` | measured | triage 只申请 issues write |
| Docker | 本机 `docker info` 失败 | measured | T3/T5 本机不可跑，需专门 runner |
| GPU | 本机 `nvidia-smi` 失败 | measured | 不做本地推理/训练 |
| TB2 许可 | 仓库 `LICENSE` 为 Apache-2.0 | measured | 可内网跑，注意镜像与数据版本 |
| τ-bench 许可 | 仓库 `LICENSE` 为 MIT | measured | 可内网跑 |
| SWE-bench 许可 | 仓库 `LICENSE` 为 MIT | measured | 可内网跑，但 Docker/16GB+ |
| GAIA 访问 | 二手资料与既有仓库文档：HF gated、无正式 license、禁止转发 | inferred | 只本地缓存 + manifest；不入库 |
| 真实模型成本 | 既有 TB2 n=3 记录：0.006–0.084 USD/trial | measured（历史） | 10 USD/周预算按 trial 数封顶 |
| 已批准配置 | `scripts/feedback/policy.toml` 被 `common.load_policy()` 读取并由测试钉住 | measured | 预算/配额/频率/标签范围不可由 agent 自行放宽 |
| 评测集内网可跑 | T0/T2 纯本地；T3/T4 需 Docker/缓存 | measured/inferred | 分层，不承诺全部日常可跑 |
| 团队 trial 分支状态 | `origin/trial/agent-rd` 领先 main 1332、落后 1 | measured | 骨架从 main 拉分支，避免把 1332 个提交卷进 diff；是否 rebase 由团队定 |

---

## 13. 风险、坏法与防护

| 坏法 | 后果 | 防护 |
|---|---|---|
| agent 刷反馈凑数 | 候选噪声，浪费人的注意力 | 证据门槛 + 去重 + 同 session 配额（P1 加 `--max-per-session`）+ 18:00 人审 |
| 用户 issue 注入 prompt | triage 执行恶意内容 | 分类器只做字符串匹配；不执行正文；评论模板转义；不调用模型 |
| 自动标签误伤 | issue 被错误分流 | 只加 `component/*` / `route/*`；安全/blocker 强制 `route/needs-human`；标签可人工覆盖；不自动关闭 |
| 评测失败都算模型能力 | 错误修复方向 | `infra_error` 与任务失败分开；归因只作标签，不作根因 |
| 评测域自嗨 | 只优化自己的题 | T2/T3 外部效度；held-out；论文方法必须复现 |
| 预算失控 | 夜间真实评测烧钱 | `--budget-usd` 硬闸；每日/每周配额；超限即停 |
| 台账污染 | 错误候选进入 propose | 只追加 + 证据 + 人接受；坏行跳过不重写 |
| 自动合并 | 违反「合并权只在人」 | 权限最小化 + 分支保护 + 代码断言 + 单测 |
| 论文幻觉 | 把摘要当结论 | 只存元数据；复现前 `route/needs-repro`；置信度标注 |
| 外部数据许可 | 合规风险 | 只存链接/哈希；gated 数据不入库；不镜像 PDF |

---

## 14. 第一阶段骨架：文件清单与运行

### 14.1 文件 → 解决的问题

| 文件 | 解决哪一问 |
|---|---|
| `docs/design/0001-harness-self-evolution-loop.md` | 总体设计、边界、冲突回答、可行性、阶段与 L3 已批准值 |
| `scripts/feedback/policy.toml` | 已批准配置：预算/配额/频率/标签/HF/台账/复现门槛 |
| `.minihns/skills/harness-feedback/SKILL.md` | agent 何时/如何自报；不报什么；证据与记忆升级 |
| `scripts/feedback/common.py` | 台账 schema、policy 读取、规范化、fingerprint、只追加读写 |
| `scripts/feedback/feedback.py` | agent/user 双渠道写入、去重、复发统计、状态、issue 导入 |
| `docs/feedback/ledger.jsonl` | 只追加台账落点（首条记录由真实反馈产生） |
| `.github/ISSUE_TEMPLATE/harness-feedback.yml` | 用户反馈入口（结构化字段，不预设自动标签） |
| `scripts/feedback/triage_issue.py` | issue 分类维度、分流规则、评论模板、只加 `component/*` / `route/*` |
| `.github/workflows/issue-triage.yml` | 自动打标/评论（最小权限：`contents: read` + `issues: write`） |
| `scripts/feedback/eval_daily.py` | 评测日报薄封装、组件映射、10 USD/周预算闸、30 trial/日配额、`--weekly-slot` |
| `scripts/feedback/tests/` | 去重/复发/分流/日报/预算/策略的自测 |

### 14.2 运行命令

```bash
# 1) agent 自报（会话内）
uv run --frozen python scripts/feedback/feedback.py agent \
  --scope scaffold --component eval \
  --symptom "eval_daily 读取 report 时缺 valid 字段仍算成功" \
  --expected "缺字段应标 degraded" --actual "静默跳过" \
  --severity major --confidence measured \
  --session-log sessions/<id>.jsonl --session-seq 42

# 2) 用户代报
uv run --frozen python scripts/feedback/feedback.py user \
  --scope scaffold --component skills \
  --symptom "项目技能同名时用户级覆盖项目级" \
  --evidence issue=https://github.com/vincento666/mini-harness/issues/1

# 3) 看台账与候选
uv run --frozen python scripts/feedback/feedback.py stats --format markdown

# 4) 分流一个 issue 事件（dry-run）
uv run --frozen python scripts/feedback/triage_issue.py --event .tmp/issue.json

# 5) 评测日报（mock，零配额）
uv run --frozen python scripts/feedback/eval_daily.py --mode mock \
  --tasks fix-tests,harness-replay-equal,long-context-audit \
  --out .tmp/eval-daily

# 6) 自测
uv run --frozen pytest scripts/feedback/tests -q

# 7) 每周 real（需 --weekly-slot；预算默认取本周剩余，不会超过 10 USD/周）
uv run --frozen python scripts/feedback/eval_daily.py --mode real --weekly-slot \
  --tasks fix-tests,cross-file-answer,long-context-audit \
  --repeat 3 --provider <provider> --model <model> \
  --budget-usd 10 --out docs/verification/eval/daily/<date>

# 8) 每周收敛指标
uv run --frozen python scripts/feedback/feedback.py metrics --window-days 28 --format json
```

**P0 实测（2026-12-16）**：`23 passed`；`eval_daily --mode mock` 默认 6 个任务 `6/6` 成功、0 候选、0 降级；`policy.toml` 的预算/配额/频率/标签/HF/台账值由测试钉住；`eval_daily` 的 flaky/判别力/覆盖缺口与 `--append-ledger` 由测试覆盖；`feedback.py metrics` 的复发率/接受率/回归率由测试覆盖；`harness-feedback` 被 `discover_skills` 识别为 `rank=100 source=project`；两个 YAML 文件通过 `yaml.safe_load`。本机必须带 `--frozen`：不带时 `uv` 会重新解析 `aiohttp>=3.14.5` 并失败（与本次改动无关，是环境索引问题）。

### 14.3 本阶段明确不做

- 不自动创建 issue、不自动关闭、不自动建分支、不自动开 PR；
- 不自动把台账写进 `main`；
- 不接真实模型、不下载数据集、不跑 Docker；
- 不改 `src/mini_harness/`、不加事件类型、不改 A–F；
- 不做 paper-watch 的抓取实现（只给接口与可行性结论，P2/P3 再做）。

---

## 15. 已批准的 L3 事项（生效日期：2026-12-16）

| # | 决策 | 已批准值 | 配置/硬闸 |
|---|---|---|---|
| 1 | 真实评测预算 | **10 USD/周** | `policy.toml [budget]`；`eval_daily._run` 按本周剩余收紧 `--budget-usd`；超限即停并写 `degraded: budget_exceeded`；`budget.json` 记周/日花费 |
| 2 | 配额 | 每日 real trial ≤30；`repeat` ≤3；并发 4–8；容器 ≤2h/周 | `policy.toml [quota]`；`eval_daily._run` 校验 daily/repeat；host 4/8；容器 adapter 后续读取 |
| 3 | 评测频率 | mock 每日 + real 每周 | `policy.toml [frequency]`；real 必须 `--weekly-slot`；18:00 只跑 mock |
| 4 | issue 自动打标 | 只加 `component/*` 与 `route/*`，只打标/评论 | `policy.toml [issue_triage]`；`triage_issue` 标签断言；workflow `contents: read` + `issues: write` |
| 5 | `triage/accepted` | 仍只能由人加 | `policy.toml [issue_triage].human_only_labels`；`triage_issue` 断言禁止 |
| 6 | 其他默认 | HF 走镜像；台账入库；论文源每日抓取但只存元数据/链接；复现前只能 `route/needs-repro` | `policy.toml [ledger]/[sources]/[research]` |

**未获新裁决前不得放宽**：预算、配额、频率、自动标签范围任一放宽都视为违反本设计；要改必须由人重新裁决并更新 `policy.toml` 与本表。

**默认保守侧（仅适用于未覆盖的新问题）**：只跑 mock、只写台账、只打 `component/*` / `route/*`、不自动接受、不自动合并。

### 15.1 收敛指标（每周一次）

命令：`uv run --frozen python scripts/feedback/feedback.py metrics --window-days 28 --format json`。窗口滚动 28 天，每周五 18:00 跑一次，结果进周报；不自动改阈值。

| 指标 | 计算口径 | 取数来源 |
|---|---|---|
| 同类问题复发率 | 窗口内跨 ≥2 个 ISO 周出现的 fingerprint / 窗口内有报告的 fingerprint | `ledger.jsonl` 的 `report.created_at` + `fingerprint` |
| 候选接受率 | 有 `accepted`/`fixed` 状态的候选 fingerprint / 候选 fingerprint | `ledger.jsonl` 的 `status` + `report`；候选 = `stats` 中 `reasons` 非空 |
| 修复后回归率 | `fixed` 后 `reopened` 的 fingerprint / 曾 `fixed` 的 fingerprint | `ledger.jsonl` 的 `status` 历史 + 读模型 `state` |

- 输出必须带 `numerator`、`denominator`、`formula`；分母为 0 时 `value=null`，不得写成 0。
- 指标只用于趋势与复盘；不自动放宽/收紧预算、配额、标签范围。

---

## 16. 自审：本设计最可能错在哪

- **复发归一化过度**：把数字/ID 去掉后，可能把「30s 超时」和「300s 超时」合并成同一问题；如果实际是两个不同缺陷，会误导优先级。缓解：允许 `--key` 显式区分；18:00 人审看证据。
- **候选阈值拍脑袋**：3 次/14 天是初始值，没有历史数据校准；可能太敏感或太迟钝。缓解：P1 用真实反馈回测，阈值变更走人裁。
- **评测日报的组件映射是启发式**：任务名到组件的映射可能把根因指错；它只是候选提示，不是结论。缓解：日报同时输出原始字段与 `failure_tags`，让人看证据。
- **论文源不稳**：HF 直连在本机不可用，镜像的长期可用性未验证；arXiv/S2 的限流策略也可能变。缓解：所有源可跳过，日报必须显式 `degraded`。
- **台账入库的并发**：多个 agent 同时追加同一文件可能冲突/交错；P0 是本地单写者，P2 再引入 outbox 与分段。缓解：只追加 + 单行写 + 24h 去重；冲突时以 PR 解决。
- **自动化的边界靠权限而非代码审查**：如果未来有人给 workflow 加 `contents: write`，本设计不会自动阻止。缓解：workflow 文件纳入 code review；P1 加一条脚本检查 `permissions` 白名单。
