# 待决事项原文清单（decision-quotes）

- 用途：把待决事项的**原文**摆到一处，供直接裁决。全文照抄，未改写、未摘要；每条给出处（文件:行）。
- 取数日期：2026-12-21。**只读**：未改任何受版本控制的文件、未建分支、未推送、未评论。
- mini-harness 基线实测：`exp/agent-team-0.1.5@6c8bd91` = `6c8bd9147a0e830e1b4f046ad808d0a1c875d887`（`git ls-remote origin` 实测）；以下 mini-harness 原文均取自该提交（`git show 6c8bd91:<path>`，未检出、未改工作树）。该分支上的 `docs/agent-team/*` **不在 `main`/`trial`**，工作区查不到文件本体。
- schedule-workbench：`main@9d51e01`；PR #1 数据取自 GitHub API（`state=open`、`draft=true`、`comments=0`、`review_comments=0`）；分支文档取自临时裸克隆（`/tmp`，不影响工作区）。

## 0. 先读：四处与要求不完全对得上的地方（事实，非推断）

| # | 事实 | 证据 |
|---|---|---|
| 0-1 | **PR #1 里没有「死锁三解法 A/B/C」**。PR #1 标题与正文是 CI 门禁落地，正文/评论/评审中「死锁」出现 0 次；`comments=0`、`review_comments=0`、`reviews=0`。仓内「死锁」只在 `slim-plan-2026-12-19.md`（分支 `trae/agent-37514abf11494a26`），该文给的是**「主案 / 备选 / 明确否决」三路**，未标 A/B/C。 | `pulls/1`、`issues/1/comments`、`pulls/1/comments`、`pulls/1/reviews` 全部实测；`git grep 死锁` 全分支命中仅 1 文件 |
| 0-2 | **「13 项减负清单」有两份候选**：① `docs/process/simplification.md` 的 **D1–D7（删）+ M1–M6（合并）= 13 项**；② `slim-plan-2026-12-19.md` §3 裁剪清单 = **12 项 + 1 行「保留」= 13 行**。两处都在下文逐条原文列出，不做取舍。 | 见 §3.4、§3.5 |
| 0-3 | **2026-12-20 交接文档不在仓内、也不在共享盘**（全盘 `grep` 「P1 进主线」「N2 gates 三态」无命中）。三项待决的**原句只在团队知识库「每日交接」**里；仓内/共享盘能查到的是它们各自的上下文原文，见 §4。 | `grep -r` 于 `/workspace`、`/trae/shared` |
| 0-4 | `slim-plan` 第 12 行写「解法见 §5」，但 §5 标题是「读不到 / 未验证」，**解法实际在 §4**（指针错位）。原文照录，未改。 | `slim-plan-2026-12-19.md:12` 与 `:159` |

## 1. mini-harness `docs/agent-team/03-decisions-and-risks.md`

### 1.1 §6 标题与现状段（上下文）

出处：`docs/agent-team/03-decisions-and-risks.md:103`、`:105` @ `6c8bd91`

```
## 6. 开工 Definition of Ready
```

```
**现状（2026-12-21）**：Phase 1.1 已落地但**未归档**——三份记录已补齐、真实端点已 PASS；仍差 4.5 主规格 sync、UAT 观察表回填与独立验收人审（C-09 的判决见 `docs/verification/agent-team-dsh-parity-review.md` §4）。**2026-12-20 已按用户裁定落盘**：D3 / D7 / D9 / D11 拍板，ADR-0072 转 `accepted`，`maxMembers` 保持 8（不突破 ADR-0036 默认），预算/熔断结果词进 `stop_reason` 词表。
```

### 1.2 §6 的 Phase 3 DoR（全文，就这一条）

出处：`docs/agent-team/03-decisions-and-risks.md:109` @ `6c8bd91`

```
- **Phase 3 可开工**：D4/D10 拍板；确定验证器测试执行方案；D5 的账本触发证据（如触发）与 A/C 选择有 ADR。
```

说明（事实）：Phase 3 DoR 只有上面一行；§6 里其余三条分别是 Phase 1 / Phase 2 / Phase 4。

### 1.3 D4 原文

出处：`docs/agent-team/03-decisions-and-risks.md:15`（§1 决策台账）@ `6c8bd91`

```
| **D4** | 子代理 / 成员模型分层 | 仅 `[team.presets.*]` **静态 model 白名单**，默认关闭；工具不接受 `model`/`tier`/`auto`；无选择函数、无 fallback、无按难度升降级；模型与权限/工具解耦；`model/request` 是每调用真相 | 待拍板 | Phase 3 | 避免「模型分级」变 router；代价是模型切换需改部署配置而非运行中自动优化 |
```

表头（同文件 `:10`–`:11`，供对位）：

```
| 编号 | 决策点 | 建议（作为路线基线） | 状态 | 影响阶段 | 理由 / 代价 |
| --- | --- | --- | --- | --- | --- |
```

### 1.4 §7 开放问题 2

出处：`docs/agent-team/03-decisions-and-risks.md:112`（标题）、`:115`（第 2 条）@ `6c8bd91`

```
## 7. 仍待回答的开放问题（进入对应 change 前必须收敛）
```

```
2. **Team 成员 idle 的生命周期**：停留在 `idle` 多久、何时自动回收、宿主重启后如何显示（不可恢复时是否标 `ended`）。
```

## 2. mini-harness `docs/agent-team/01-roadmap.md` 的 Phase 3 条目（全文）

出处：`docs/agent-team/01-roadmap.md:151`–`:186` @ `6c8bd91`

```
### Phase 3 — 信任层：验证门 + 静态模型分级 + 可选任务账本（P1/P2）

**目标**：把「Lead 说什么就是什么」升级为**可独立验证的团队**；同时把模型层严格限制在静态配置里。Phase 3 之后才是可对外称「产品级 Agent Team」的阶段。

#### 3.1 `agent-verification-gate`（内置验证层，#2）

- **定位**：作为 #1 的内置验收层，而非另起产品。实现 **独立 verifier preset/会话**：全新上下文、由部署 preset 固定工具面、**无写工具、不可修改实现产物**；由代码层门禁在任务/运行收口处强制执行。
- **验收输入/输出**：输入为验收标准 + 待验产物/证据；输出至少 `pass` / `fail` / `needs_human`、理由、证据路径/摘要（复用 Phase 1 回执形状）；失败回到 Lead 修复，修复-验收循环设上限；无真人时不得自动通过。
- **关键设计点（D10）**：当前 `read-only` 沙箱会把 `bash` 判为不可写，但验证通常需要跑测试——design 必须显式解决：走受控 `CommandRunner`/检查缝执行只读检查，还是给 verifier 单独的沙箱/工具面；不能靠给 verifier 写权限图省事。不能拿 E2 评测侧 `verifier.py` 直接冒充产品验收门；可复用其 outcome 形状与检查执行思想。
- **防自审**：实现者与验证者不得是同一会话上下文；验收门在代码层判，不靠提示词；人工覆盖必须留原因与日志。
- **Web 壳**：任务/会话级验收徽章（通过/失败/需人判断）、可展开证据、失败后的修复状态。
- **退出判据**：同一输入 replay 一致；作者会话不能给自己签发 pass；验证器无写工具；超时/不可用不误判通过；无新 durable 事件（若必须，走 ADR）。

#### 3.2 `team-task-ledger`（**条件项**，D5 决策门）

- **触发条件**：Phase 2 的会话树轻板无法表达真实需求——例如多个未决任务需要跨轮保留、成员 claim/冲突、任务可重开/释放、验收状态需要独立于会话生命周期。**没有触发证据就不做。**
- **方案（三选一，必须先 ADR）**：
  - **A（推荐若触发）**：在根/团队会话日志新增 durable 任务事件，协议 +1、壳 fail-loud；单一真相源、可 replay、审计完整；代价是协议破坏性升级与所有客户端的升级成本。
  - **B（已在 Phase 2 做了）**：继续只读派生视图，不引入任务实体；能看不能自由管理。
  - **C（不推荐默认）**：单独团队账本文件；避开协议变更，但制造第二真相源，与「日志即真相」冲突，需额外一致性/恢复/审计设计。
- **能力（若 A）**：任务创建、分配/认领、完成、重开、释放、owner、revision CAS、上限（如 256）；只有 Lead 分配/重开，成员可 claim/complete 自己的；任务板成为可操作的一等公民。
- **退出判据**：协议升级有 ADR、壳 fail-loud；并发 claim 的 CAS 冲突可解释；replay 一致；旧 v1 客户端表现为明确不兼容。

#### 3.3 `team-model-tiering`（静态模型分级）

> **口径变更（2026-12-20）**：预算与熔断已前移到 Phase 2 的 C-08 `agent-team-budget-and-limits`（D11 已拍板：结果词进 `stop_reason` 词表）。本节只剩模型分级，change id 相应改为 `team-model-tiering`。

- **模型分级（必须按 D4 的五条硬边界）**：
  - 仅部署配置 `[team.presets.<name>].model` 静态绑定 + 精确白名单，默认关闭；工具 schema **不接受** `model` / `tier` / `auto`；
  - preset 按职责命名（`verifier` / `explorer` / `implementer`），不按价格档位命名；
  - 无选择函数、无 fallback、无按难度升级/降级、无负载均衡；解析不到就显式失败；
  - 仍以 `model/request` 为每调用模型真相（ADR-0065），不加 `model/selected` 事件；
  - 模型与权限/工具解耦：模型强不强不改变沙箱/审批/工具。
- **预算与熔断**：已移出本节，见 Phase 2 的 C-08（`agent-team-budget-and-limits`）与 D11；本节不再重复定义 `TEAM_BUDGET_EXCEEDED`。
- **Web 壳**：preset/成员显示实际生效模型（来自 `model/request`），不做「智能选模型」按钮。
- **退出判据**：工具 schema 无模型字段；改 preset 的 model 不改变任何其他行为；无 fallback 代码路径；`model/request` 可解释每次调用。
```

## 3. schedule-workbench PR #1：死锁解法与减负清单

### 3.1 PR #1 本体原文（证明它不含死锁议题）

出处：`https://github.com/vincento666/schedule-workbench/pull/1`（API `pulls/1`），标题与正文原文

```
ci(gates): bring the S0 three-OS gate workflow onto main
```

```
## 目标 / 非目标

**目标**

- 让 `main` 上存在唯一的 CI 定义：`.github/workflows/gates.yml` 逐字落地，稳定产出三个 check 名 `gates (ubuntu-latest)` / `gates (windows-latest)` / `gates (macos-latest)`，使 required checks（C5，人工控制台动作）有对象可勾选。
- 内容逐字沿用 `trial/agent-rd@a032e75`（与 `integration/main-baseline-catchup@0bb7e5f` 同 tree），三处 sha256 一致（见证据）。

**非目标**

- 不改 `gates.yml` 一个字：不裁决 lint、不加 e2e、不跑 `check-loop.py`（N2 归 S2）。
- 不动产品代码、不动 `docs/`、不建 `.github/CODEOWNERS`（C3 另开）。
- 不启用分支保护 / required checks（C5 是人在 GitHub 控制台做的动作）。
- 不改 `main`、不合并、不 force push。
```

实测计数（同 API）：`state=open`、`draft=true`、`comments=0`、`review_comments=0`、`reviews=0`。

### 3.2 死锁的根因原句

出处：`slim-plan-2026-12-19.md:12` @ 分支 `trae/agent-37514abf11494a26`（不在 `main`/`trial`）

```
5. **#1 的 Windows 死锁是一个 base 分支选错问题，不是 workflow 缺陷。** 死在 Windows 的 6 个测试已被 #3/#4 修好，且这棵合并后的树**实测三端全绿**（PR #5 的临时验证，run 1m23s）。死锁的根因是：#3/#4 的分支上不带 `gates.yml`，而 `main` 也不带，所以它们的 PR 产不出任何 check；#1 又因为 `main` 的旧测试在 Windows 必红。解法见 §5。
```

### 3.3 三路解法原文（该文写作「主案 / 备选 / 否决」，无 A/B/C 标号）

出处：`slim-plan-2026-12-19.md:123`–`:141`

````
### P1（解 #1 的 Windows 死锁：一支 PR，9 文件，227 行）

**做法**：把 PR #5 验证过的那棵树直接作为交付 PR 开向 `main`。

```bash
# 取已验证的树（refs/pull/5/head = 724dfdd = gates.yml + #3 + #4 的 8 个测试文件）
git fetch origin refs/pull/5/head
git switch -c change/s1-gates-and-win-tests 724dfdd
git push -u origin change/s1-gates-and-win-tests
# 开 PR（非 draft）：base main, head change/s1-gates-and-win-tests
```

**为什么这样能解死锁**（这是 #1 卡住的真正原因）：

- 死锁链：#1 让 Windows 变红，因为 `main` 的 6 个测试只在 POSIX 上成立 → 修好它们的 #3/#4 却产不出任何 check，因为 `pull_request` 事件取的是 **PR 自身的 merge ref**，而 #3/#4 的分支里没有 `gates.yml`、`main` 里也没有 → 无 workflow 可跑 → 永远等不到 required check。`measured`（#1 自带 workflow 就能跑；#4 正文实测 `no checks reported`）
- 单支 PR 把 `gates.yml` 和测试修复放在同一个 merge ref 里，两边同时成立：checks 一定产出，且三端**已经实测全绿**（PR #5，run 1m 23s，windows PASS）。
- 因此**不要**用 `continue-on-error` 或"先把 windows 设成非必需"来绕：那会把 main 变成长期黄灯，且制造假绿。

**备选（合规优先，2 支 PR）**：把 `fddc913` + `ca1989c` 两个测试提交 rebase 到 `trial/agent-rd@a032e75`（trial 已带 `gates.yml`，所以 PR 有 check）→ 绿后合并进 trial → 再由一支 `trial → main` 的 PR 把 workflow + 测试一起带上来。代价是多一轮 CI（≈1.5 分钟）和一支 PR，收益是严格遵守"trial 先行"。两者都成立，**推荐 P1 的快路**，因为 `main` 现在没有任何 check 可勾，先让 check 名存在比先走 trial 更关键。
````

配套的「先关掉 #1」原句（`:118`）：

```
1. **关闭 PR #1**：内容与 `trial/agent-rd@a032e75` 逐字节相同（`sha256 d7cf145f…` 三处一致，见 PR 正文），且 `main` 上另开一支同内容 PR 才有意义。留一条评论指向 P1。
```

### 3.4 减负清单（候选一）：`docs/process/simplification.md` 的 D1–D7 + M1–M6 = 13 项

出处：`docs/process/simplification.md` @ 分支 `design/s1-change-plan`（同文件另在 `design/domain-and-process`）。每项给标题行与「删什么 / 合并什么」原句。

**D1** — `:118`、`:120`

```
### D1 规格双源 → 单源（最大的一笔）

- **删什么**：`specs/<id>/spec.md` 作为"行为真源"的身份。保留 `openspec/` 为唯一行为真源；`specs/<id>/` 降级为**证据与任务账本**（`report.md` + `tasks.md` + `evidence/`）。
```

**D2** — `:126`、`:128`

```
### D2 删 `loop/automation-spec.md`（34 行）

- **删什么**：整份文件。它自陈 "It is not a scheduler and grants no authority by existing"，正文 15 个字段全是 `UNRESOLVED`，`proven_runs: 0`。
```

**D3** — `:133`、`:135`

```
### D3 拆 `loop/check-loop.py`：1409 行 → 目标 ≤350 行

- **删什么**：散文解析型检查——表格转义管道解析、fence label 索引、字段续行预算、verifier 命令可解析性、lessons 收件箱生命周期。保留四类：
```

**D4** — `:144`、`:146`

```
### D4 删 `loop/VERIFIERS.md` 的非注册表内容

- **删什么**：`013-board-view` 段里的 `NOT CARRIED` 行、`product-reentry` 段的散文。文件只留注册表（Status / Purpose / Command）。
```

**D5** — `:151`、`:153`

```
### D5 删 4 个纯流程 change 目录的正文

- **删什么**：`specs/loop-align/`、`specs/loop-slim/`、`specs/verification-hygiene/`、`specs/loop-harness-refactor/` 的 `spec.md` / `tasks.md` / `report.md` 正文（27 文件）。**保留**其中的可执行证据脚本（`red-proofs.py` / `verify.py` / `measure.py`），移到 `loop/checks/` 并在收口时由 N8 的 `gates.sh` 调用。
```

**D6** — `:159`、`:161`

```
### D6 删 `.omx/drafts/` 的 7 份旧草稿

- **删什么**：`2026-07-23` 与 `2026-10-xx` 的 7 份 slice 草稿。
```

**D7** — `:166`、`:168`

```
### D7 Lessons 的"无执行器即降级"

- **删什么**：不是删文件，而是删"12 块 judgment 常驻 Active"这件事。规则：`Executor: none` 的块**不得**升 Active，只能留在收件箱（现上限 8 条）或被改写成可执行约束（测试/类型/lint/脚本）后落地。
```

**M1** — `:177`、`:179`

```
### M1 三次独立复核 → 两次

- **合并什么**：契约复核（apply 前）+ 两轴 review（收口）+ 交付前证据审计（收口后）。后两者并为一次两轴 review；证据审计**只对高风险 change**触发（围栏/权限/数据格式/公开契约）。
```

**M2** — `:184`、`:186`

```
### M2 三次人审 → 一个批次窗口

- **合并什么**：合同接受、UAT 归属、合并批准，合并到团队已有的 18:00 汇总窗口；只有"不可逆/安全/成本"才即时弹窗。
```

**M3** — `:191`、`:193`

```
### M3 `loop/TODO.md` 的产品缺陷行 → 产品 backlog

- **合并什么**：17 行里至少 8 行是产品缺陷（抓取条 2px、设置写失败无内联报错、`Object.entries` 未校验、tier commit 监听未命名空间化、evidence 行缺树标签…），迁到产品 backlog；`loop/TODO.md` 只留 harness 能力欠账（hook 信任、指纹算法、evidence 保留）。
```

**M4** — `:197`、`:199`

```
### M4 `loop/hooks/README.md`（72 行）→ 并入 `FLOW.md` 一段 + 脚本头注释

- **合并什么**：只留"两个 hook、三个阶段、主机注册要人验"三句进 `FLOW.md`；字段与适配细节进 `pretool.sh` 头注释。
```

**M5** — `:203`、`:205`

```
### M5 `FLOW.md` 与 `VERIFICATION.md` 的重复段各留一处

- **合并什么**：`FLOW.md` 的 Invariants 段与 `VERIFICATION.md` 的 "Gates, mutation and independent verification" 段有重复（"builder never approves its own completion"、"a missing verdict is not a pass"）。规则留 `FLOW.md`，验证方法留 `VERIFICATION.md`，互相只留一行指针。
```

**M6** — `:209`、`:211`

```
### M6 `specs/<id>/evidence/` 六个子目录 → 一个索引 + 原始文件

- **合并什么**：`report.md` 是唯一入口，`evidence/` 只放原文，不写第二份说明；保留期：change 归档后 90 天，工作树文件删除（git 历史即存档）。
```

### 3.5 减负清单（候选二）：`slim-plan-2026-12-19.md` §3 = 12 项 + 1 行「保留」（共 13 行）

出处：`slim-plan-2026-12-19.md:96`–`:110` @ 分支 `trae/agent-37514abf11494a26`（逐行照录）

```
| 序 | 动作 | 对象 | 预期收益 | 风险 / 级别 |
|---|---|---|---|---|
| 1 | **删除**（移到 `archive/records` 分支或外部归档，不进 main） | `loop/RATIONALE.md` 118 631 B | ≈30 K tokens 从可检索面消失；它是纯历史推理，代码/文档查不到时才需要 | 低。需保留指针 |
| 2 | **删除**：原始日志只留 20 行摘要 + 外置 artifact | `specs/**/evidence/*.txt` 102 文件 854 KB | ≈214 K tokens 不再可能被误读 | 中。`VERIFIERS.md` 要求"门禁失败日志留档"→ 改为 CI artifact 链接即可 |
| 3 | **合并**：`tasks.md` 改为"每 unit ≤10 KB 摘要 + openspec tasks" | `specs/*/tasks.md` 699 KB（最大 197 KB） | ≈150 K tokens | 中。需一次迁移 |
| 4 | **合并**：两套 spec 系统二选一（建议 `openspec/` 为真源，`specs/NNN-*/spec|design` 保留，`tasks/evidence` 并入 openspec changes） | `specs/` vs `openspec/` | 去掉双写，每 unit 少读一份 | 中，需人拍边界 |
| 5 | **删除**：Active Lessons 砍到 6–8 块，超期条目进 archive；TODO 砍到 ≤10 行 | `LESSONS.md` 21 960 B、`TODO.md` 5 372 B | 每 unit ≈2.5–3 K tokens（约 30% 的必读面） | 低。门禁会强制不超限 |
| 6 | **删除**：只保留一份 hook 配置（建议 Codex 或 Claude 之一），删 `artifacts/loop-history` 副本 | 3 份 host 配置 + 13 KB 副本 | 少一处漂移 + 3 K tokens | 低 |
| 7 | **合并**：PR 模板保留 5 个段落名，但把"可执行证据"限定为"≤5 行摘要 + 链接"，命令原文进 PR 评论或 artifact | PR body 3.9 KB → ~1.5 KB | 每 PR ≈600 tokens，且评审读得更快 | 低。注意团队规范 §12 要求"可执行证据"，摘要+链接仍满足 |
| 8 | **删除**：`gates.yml` 的 lint 空转步骤 | 3 job × 1 步 | 每 PR 少 3 次探测；少一段永远为 warning 的噪音 | 低。等真有 lint 再加回 |
| 9 | **删除**：CI 里的 `pnpm --filter web run typecheck`（`next build` 已含） | 3 job × 1 步 | 每 job 约省数秒；主要省日志 | 低，但属 `inferred`，需先确认 Next build 失败会红 |
| 10 | **合并**：macOS job 从"每 PR"降为 nightly / `workflow_dispatch` | 矩阵 3 → 2（PR 时） | 每 PR 省 1 job（≈1.5 job-min）；macOS 结论改为按日抽查 | 低。三次运行未发现 macOS 特异问题，但样本小 |
| 11 | **删除**：`.omx/drafts/` 7 份草稿并入 openspec 或删 | 77 KB | ≈19 K tokens | 低 |
| 12 | **删除**：7 支与 main 同点的 `trae/agent-*` 空壳分支 | 7 个 ref | 减少分支枚举噪音（每轮盘点都要看 20 支） | 低，需人确认无未推内容 |
| — | **保留** | 三端 `gates` 框架本身、Windows job、三次 typecheck、`check-loop.py`、`AGENTS.md`、`VERIFICATION.md`、TDD + 变异证明 + 独立验收 | 这些是质量来源，不是形式 | — |
```

## 4. 2026-12-20 交接的三项待决：原句与上下文

### 4.0 交接原句（团队知识库「每日交接」，仓内与共享盘均无此文件）

```
2026-12-20 夜（mini-harness，未合并；workbench 未排活）
```

```
待决：P1 进主线？N3 明文字段还是随记录？structured-receipt 取哪版？credentials 两份留哪份？
次日：补推三支 → 两处差异评审 → N1/N3 补 OpenSpec 收尾与未覆盖项。
```

同段相邻一句：

```
阻塞：structured-receipt 远端 eff6788 同文件冲突（分支未导出，1.3 证据保留）；credentials-provider-impl 远端另有 6d2400d。
```

### 4.1 N3「明文字段还是随记录」

**（a）两条路各自的原句** — 出处：`n3-reasoning-effort-2026-12-20/HANDOFF.md:18`、`:32`（共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d`）

```
## 关键发现：指令里「payload 带上 reasoning_effort」这条路被宿主封死
```

```
⇒ 壳侧若在 `provider_id` 旁加 `reasoning_effort`，**每次建会话都会 400**，属回归，没有按字面实现。
```

**（b）实测证据原句** — 同文件 `:20`、`:28`、`:31`

```
`src/mini_harness/cli/host.py:291` `_PROVIDER_ENDPOINT_FIELDS` 含 `reasoning_effort`，`_bind_provider`（同文件 1683 行）把它算进互斥表。
```

```
Failure INVALID_ARGUMENT provider_id 与 reasoning_effort 互斥：端点与视觉能力只从 provider 记录读
```

```
`tests/test_cli_host_providers.py:539` 也断言这条 400。
```

**（c）另选的那条路（写进 provider 记录）原句** — 同文件 `:5`、`:41`–`:44`

```
缺陷已修：无会话时选的思考强度不再被丢弃，会写回默认 provider 记录，新建会话由宿主按记录注入该档。
```

```
改法（只动壳侧，不碰内核协议、不改 provider 语义）：
`no-session` 分支把所选强度 PATCH 到默认 provider 记录
（顺序：显式 providerId → `settings.default_provider_id` → 记录里的 `default`），
新建会话仍发 `provider_id`，由宿主按记录注入 —— 与 `_bind_provider` 的契约一致。
```

**（d）独立复核的对照表原句** — 出处：`n3-reasoning-effort-2026-12-20/VERDICT.md:130`–`:131`（共享盘 `agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a`）

```
| 关注：provider_id + 强度 | `POST /sessions {provider_id, reasoning_effort:"low"}` | **400** `INVALID_ARGUMENT`，detail=`provider_id 与 reasoning_effort 互斥：端点与视觉能力只从 provider 记录读` |
| 记录注入 | 记录 `reasoning_effort:"high"`，建会话后 `POST /sessions/{id}/model {}` | **200**，`selection.reasoning_effort: "high"` |
```

### 4.2 structured-receipt「取哪版」

**（a）点名待裁的原句** — 出处：`r1-real-endpoint-20261220/manifest.md:22`（共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d`）

```
| `change/subagent-structured-receipt` | `f67e199`（`f67e1993fe836efc7cb8df08ee5bc77142c0bde7`） | `eff6788`（`eff6788e06c06f044266badc47e5df10e0430483`） | 远端 19:23:44 的两个提交已**改写同一文件** `docs/verification/subagent-structured-receipt-real-endpoint.md`（“部分完成，`PROVIDER_ERROR` 未验证”），而 R1 patch（18:45）是 “PASS（成功 + 围栏拒绝两条回执）”。`git am` 在 `…real-endpoint.md:1` 冲突；覆盖会回退他人更晚的记录，且需要非快进推送。**待人裁：取哪一版**。 |
```

**（b）同一判断在另一份记录里的原句** — 出处：`evidence/1.3-structured-receipt.md:4`（同目录）

```
- **注意**：该分支**未导出**为本目录的 patch——远端 `change/subagent-structured-receipt@eff6788` 已把同一文件改写为另一版记录（“部分完成，`PROVIDER_ERROR` 未验证”），与本 patch 内容冲突；理由见 `manifest.md`。
```

**（c）补推报告里的原句** — 出处：`retry-push-r1-n1-2026-12-20/REPORT.md:76`（共享盘 `agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8`）

```
- **D `subagent-structured-receipt`**：远端 19:23 的记录比 R1 patch（18:45）更晚且结论不同（部分完成 vs PASS）。要么废弃 R1 这份，要么由人确认以哪一份为准后手工合并文本（不是 `git am` 能解决的事）。
```

**（d）仓内那一版的现状原句** — 出处：`docs/CURRENT.md:9` @ `6c8bd91`（同义句另见 `docs/verification/subagent-structured-receipt-real-endpoint.md:3`）

```
**未完成 / 未验证（不得写成 PASS）**：4.1 真实端点只到**部分完成**——R1 / R3 与 `invalid_args` / `MAX_STEPS` / `APPROVAL_UNAVAILABLE` 三条非成功路径实测 PASS，**`PROVIDER_ERROR` 需故障注入、未验证**（`subagent` 入参没有子会话级端点 / 代理覆盖），故 tasks 1.2 不整条勾选，本 change 不具备归档条件、不合入 `main`。
```

**（e）相关 openspec change 的原句** — 出处：`openspec/changes/subagent-structured-receipt/tasks.md:3`、`:30` @ `6c8bd91`

```
> 每个任务是一个 red → green 单切片（括号里是它测的 seam）；一个红绿循环一次提交，一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21，归档 sync 后）**：1.1 / 1.3 / 1.4 与 2.x / 3.x 已实施且判据绿；**1.2 的 provider 报错那条不勾**（真实端点 `PROVIDER_ERROR` 未验证）；4.2–4.6 完成。**本 change 仍未具备归档条件**：缺 `PROVIDER_ERROR` 真实端点证据。
```

```
  - 2026-12-20（第二轮，有 key）：**部分完成**——R1 成功回执、R3 不派子代理、三条真实非成功路径（`invalid_args` / `MAX_STEPS` / `APPROVAL_UNAVAILABLE`）实测 PASS（OpenRouter `qwen/qwen4-35b-a3b`）。**缺口：`PROVIDER_ERROR` 需故障注入、未验证**（`subagent` 入参没有 model / base-url / proxy 覆盖，父级 `--proxy` 无法只作用于子会话），故 1.2 的 provider 那条仍不勾。
```

### 4.3 credentials「两份留哪份」

**（a）点名待裁的原句** — 出处：`retry-push-r1-n1-2026-12-20/REPORT.md:77`（共享盘 `agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8`）

```
- **E `credentials-provider-impl`**：远端 18:53 已有另一份实现（覆盖 task 面相同、内容不同）。合并/替换都是改写远端历史或重做实现，超出本轮授权；需要人决定保留哪份，或开新分支做差异评审。
```

**（b）两份的来处原句** — 出处：`n1-credentials-provider-2026-12-20/HANDOFF.md:6`（共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d`）

```
- 起点：`e2f4ef155a779e91115421cc8210c8ee358c944b`（远端 `change/credentials-provider` 的 propose head；远端没有实现分支，按指示从 e2f4ef1 切出）
```

**（c）远端两份的 ref 与 head（对照用，非待决原句）** — `git ls-remote origin` 实测（2026-12-21）

```
a71a3fc20442e64626f4043f4b7ee266d2096f0c	refs/heads/change/credentials-provider
6d2400daf4d52d065fff76eaadcbb3a3f10f5895	refs/heads/change/credentials-provider-impl
```

## 5. 读不到 / 未取到（不猜）

| 项 | 状态 | 原因 |
|---|---|---|
| workbench PR #1 的「A/B/C 三解法」原文 | **未取到** | 该 PR 正文/评论/评审均无此内容（API `comments=0`、`review_comments=0`、`reviews=0`）；全仓全分支 grep「死锁」仅 `slim-plan` 一处，且该文用「主案/备选/否决」而非 A/B/C |
| 2026-12-20 交接文档本体 | **未取到** | 不在两个仓库、不在 `/trae/shared`；原句只见于团队知识库 |
| N3 的 openspec change 记录 | **不存在** | N3 未走 OpenSpec（`VERDICT.md:147` 原文：「未走 OpenSpec change，无 `docs/verification/`、无真实端点/UAT/变异记录」） |
| GitHub 控制台的分支保护 / required checks 实际配置 | 读不到 | 仅控制台可见，无 token（`gh` 未登录） |
