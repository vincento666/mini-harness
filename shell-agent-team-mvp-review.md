# shell-agent-team-mvp 审阅包

> 用途：① 审这个 change 的**范围**；② 交给另一个会话**生成 UI 原型**。
> 性质：**只读产出**。未改代码、未提交、未推送；本仓库 `git status` 为空。

## 0. 这份文件读的是什么

| 项 | 值 |
| --- | --- |
| 主读取入口 | `exp/agent-team-0.1.5` @ `7df16aa3af6a44b6445040aef1b7b59545e55761`（2026-12-21 14:09:07 +0800，`merge: docs/c10-closeout … 进 exp/agent-team-0.1.5`） |
| 备用入口 | `change/agent-team-phase3-c10-c11-propose-exp` @ `22bd7da194a50c960841e930512c6ac4ecc03f49`（2026-12-21，`docs(agent-team): 把路线文档整套补进 exp…`） |
| 两处是否同内容 | **是**。该 change 的 5 个文件在两个 head 上 blob 逐一相同；`git diff 7df16aa 22bd7da -- openspec/changes/shell-agent-team-mvp/` 输出为空 |
| 共享盘 patch | `/trae/shared/agv2_8c6f8ab060a70bc54314483a66a8e38301d9685b/phase3-c10-c11-exp-20261221/agent-team-phase3-c10-c11-exp.patch`，`sha256 = 4d54df6c9c2b25730689ac0ef1fb71d73807a89eaebdc262807aca3bda2d9c11`，与同目录 `SHA256SUMS` 一致 |
| 文件最后写入提交 | `b5e076e docs(openspec): C-11 shell-agent-team-mvp 立项（复用十键形状与 C-08 失败态）`（5 个文件同属这一次提交） |
| 读取方式 | 规格与代码都按 `git show <sha>:<path>` / `git archive <sha>` 读；下文所有行号均相对 `7df16aa` 的文件内容 |

**为什么先核这两个 head**：任务书给的 `exp/agent-team-0.1.5@7df16aa` 与备用 `…propose-exp@22bd7da` 都存在且都含该目录，内容一致，所以下文不再区分来源；任一处引用都可在这两个 head 上复现。

## 1. change 目录清单

`openspec/changes/shell-agent-team-mvp/` 下**恰好 5 个文件**（与同期 `agent-team-policy-and-roster`、`team-model-tiering` 一样，没有 `.openspec.yaml`）：

| # | 文件（相对 `openspec/changes/shell-agent-team-mvp/`） | 行数 | blob (`7df16aa`) | 角色 |
| --- | --- | --- | --- | --- |
| 1 | `proposal.md` | 93 | `1ae3f13c3e` | 范围、Why、What Changes、明确不做、依赖、白名单、验收 A1–A8、回滚、证据标注、DSH 对齐 |
| 2 | `design.md` | 128 | `26736dad95` | 提纲：形状（端点/能力键/取消/壳落点）、机制、语义（字段来源、三级派生、空态、只读边界）、seam 与变异种子、四个分叉 F1–F4、已知代价 |
| 3 | `tasks.md` | 39 | `34ebd5d281` | 0 前置 3 项 / 1 宿主端点 4 项 / 2 壳 core 4 项 / 3 壳 UI 5 项 / 4 收尾 5 项 |
| 4 | `specs/host-api/spec.md` | 43 | `4c1ab82ecb` | **ADDED** 3 条：`/team` 只读投影、`capabilities.agent_team`、子会话可取消 |
| 5 | `specs/web-shell/spec.md` | 43 | `a401c341ae` | **ADDED** 3 条：面板只投影宿主真相、轻任务板不冒充完成、成员打开与停止 |

目录外、但属于本 change 交付物：`docs/verification/shell-agent-team-mvp-uat.md`（UAT 场次骨架，已在 `7df16aa`，6 场 U1–U6，其中 U6 是人专场次）。

**范围一句话**：给壳加「看得见团队」的三件东西——一个**只读加法端点**、一个**能力键**、一套**壳内 Team 形态**（面板 + 轻任务板 + 打开成员 + 停止）；不碰协议版本、不新增 durable 事件、不建第二真相。改动白名单只含 `openspec/changes/shell-agent-team-mvp/**` 与该 UAT 文件，**本 change 目前不含任何产品代码**（`src/**`、`shell/**`、`tests/**` 均未动）。

## 2. proposal.md 全文（逐字，未改写、未摘要）

- 路径：`openspec/changes/shell-agent-team-mvp/proposal.md`
- 所在 head：`exp/agent-team-0.1.5@7df16aa3af6a44b6445040aef1b7b59545e55761`（与 `22bd7da194a50c960841e930512c6ac4ecc03f49` 同一 blob `1ae3f13c3e`）

```markdown
# shell-agent-team-mvp（Agent Team C-11）：proposal

> 基线 `exp/agent-team-0.1.5@7f23008`（原 `change/agent-team-c09-dsh-parity@6deba49`，已 rebase 到 exp）。**只写规格，不含产品代码**；UAT 场次骨架见 `docs/verification/shell-agent-team-mvp-uat.md`。
> 范围取 `docs/agent-team/README.md` 的 C-11 行与 `01-roadmap.md` 2.3：**Web 壳 Team 面板 + 轻任务板（会话树派生）+ 打开成员会话 + 打断**；只投影宿主已有真相。

## 术语

- **十键条目**：`GET /sessions` 每项的会话形状（九键 + C-03 的 `parent_tool_call_id`，见 `team-member-surface/tasks.md` 0.1）。本 change 一个字不加。
- **成员投影**：C-06 的 `MemberView`（`name` / `session_id` / `status` / `preset` / `last_seq` / `started_at`），进程内只读。
- **轻任务板**：每张卡 = 一个成员/委派会话；状态由宿主三态、父日志回执与 `stop_reason` 派生，不是可编辑账本。

## Why

C-06 交了成员与 roster，C-07 交了消息与打断，C-04 让壳能点开运行中子会话——但「团队」在壳上仍然不存在：

1. **名字没有出口**：C-06 刻意把 `name` 留在进程内（F1：九键冻结面不动），`MemberView` 只给进程内消费者。壳今天拿到的最多是一棵 `parent_session_id` 父子树，**没有名字、没有 preset**，Team 面板无从画起。C-06 明写「壳要显示名字时由 C-11 自己加**加法**端点并声明能力」。
2. **状态只有两个值可用**：`running` / `idle` / `ended` 来自宿主活条目，但「这一趟交没交成」只有父日志的回执（C-05 八键）说得清；壳若不接回执，就只能把「跑完」显示成「完成」——而 C-08 的 `TEAM_BUDGET_EXCEEDED` 正是「跑完但失败」。
3. **打断只在模型侧**：C-07 的 `interrupt_agent` 是模型工具；C-02 的 `POST /sessions/{id}/cancel` 只认根会话。人在壳上没有停止按钮。

## What Changes

1. **加法端点 `GET /sessions/{id}/team`**：返回该根会话 roster 的只读投影。每一行 = **十键条目原样** + 一个 `member` 子对象（复用 C-06 `MemberView` 的六个字段名），并带 `max_members`（来自 `MAX_MEMBERS`）。MUST NOT 往十键条目里加第 11/12 个键，MUST NOT 改 `GET /sessions`。
2. **能力声明**：`capabilities` 加一键 `agent_team`（加法）；旧宿主没有这个键时壳 SHALL 完全不显示 Team 形态。
3. **壳 Team 面板**：启用 Team 的根会话显示 Lead/团队标识与 roster（名字、preset、状态、最近活动、生效模型——模型从成员自己日志的 `model/request` 来，壳不猜）。
4. **轻任务板 v1 = 会话树派生**：每卡 = 一个成员/委派会话；状态按固定优先级派生——宿主活条目三态 → 父日志回执 `status` → `stop_reason` 词表；**未知 `stop_reason` MUST 显示「未识别结束原因」，MUST NOT 回落成「已完成」**（C-08 的失败态映射在此复用，不另立状态词）。
5. **打开成员**：走 C-04 的运行中只读直播；`ended` 后回落历史回放；composer 只读，不发 `/messages` / `/resume` / `DELETE`。
6. **打断**：人点停止 → 复用既有 `POST /sessions/{id}/cancel`（对运行中子会话生效，宿主已有 `cancel_child`）；根会话行为不变。
7. **零协议变更**：`protocol` 仍 `1`、`features` 仍两项、事件词表无新增；不新增 durable 事件，不建壳侧第二真相。

## 明确不做

- 可自由建/认领/重开/释放的持久任务账本（D5 的 A 案；触发条件未满足）。
- 验收徽章与证据视图（Phase 3 的 `agent-verification-gate`）。
- 人 → 成员直接对话（Phase 4）、审批上抛 UI（Phase 4）、worktree。
- 模型选择/升档入口（Phase 3 的 `team-model-tiering` 明确拒绝 router）。
- 成员的重命名、resume、delete；嵌套团队的面板。
- 在壳里推断子会话 id 或伪造运行中条目（既有 S0/S1 约束继续成立）。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| C-04 `subagent-live-visibility` | 本分支已含子会话事件/历史分支（代码在，未归档） | 提供「点开运行中子会话的只读直播」；**本 change 串行其后** |
| C-10 `agent-team-policy-and-roster` | 同步 propose | 提供成员生产者；**没有它面板永远为空**，本 change 串行其后 |
| C-06 `team-member-surface` | 本分支已含（代码在，未归档） | 提供 `MemberView` 与 `MAX_MEMBERS`；十键形状按 C-03 合并后的基线读 |
| C-05 结构化回执 / C-08 失败态 | 本分支已含（代码在，未归档） | 卡片的终态与失败态直接消费它们，MUST NOT 新造状态词 |
| C-07 `agent-team-messaging` | 本分支已含（代码在，未归档） | 打断走宿主既有取消通道；消息输入框不在本 change |

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/shell-agent-team-mvp/**` 与 `docs/verification/shell-agent-team-mvp-uat.md`。`src/**`、`shell/**`、`tests/**`、`openspec/specs/**`、`main` 一律不碰。

apply 阶段的落地面（另立分支）：`src/mini_harness/cli/host.py`（`GET /sessions/{id}/team`、`capabilities.agent_team`、`POST /sessions/{id}/cancel` 的子会话分支）、`src/mini_harness/session/host.py`（roster 投影序列化）、`shell/src/core/team.ts`（新增：派生卡片状态）、`shell/src/runtime/*`（取端点）、`shell/src/stores/app.ts`（selector）、`shell/src/components/TeamPanel.tsx`（新增）、`shell/tests/…`。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 端点形状：`GET /sessions/{id}/team` 每行恰是十键 + `member` 六字段 + 顶层 `max_members`；`GET /sessions` 十键逐项不变 | `uv run pytest tests/test_cli_host_protocol_surface.py` |
| A2 | 能力协商：`GET /health` 的 `capabilities` 多一个 `agent_team`；`protocol=1`、`features` 两项不变；前端在无该键时不发团队请求、不渲染面板 | `npx vitest run shell/tests/…` |
| A3 | 面板与宿主同源：roster 的名字/preset/状态/`last_seq` 与 `GET /sessions/{root}/team` 逐项相等；不出现壳侧推断的成员 | 壳用例 |
| A4 | 卡片状态：`running` / `idle` / `ended` + 回执 `status` + `stop_reason` 三级派生；`TEAM_BUDGET_EXCEEDED` 显示失败态 | `shell/tests/core/team.test.ts` |
| A5 | 未知词不冒充完成：`stop_reason` 不在词表里时显示「未识别结束原因」，MUST NOT 出现「已完成」 | 同上 |
| A6 | 打开成员：`running` 走 `/events?snapshot=1`、`ended` 走 `/history/events`；composer 只读、不发任何变更请求 | 壳用例 |
| A7 | 打断：点停止后成员 `ended`、无 `running` 残留；根会话的 `POST /cancel` 行为与基线逐帧一致 | `uv run pytest tests/ -k cancel` |
| A8 | 回退与门禁：host 未开 Team → 界面与既有无 Team 形态逐像素同构（快照）；壳门禁（typecheck / vitest / E2E / 边界扫描）全绿 | `scripts/shell-gates.sh` + `npm run typecheck` |

## 回滚

`git revert` 整支 change：端点、能力键、面板与 `core/team.ts` 一起消失；旧壳对旧宿主仍是 `protocol: 1`（它没见过 `agent_team` 键，也不会请求该端点）。没有 durable 格式、没有事件、没有配置迁移。

## 可逆性

**完全可逆**。唯一副作用是一个只读端点与一个能力键的加法；壳的版本兼容按「缺键即不显示」处理，不需要数据迁移。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| `name` / `preset` 不进读面九键（C-06 F1），壳要名字须自加加法端点 | measured（`team-member-surface/design.md` §6 F1、`docs/agent-team/02-architecture-and-boundaries.md:87`） |
| 十键 = 九键 + `parent_tool_call_id`（C-03 已合入 C-06 基线） | measured（`team-member-surface/tasks.md` 0.1、`docs/verification/team-member-surface-real-endpoint.md` R4） |
| 壳对未知 `stop_reason` 回落「已完成」 | measured（`shell/src/core/groups.ts:188-200`、`shell/src/core/notify.ts:119`，`7f23008`） |
| `POST /sessions/{id}/cancel` 只认根会话；宿主已有 `cancel_child` | measured（`session/host.py:539-549`、`cli/host.py` 的取消路由） |
| 壳的会话头已按 `model/request` 显示模型 | measured（`openspec/specs/web-shell/spec.md:161`） |
| 轻任务板只能会话派生（账本未触发） | judged（D5 的触发条件未出现；`02` §7、ADR-0073） |

## DSH 对齐

一手出处见 `docs/verification/agent-team-dsh-parity-review.md` §3（`fcc0ad46`）；本 change 不新增 DSH 断言：

- **deferred（mini 设计选择）**：任务板走「会话派生只读」，DSH 走 `TeamTaskSnapshot` 持久任务 DAG；代价是不能自由建任务，触发条件与进入判据在 ADR-0073。
- **simplified**：DSH 的会话层级有面包屑切换器与 hover card 度量，mini 只做 roster 面板 + 打开成员。
- **aligned（方向）**：成员关系是父级目录事实、执行状态读子会话自身——mini 的十键条目 + 活条目三态是这个分工的同一形状。
```

## 3. 这个 change 的变更面（审范围先看这张表）

| # | 变更面 | 具体形状 | 是否已有 | 来源 |
| --- | --- | --- | --- | --- |
| 1 | 宿主端点 `GET /sessions/{id}/team` | 顶层 `max_members` + `members[]`；每行 = 十键条目原样 + `member` 六字段 | **无**（路由清单 `cli/host.py:400-430` 里没有 `/team`） | proposal「What Changes」1；design §2.1；host-api delta |
| 2 | 能力键 `capabilities.agent_team` | 布尔加法键；壳读不到就完全不启用 Team 形态 | **无**（`_capabilities` 恰好五键，`cli/host.py:348-360`） | proposal 2；design §2.2；host-api delta |
| 3 | `POST /sessions/{id}/cancel` 支持活子会话 | 先查根、再查活子；命中子 → 202，子日志按 `ABORTED` 收尾 | **已有**（`cli/host.py:900-915` 已调 `cancel_child`，C-02 已合入） | proposal 6；design §2.3；host-api delta（**与实况有偏差，见 §7-F1**） |
| 4 | 壳 `core/team.ts` | `memberRowsFrom()`、`cardStateOf()`、`capabilityOn()` 三个纯函数 | **无** | design §2.4 / §5 |
| 5 | 壳 `runtime/*` | 两个只读请求：`/health` 读能力、`/sessions/{id}/team` 读 roster | 无对应请求 | design §2.4 |
| 6 | 壳 `stores/app.ts` | team roster selector + 「停止成员」意图转发 | 无 | design §2.4 |
| 7 | 壳 `components/TeamPanel.tsx` | 新增：面板 + 轻任务板 + 打开成员 + 停止 | **无** | design §2.4 |
| 8 | 壳 `components/SessionHeader.tsx` | 加 Team 标识，**不得**改既有字段与 `data-testid` | 有（`SessionHeader.tsx:36-97`） | design §2.4 |
| 9 | 明确不加 | 第 11/12 键、`names` 顶层映射、`POST …/team/{name}/stop`、轮询定时器、成员消息输入框 | — | proposal「明确不做」；design F1/F2/F3 |

**协议冻结面**（这个 change 承诺一字不动）：`protocol` 仍 `1`、`features` 仍 `["delta","chunks"]`、既有五个 `capabilities` 键名与值不变、`GET /sessions` 仍十键、不新增 durable 事件、父 SSE 帧序列不变。对应判据 A1/A2，主规格出处 `host-api/spec.md:189`、`:322`。

## 4. 壳侧 Team MVP 的全部「功能展示面」

下面 10 个面 + 1 组「明确不做」。每个面固定回答：**位置 / 字段级内容 / 状态与派生 / 交互 / 空态 / 加载态 / 错误态 / 刷新与来源 / 明确不做 / 继承还是新增 / 视觉描述**。

> **先说一个范围事实**：`design.md` 只钉了「`TeamPanel.tsx` 是新增组件」和「`SessionHeader` 加 Team 标识」，**没有钉面板挂在哪里**。§8 给出推荐挂载点（并标注这是推荐、不是规格），另一个会话照 §8 生成原型即可，但需要知道这一条等人裁。

### 面 1 · 会话头 Team 标识（Lead / 团队身份）

- **位置**：主区顶部 `SessionTopBar` 里的会话头右侧，紧挨状态徽标；只在**当前会话是 `depth === 0` 的根会话、且 `capabilities.agent_team` 为真**时出现。注意：壳无法知道「某个根会话自己有没有开 Team」——宿主只给宿主级能力键，`/team` 对未开 Team 的根也回空 roster，这一不可区分性见 §7-F7。
- **字段级内容**：`Team（2/8）`——`2` = roster 行数，`8` = `max_members`（常量 `MAX_MEMBERS = MAX_ACTIVE_SUBAGENTS = 8`，`session/delegation.py:17-20`）。不显示成员名字（名字在面板里）。点击它开/关面板（`aria-expanded`）。
- **状态与派生**：`N` 取 `/team` 响应的 `members.length`；`8` 取 `max_members`；两者都真值渲染，不做本地推算。**不能**用 `/sessions` 里 `parent_session_id` 的条数代替（那是 C-04 的子代理目录，含已收尾的，口径不同）。
- **交互**：点击切换面板；键盘 Enter/Space；焦点环沿用 `.icon-btn`/`chip` 既有样式；带 `title`「团队（2/8 上限）」。
- **空态**：`members` 为空时仍显示 `Team（0/8）`（面板里是空态文案），不隐藏标识。理由：壳本来就分不清「这个 Lead 没开 Team」与「开了但还没建成员」（§7-F7），隐藏标识只会让两种情况一起消失，用户更无从知道 Team 能力存在。
- **加载态**：未取到 `/team` 前显示 `Team`（无计数），不显示 `Team（0/8）` 以免谎报空。
- **错误态**：`/team` 失败时标识保持可点，计数留空；错误在面板里表达（面 9）。
- **刷新与来源**：`GET /health` 的 `capabilities.agent_team` + `GET /sessions/{id}/team` 的 `members.length` / `max_members`。
- **明确不做**：不加「Lead」字样徽标以外的身份推断（宿主没有「谁是 Lead」字段，根会话即 Lead）；不改会话头既有字段、不改任何 `data-testid`（design §2.4 明写）。
- **继承 / 新增**：**半新增**。位置、栅格、`chip`/`status` 视觉、`title` 约定全部继承 `SessionHeader.tsx:39-96` 与 `shell.css:747-755`；新增的只是一个 chip 与一个开关。
- **视觉描述**：会话头第二行 meta 的末尾，一个 22px 高的胶囊：浅底 `rgba(255,255,255,0.06)`、11px 字、`--label-primary`，文案 `Team 2/8`（数字用 `tabular-nums`）；悬停底色升到 `--surface-hover`；与「完全访问」红色胶囊同一排但不抢色。

### 面 2 · Team 面板容器（外壳、焦点、关闭）

- **位置**：推荐挂在会话头 Team 标识下方（锚定浮层，`position: fixed` + `z-popover` + `shadow-float`，参考 `SubagentDirectory.tsx:27-46` 的既有做法）；宽 360px，最大高 60vh，内部滚动。**备选**（需多改一个文件、属范围扩张）：右栏新增第 5 个页签「团队」（`RightRail.tsx:77-92` 现有 4 页签）。
- **字段级内容**：容器本身不显示数据，只有三段：① roster 行列表（面 3）；② 「轻任务板」小标题 + 卡片区（面 4）；③ 底部一行 `上限 8 · 只读投影`。
- **状态与派生**：面板可见性只由用户操作（点标识）与 Esc/点外部决定，**不由**数据到达驱动；数据为空也照样能开。
- **交互**：Esc 关闭；点面板与触发器之外关闭；再点触发器关闭；打开时焦点进入面板第一行，关闭后焦点回到触发器；不改变页面滚动位置（沿用侧栏菜单的浮层约定，`web-shell/spec.md:27`「打开与关闭 MUST NOT 改变…`scrollHeight`/`scrollTop`」）。
- **空态**：见面 7。
- **加载态**：见面 8。
- **错误态**：见面 9；错误不关面板。
- **刷新与来源**：面板每次打开触发一次 `/team` 重读（design F3 的「人点开面板」触发点）。
- **明确不做**：不做常驻侧栏面板、不做可拖拽 dock、不做多面板并存、不做嵌套团队层级（深度上限 1）。
- **继承 / 新增**：**新增**（容器）；浮层行为继承 `SubagentDirectory` 与侧栏菜单的既有语义。
- **视觉描述**：白/深色卡面 `--surface-raised`，1px `--line-strong` 边，圆角 12px，投影 `shadow-float`；内边距 8px；顶部一条 12px 小标题「团队 · 2 名成员」；两段之间 1px 分隔线。

### 面 3 · roster 成员行（十键原样 + `member` 子对象）

- **位置**：面板第一段；一行一个成员；行高 28px（与侧栏会话行同度量），左侧缩进 0（面板内不再嵌套）。
- **字段级内容**（`/sessions/{id}/team` 每行的 10 + 6 个字段逐个落到界面）：

| 字段 | 类型 / 取值 | 在成员行怎么显示 | 缺省 / 边界 |
| --- | --- | --- | --- |
| `session_id` | string | 不占主视觉；进 `title` 与可选 trailing 短 id（前 8 位、等宽） | 必有 |
| `title` | string | 次行/悬停 `title`：该子会话的派生标题（通常等于任务首行） | 空 → 用 `session_id` 前 8 位 |
| `status` | `running` \| `idle` \| `ended` | 不直接用；按三级派生（面 4 的算法）出状态点与文案 | 见 §6.2 |
| `workspace` | string | 不显示（成员与父同工作区）；只进 `title` | — |
| `created_at` | ISO 8601 | 不直接显示；`member.started_at` 优先 | — |
| `last_seq` | int | 与 `member.last_seq` 同值，显示为「活动 42」 | 0 → 「活动 0」 |
| `turns` | int | 「N 轮」小字 | `0` 也显示（与列表口径一致） |
| `parent_session_id` | string \| null | 不显示（恒等于根会话 id） | — |
| `depth` | int | 不显示（成员恒为 1）；**只**用于「depth>0 查询返回空」的服务端语义 | — |
| `parent_tool_call_id` | string \| null | v1 **不显示**、不跳转；只进行 `title` 便于对日志 | 根会话为 `null` |
| `member.name` | string | **主文本**：13px、`--label-primary`、单行 truncate | **空 → 整行丢弃**（匿名成员不存在，design §4.1） |
| `member.session_id` | string | 与行的 `session_id` 相同；只用一处（title） | — |
| `member.status` | `running` \| `idle`（**实际只会是这两个**） | 状态点 + 文案「运行中」/「空闲」 | 见 §7-F4 |
| `member.preset` | string \| null | preset 胶囊：`explorer`，11px、浅底、`--label-secondary` | `null` → 显示「默认」而不是隐藏整行（design §4.1 把 name/preset 写在同一格，`preset` 为 `null` 是合法值） |
| `member.last_seq` | int | 「活动 42」，等宽 11px `--fg-muted` | 缺失 → `—` |
| `member.started_at` | ISO 8601（子日志首条 `ts`，`session/host.py:318-325`） | 相对时间「12 分钟前」（`core/time.ts:10-20` 的 `relativeTime`） | 坏值 → 「刚刚」 |

- **状态与派生**：状态点+文案完全由面 4 的 `cardStateOf()` 算法给，行与卡**同一函数**，不许各写一套。状态点在两种状态间切换不得改变行高（沿用侧栏会话行约束）。
- **交互**：整行是 `<button>`：点击 = `selectSession(member.session_id)` 打开该成员（面 5）；悬停 `--interactive-hover`；`focus-within` 露出 trailing「停止」按钮（面 6）；`aria-label` 含名字与状态文案；当前选中的成员行带 `aria-current="true"`，左侧 2px 品牌色竖条（沿用 `.side-row.selected::before`）。
- **空态**：没有行可渲染 → 面 7。
- **加载态**：不显示骨架假行（design §4.3 明写 MUST NOT 显示加载占位或伪造行）。
- **错误态**：单行数据坏（缺 `member`）→ 丢弃该行，不报错（design §5 S1「缺 `member` 的行被丢弃」）。
- **刷新与来源**：`GET /sessions/{id}/team`；刷新触发点见面 10。壳**不得**用 `/sessions` 或工具事件拼行。
- **明确不做**：不做行内改名、删除、resume；不做行内消息输入；不做第 11 键（如 `display_name`）；不把 `name` 提升到行顶层。
- **继承 / 新增**：**新增组件，视觉可继承**。28px 行高、圆角、hover 底色、状态点、缩进度量都照抄 `shell.css:419-469`；但面板不在侧栏里，不能复用 `SessionSidebar` 的行组件本身。
- **视觉描述**：一行三段：`● 运行中` 状态点+文案（6px 点，蓝 `#8fb6ff`）· 名字 `scout`（13px 主色）· 右侧 `explorer` 胶囊 + `活动 42` + `12 分钟前`（11px，`--fg-muted`，等宽数字）；行悬停时右侧换成 24×24 的圆形停止按钮，占位不塌缩。

### 面 4 · 轻任务板卡片（状态三级派生 + 失败面）

- **位置**：面板第二段，标题「轻任务板」，卡片竖向排列（每卡一行块），与 roster 行**同一批成员**但表达不同：行是「谁在」，卡是「这趟交没交成」。UAT U3 的观察就是「面板两行 + 任务板两卡」。
- **字段级内容**：

| 卡片字段 | 来源 | 展示 |
| --- | --- | --- |
| 成员名 | `member.name`（roster）或父日志回执 + 已收尾条目 | 13px 主文本 |
| 状态 tone | 三级派生（见下） | 状态点/胶囊：运行中（蓝、点脉冲）/空闲（灰）/已结束·成功（灰）/已结束·失败（红）/未识别（琥珀+问号） |
| 原因文案 | `stop_reason` → 既有 `STOP_LABEL`（`core/groups.ts:188-196`）；词表外 → 「未识别结束原因」 | 11px，失败态用 `#f39a9a` |
| 轮 / 步 | 回执 `turns` / `steps`（`-1` 表示读不出） | 「3 轮 · 9 步」；`-1` → 不显示 |
| 用时 | 回执 `duration_ms` | 「3 分 4 秒」，沿用 `core/elapsed.ts` 的 `formatElapsed` |
| 子会话短 id | 回执 `child_session_id`（派发前失败是空串） | 等宽 11px；空串 → 不显示 |
| `failure_code` | 回执 | 只进 `title`，不占版面（内部诊断词，如 `TEAM_BUDGET_EXCEEDED`） |
| 最近活动 | `member.last_seq` / `started_at` | 「活动 42 · 12 分钟前」 |

- **状态与派生（唯一算法，行与卡共用）**：
  1. 行还在 `/team` 里 → 用 `member.status`：`running` → 「运行中」；`idle` → 「空闲」。**`idle` 不是完成**（一轮收尾但成员还活着，C-10 会等消息）。
  2. 行已从 `/team` 消失（成员收尾）→ 读父会话日志里该次委派的 `tool/result.subagent`（C-05 八键）：`status` 给出成功/失败族，`stop_reason` 给出具体原因。
  3. 回执缺失或 `status` 不认识 → 落 `stop_reason` 词表，按 `STOP_LABEL` 显示具体原因；词表外 → 「未识别结束原因」，**MUST NOT** 回落「已完成」。（这一步与熔断映射的冲突见 §7-F2：熔断回执的 `status` 是 `io_failed`、`stop_reason` 才是 `TEAM_BUDGET_EXCEEDED`。）
- **交互**：卡片整体可点（打开成员）；卡内「停止」只对 `running` 出现；卡内不出现任何编辑/认领/重开入口（spec 明写 MUST NOT）。
- **空态**：无成员时卡片区整体不渲染（只留面 7 的一行空态），不出现空卡框。
- **加载态**：不出现占位卡。
- **错误态**：`TEAM_BUDGET_EXCEEDED` → **失败态**（红），文案「团队预算超限」，**不显示「已完成」**；未知 `stop_reason` → 「未识别结束原因」（琥珀，不是红也不是绿）。
- **刷新与来源**：卡片的终态来自**父会话自己的 durable 记录**（打开父会话时已在 projection 里），不需要额外请求；行来自 `/team`。两者按 `session_id` 对齐。
- **明确不做**：不新增状态词（只用「运行中/空闲/已结束+原因/未识别」这套）；不做任务账本（不可创建、不可认领、不可重开、不可编辑）；不显示 token/成本（C-08 预算读数不在本 change 的展示面）；不做拖拽排序。
- **继承 / 新增**：**新增**。状态色可继承 `shell.css:872-915` 的 `.status` 与 `:1848-1851` 的 `chip-soft.danger`。
- **视觉描述**：卡片 = 一行 44px 的块：左 3px 竖条表示 tone（蓝=运行、灰=空闲、红=失败、琥珀=未识别），中间两行文本（名字 13px / 原因 11px muted），右侧 `3 轮 · 9 步 · 3 分 4 秒` 与一个 24px 停止按钮；卡片底色 `rgba(255,255,255,0.03)`，hover 到 `--surface-hover`。

### 面 5 · 打开成员（主区只读直播 / 回放 + composer 只读）

- **位置**：主区画布 + 底部 composer；不在面板内展开。点行或点卡即切换主区会话。
- **字段级内容**：完全是既有会话视图——会话头（标题、短 id、工作区、模型、审批、沙箱、状态徽标）+ 画布记录 + composer。**模型**从成员自己日志的 `model/request` 来（`web-shell/spec.md:161`），壳不猜；成员行本身不显示模型（design §4.1 把「生效模型」列为「打开成员后由既有会话头显示」）。
- **状态与派生**：`running` / `idle` → `GET /events?snapshot=1` 只读直播（C-04 已合入，`stores/app.ts:345-358`）；`ended` → `GET /history/events?from=0` 回放；`depth > 0` 的 composer 恒只读、placeholder「子代理会话（只读查看）」（`Composer.tsx:141-143`、`:657`）。
- **交互**：点击选择、键盘可达（行是 button）；切回根会话随时可行；面板可保持打开或关闭（推荐关闭，见 §8）。
- **空态**：成员刚被派发、日志还没有记录 → 直播流给 snapshot，画布为空但连接正常（既有行为，不新增空态）。
- **加载态**：既有「正在连接」/快照加载由既有流承担，本 change 不加新 loading。
- **错误态**：子会话收尾后流以 `stream/end` 收口、后续 `/events` 404 → 壳回落 `/history/events`（C-04 已定）。
- **刷新与来源**：`/events` 或 `/history/events`；**不**因为打开成员而发 `/messages`、`/resume`、`DELETE`（`stores/app.ts:1141-1145` 已硬拦 resume）。
- **明确不做**：不在面板里内嵌成员流；不给成员开消息输入；不做面包屑切换器（DSH 的面包屑是 simplified 掉的）。
- **继承 / 新增**：**完全继承**（C-04 的既有能力）。C-11 只是多了一个调用入口。
- **视觉描述**：与打开任何子会话完全一致——主区照旧，composer 灰显且占位文案说明只读；不额外加横幅或徽标。

### 面 6 · 停止（打断）按钮

- **位置**：成员行 trailing 槽位（hover/focus 露出）+ 卡片右侧；另可复用 composer 的停止按钮语义。**不**放在会话头。
- **字段级内容**：只有一个图标按钮（`Icon name="stop"`），`aria-label`「停止」/`title`「停止该成员」，`aria-busy` 在请求在途时为真；不显示倒计时、不显示进度。
- **状态与派生**：只在 `member.status === "running"` 时出现/可用；`idle` 与已结束成员不显示（宿主对空闲成员返回 `200 {cancelled:false}`，显示一个点了没反应的按钮只会误导——这是推荐口径，规格只钉了「点停止后行变 ended」）。
- **交互**：单击即发一次 `POST /sessions/{member_id}/cancel`；请求在途禁用并显示 busy；**不弹二次确认**（与根会话 composer 停止一致，`Composer.tsx:779-791`）；不得连点发第二次。
- **空态 / 加载态**：不适用（按钮只在运行中出现）。
- **错误态**：`404`（成员已消失）→ 静默，随后列表刷新把行收敛；网络错误 → 行内一行红字「停止失败」，可重试；不得把失败说成「已停止」。
- **刷新与来源**：响应 `202 {cancelled:true}`（子会话）/ `200 {cancelled:false}`（不在跑）；真正的状态变化靠随后 `turn/end` 触发的一次 `/team` 重读（面 10），不本地乐观改状态。
- **明确不做**：不调模型工具 `interrupt_agent`；不新增 `POST …/team/{name}/stop`；不做「全部停止」；不改根会话停止路径一帧。
- **继承 / 新增**：**半新增**。端点、响应、`cancelTurn` 的调用方式继承 `cli/host.py:900-915` 与 `stores/app.ts:1123-1135`；圆形停止按钮的视觉参考 `Composer.tsx:779-791` 的 32px `.send`，行内槽位按 24px 收紧。
- **视觉描述**：24×24 圆形、无文字、`--fg-muted` 图标，hover 变红底 `rgba(242,90,90,0.1)` 与红图标；在行里默认 `visibility:hidden`，hover/`focus-within` 才出现，占位不塌缩（照抄会话行「时间换按钮」的槽位做法）。

### 面 7 · 空态（三种，必须分开）

| 情形 | 触发条件 | 界面 | 出处 |
| --- | --- | --- | --- |
| **A 未启用 Team** | `GET /health` 无 `capabilities.agent_team`（旧宿主），或为 `false` | **完全不渲染** Team 形态：没有 Team 标识、没有面板、不发 `/team` 请求；界面与改动前逐像素同构（快照判据） | web-shell delta「旧宿主完全回退」；A2/A8；U6(b) |
| **B 启用但 roster 空** | 有 `agent_team`（或 `/team` 返回 `members: []`） | 面板里**一行**「还没有成员」，不显示加载占位、不显示假行、不显示空卡框 | design §4.3 |
| **C 端点不存在** | `GET /sessions/{id}/team` 404 | 视为旧宿主：不渲染面板、不报错、**不重试** | design §4.3 |

- **额外事实**：`/team` 对「根会话没开 Team」与「开了但没成员」都返回 200 + 空 `members`（design §2.1），所以壳**无法区分** B 的两种成因——空态文案只能有一套（推荐「还没有成员」）。这是一条规格空白，见 §7-F7。
- **继承 / 新增**：文案与样式可继承侧栏的空态行（`SessionSidebar.tsx:397-404` 的 `text-xs text-fg-muted` 单行）；三种分支本身是新增。

### 面 8 · 加载态

- **位置**：面板内 roster 段首行。
- **内容**：一行「正在读取团队…」（`text-xs`、`--fg-muted`），**不是**骨架卡、**不是**灰色占位行。
- **状态与派生**：只在**首次**取数时为真；刷新（切会话、`turn/end`、重点开面板）期间**保留旧行**，不闪回加载态。
- **交互**：加载中面板可关闭；不阻塞主区。
- **空态**：加载结束且为空 → 面 7-B。
- **错误态**：加载失败 → 面 9。
- **刷新与来源**：见面 10。
- **明确不做**：不显示进度条/百分比（roster 没有进度量）。
- **继承 / 新增**：**新增但可继承样式**——壳已有同构的单行加载文案（`SessionSidebar.tsx:402` 的「正在加载会话…」）。
- **规格状态**：**规格空白**。design 只写了「空 roster MUST NOT 显示加载占位」，没写首帧加载怎么表达（§7-F8）。

### 面 9 · 错误态

| 错误 | 触发 | 界面 | 出处 |
| --- | --- | --- | --- |
| **失败态：团队预算熔断** | 卡片终态 `stop_reason === "TEAM_BUDGET_EXCEEDED"` | 卡片红色 tone + 文案「团队预算超限」；**MUST NOT** 出现「已完成」 | web-shell delta Scenario「熔断成员显示失败态」；`core/groups.ts:195` |
| **未识别结束原因** | `stop_reason` 不在既有词表 | 琥珀 tone + 「未识别结束原因」；**MUST NOT** 回落「已完成」 | web-shell delta Scenario「未知结束原因不冒充完成」；A5 |
| **`/team` 请求失败（5xx/网络）** | 非 404 | 面板内一行红字「读取团队失败」+ 手动「重试」；**保留**上一次渲染的行；不自动重试 | **规格空白**（design 只定义 404 与空态）；参考 `web-shell/spec.md:27`「刷新失败 MUST NOT 清空已渲染列表」 |
| **`/team` 404** | 旧宿主 | 静默回退（面 7-C），不显示错误 | design §4.3 |
| **`401`** | 令牌失效 | 全局令牌弹窗（既有），面板不单独处理 | web-shell「令牌门禁」 |
| **未知帧 / 未知 `stop_reason`** | 事件流 | 忽略未知帧、未识别词显式显示，不崩 | design §4.3 |

- **位置**：错误文案都落在面板内、roster 段上方的一行，不弹 toast、不占主区。
- **继承 / 新增**：**新增文案位，样式继承**——壳已有同构错误行（`SessionSidebar.tsx:387` 的 `sessions-error`、`App.tsx:523` 的 `portal-error`，都是 `text-xs text-red-400`）。
- **视觉描述**：一行 12px 红字（`#f39a9a`），右侧一个下划线文字按钮「重试」；紧贴 roster 段上沿，不撑高面板。

### 面 10 · 刷新时机与数据来源（不是视觉面，但决定原型的交互）

| 触发 | 请求 | 备注 |
| --- | --- | --- |
| 壳启动 / 协议握手 | `GET /api/health` | 读 `capabilities.agent_team`；这是唯一的能力来源，缺键 = 不启用 |
| 打开一个根会话 | `GET /api/sessions` **并行** `GET /api/sessions/{root}/team` | 两请求并行（design §3.2），不串行 |
| 当前根会话 `turn/end` 到达 | 重读 `/team` | 成员派生/收尾都在轮边界发生，轮末是最自然的新鲜点 |
| 人点开 Team 面板 | 重读 `/team` | design F3 的第三个触发点 |
| 人点「重试」 | 重读 `/team` | 仅错误态出现 |
| 切到另一个根会话 | 重读该会话的 `/team` | 面板内容随会话切换，不缓存跨会话 |
| 打开成员 | `GET /events?snapshot=1` 或 `GET /history/events?from=0` | 由 `depth/status` 决定，既有逻辑 |
| 点停止 | `POST /sessions/{id}/cancel` | 之后不本地改状态，等下一次 `/team` 重读 |
| **禁止** | `setInterval` / `setTimeout` 轮询 roster | tasks 3.5 明确用边界扫描判「全树无定时器轮询」 |

- **数据来源纪律**（三条硬边界）：① 成员身份只来自 `/team`，壳不另存第二份；② 终态只来自父日志回执，不从工具事件推断成员 id；③ 壳 MUST NOT 推断子会话 id（proposal「明确不做」最后一条）。
- **注意**：`/sessions` 本身有「页面可见时定期刷新（≤10s）」的既有行为（`web-shell/spec.md:27`），那是**会话列表**，不是 roster；不要把它的节奏当成 roster 的刷新依据。

### 面 11 · 明确不做的展示面（原型里也不能出现）

| 不做 | 为什么 | 出处 |
| --- | --- | --- |
| 设置页里的 Team 设置项（开关、成员上限、预算） | `max_members` 是常量 8，不是配置项；C-11 不碰设置页 | C-06 F4；C-10 spec「MUST NOT 新增 `[team] max_members` 配置项」；proposal 明确不做 |
| 第 11/12 个键（行内 `name` / `preset` / `display_name`） | 十键读面被 C-02/C-03 判据冻结；C-06 F1 已裁名字不进读面 | §6.1 / §6.5 |
| 顶层 `names` 映射让壳自己 join | design F1 的次选（容易漏行） | design §6 F1 |
| 成员消息输入框 / 人 → 成员对话 | Phase 4；本 change 明确不做 | proposal「明确不做」 |
| 可创建/认领/重开/编辑的任务账本 | D5 触发条件未满足；v1 只能会话派生 | proposal「明确不做」；design §9（deferred） |
| 验收徽章、证据视图 | Phase 3 另一件 | proposal「明确不做」 |
| 成员 rename / resume / delete | proposal「明确不做」 | 同上 |
| 嵌套团队的面板 | 深度上限 1 | proposal「明确不做」 |
| 模型选择 / 升档入口 | Phase 3 的 `team-model-tiering` 拒绝 router | proposal「明确不做」 |
| 侧栏 Team 区 / 改侧栏会话行 | C-11 的落点清单里没有 `SessionSidebar.tsx` | design §2.4 |
| 改 `subagent` 工具卡 | 既有工具卡不属于本 change | design §2.4 |
| 第 5 个右栏页签 | 备选方案，需改 `RightRail.tsx`，属范围扩张（见 §8） | design §2.4 未列该文件 |

## 5. 每个面「继承」还是「新增」总表

| # | 面 | 结论 | 一句视觉/布局描述 |
| --- | --- | --- | --- |
| 1 | 会话头 Team 标识 | **半新增**（位置与样式继承） | 会话头 meta 末尾的 22px 胶囊 `Team 2/8`，与状态徽标同排 |
| 2 | Team 面板容器 | **新增** | 会话头下方 360px 锚定浮层，圆角 12px、浮起投影、两段分隔 |
| 3 | roster 成员行 | **新增**（度量继承 `.side-row`） | 28px 一行：状态点 · 名字 · preset 胶囊 · 活动/时间；hover 换停止按钮 |
| 4 | 轻任务板卡片 | **新增**（状态色继承 `.status`） | 44px 卡片：左 3px tone 竖条 + 名字/原因两行 + 右侧计数与停止 |
| 5 | 打开成员 | **完全继承** | 就是既有子会话视图，composer 灰显只读 |
| 6 | 停止按钮 | **半新增**（端点与视觉继承） | 24px 圆形图标，hover 变红，行内默认隐藏 |
| 7 | 空态（三型） | **新增分支**，样式继承 | 单行 12px muted 文案「还没有成员」；未启用时什么都不渲染 |
| 8 | 加载态 | **新增**，样式继承 | 单行「正在读取团队…」，不是骨架 |
| 9 | 错误态 | **新增文案位**，样式继承 | 面板内一行 12px 红字 + 「重试」 |
| 10 | 刷新时机 | **新增逻辑**，无视觉 | 三触发点 + 一次显式重试；全树无定时器 |

## 6. 你点名的那段范围，逐条解释

### 6.1 成员行是「十键原样 + `member` 子对象」

- **约束了什么**：`GET /sessions/{id}/team` 的每一行**先是一个完整的会话条目**（`session_id`/`title`/`status`/`workspace`/`created_at`/`last_seq`/`turns`/`parent_session_id`/`depth`/`parent_tool_call_id`），再在上面**并列**挂一个 `member` 对象，其六个键名逐字等于 C-06 的 `MemberView`（`name`/`session_id`/`status`/`preset`/`last_seq`/`started_at`）。行不是新造的行形状，是「既有条目 + 身份」。
- **为什么这么定**：① 壳拿到的行可以直接喂既有会话条目消费逻辑（打开成员、对齐 `/sessions`、按 `session_id` join）；② 名字/preset 是 Team 新增的身份信息，放在子对象里不会污染被冻结的读面；③ 六字段逐字复用 `MemberView`，宿主只需把进程内投影序列化，不用第二套命名。
- **出处**：`session/host.py:368-380`（`MemberView` 六字段）、`:382-400`（`roster_of` 只投影不写日志）；C-06 `design.md` §6 F1、C-06 `tasks.md` 0.1/2.1；C-11 `proposal.md`「术语」「What Changes」1；`design.md` §2.1 / §6 F1 / A1；`specs/host-api/spec.md`「Requirement: 团队 roster 的只读投影端点」+ 三个 Scenario；主规格 `host-api/spec.md:189`、`:291`、`:308`（十键原文）。
- **边界**：`depth > 0` 的 id 查询 → 200 + 空 `members`（成员不能当 roster 根）；未知 id → 404 `SESSION_NOT_FOUND`；查询不写日志、不改 `last_seq`、不影响 replay。

### 6.2 状态三级派生

- **约束了什么**：卡片/行的状态必须按**固定优先级**算，且只有一套算法：① 宿主活条目的 `running`/`idle` → 原样显示；② 活条目已消失（`ended`）+ 父日志有回执且 `status` 认识 → 用回执的 `status` 族；③ 回执缺失或 `status` 不认识 → 落 `stop_reason`：词表内按既有 `STOP_LABEL` 显示，**词表外显示「未识别结束原因」，MUST NOT 显示「已完成」**。
- **为什么这么定**：「是否活着」和「这趟交没交成」是两个信息源。活的判定只有宿主注册表说得清（`derive_member_status` 读子日志末条：`turn/end` → `idle`，其余 → `running`）；交没交成只有父日志回执说得清。合成一个「状态」就会把「跑完」当「完成」——C-08 的 `TEAM_BUDGET_EXCEEDED` 正是「跑完但失败」。壳今天对未知 `stop_reason` 一律回落「已完成」（`core/groups.ts:198-201`），这正是本 change 要修的那条。
- **出处**：`design.md` §4.2（唯一算法）+ §3.6；`specs/web-shell/spec.md`「Requirement: 轻任务板由会话树派生且不冒充完成」；A4/A5；`session/host.py:348-365`（`derive_member_status` 只读末条、按 `last_seq` 折扣）；C-05 回执八键（`subagent-structured-receipt/specs/…`）；`core/groups.ts:188-201`；`core/notify.ts:35-44`。
- **两个必须知道的实况**（详见 §7-F2/F4）：`member.status` **只会是 `running` 或 `idle`**（roster 只列活条目，成员收尾即离开注册表），第三个值 `ended` 来自「行消失 + 索引/回执」，不是 `member.status`；回执的 `status` 实际词表是 `ok/invalid_args/denied_by_approval/denied_by_fence/io_failed/depth_exceeded/activation_limit/name_taken`（`components.py:227-236`），**不是** design 里写的 `completed/blocked/needs_decision/failed/cancelled`。

### 6.3 `TEAM_BUDGET_EXCEEDED` 走失败态

- **约束了什么**：这个原因必须显示为**失败**（红色 tone + 「团队预算超限」），并且**不得**落到「已完成」。它同时要求在壳里复用既有 `STOP_LABEL` 文案（`core/groups.ts:195` 已有这一条），**不新造状态词**、不新造错误码。
- **为什么这么定**：熔断是「跑完了但没做成」。宿主侧已经把这条映射成失败语义：子会话以 `TEAM_BUDGET_EXCEEDED` 收尾，父拿到的回执是 `status="io_failed"` + `stop_reason="TEAM_BUDGET_EXCEEDED"` + `failure_code="TEAM_BUDGET_EXCEEDED"`（`tools/subagent.py:561-571`，注释写明「复用既有 `io_failed`，不新造状态词」）。壳如果只看 `status` 就会显示通用失败，如果只看未知回落就会显示「已完成」——两者都错，所以必须按 `stop_reason` 出文案、按失败族出 tone。
- **出处**：`proposal.md`「What Changes」4 / A4；`design.md` §4.2-3；`specs/web-shell/spec.md` Scenario「熔断成员显示失败态」；`tasks.md` 2.3；UAT U4；`tools/subagent.py:561-571`；`components.py:227-236`；`core/groups.ts:188-196`；`core/notify.ts:43`。
- **给原型的硬判据**：看到 `stop_reason=TEAM_BUDGET_EXCEEDED` 时，卡片上**不得出现「已完成」这四个字**，必须是「团队预算超限」且视觉属于失败族。

### 6.4 停止复用 `POST /cancel`

- **约束了什么**：人的「停止」只能打既有的 `POST /sessions/{id}/cancel`，命中活子会话时 202、子日志按 `ABORTED` 收尾；**MUST NOT** 调模型的 `interrupt_agent`，**MUST NOT** 新增停止端点（如 `POST …/team/{name}/stop`）；根会话那条路径的响应与帧序列**逐字段不变**。
- **为什么这么定**：宿主已经有子会话取消通道（C-02 把 `child_cancel` 句柄交给宿主，`session/host.py:542`、`cli/host.py:900-915`），停止只是「多一个调用点」，不是新机制；`interrupt_agent` 是模型工具，人不可直达；新端点等于多一套错误码与协议面。
- **出处**：`proposal.md`「What Changes」6 / F2 / A7；`design.md` §2.3 / §6 F2 / §4.4；`specs/host-api/spec.md`「Requirement: 运行中子会话可被取消」两个 Scenario；`specs/web-shell/spec.md`「成员会话的打开与停止」；C-02 `subagent-live-control/proposal.md`（202/200/404 三态）；`cli/host.py:900-915`；`session/host.py:542`。
- **审出来的偏差**：基线里**已经**实现了子会话取消分支（见 §7-F1），所以 `tasks.md` 1.4 与 design §2.3 的「扩解析顺序」在 `7df16aa` 上已经是既成事实——这条应缩成「补判据/复核」，而不是再实现一遍。

### 6.5 不加第 11 键

- **约束了什么**：`/team` 每行的键集**恰好**是十键 + `member`；`member` 恰好六键；`GET /sessions` 与 `GET /sessions/{id}` 的十键逐项不变；名字、preset 一律不得提到行顶层（也不得用顶层 `names` 映射替代）。
- **为什么这么定**：C-06 的 F1 已经裁过「名字只放成员条目 + `roster_of` 投影，不进 `view()`、不进任何响应」，理由是读面键集被 C-02/C-03 的冻结面判据和 UAT 证据钉住——动键集就作废那些已 PASS 的证据，并让旧壳的键集断言变红。Team 身份是加法，加法只能加在新端点的子对象里。
- **出处**：C-06 `design.md` §6 F1（含「另择的代价」）；C-06 `tasks.md` 0.1（读面十键）；C-11 `proposal.md`「术语·十键条目」（「本 change 一个字不加」）/「What Changes」1 / A1；`design.md` §2.1 / §6 F1 / 变异种子①「把 `name` 直接塞进十键条目（变 11 键）→ H1 红」；`specs/host-api/spec.md` Scenario「一行就是十键加成员身份」；主规格 `host-api/spec.md:189`、`:305-308`。
- **给原型的推论**：面板行有名字，但**名字不是第 11 个键**——它是 `member.name`。原型的数据 fixture 必须保持这个层级，别把 `name` 平铺到行上（否则会误导实现者写出 11 键端点）。

## 7. 审范围发现（按严重度）

| # | 发现 | 证据 | 建议 |
| --- | --- | --- | --- |
| **F1** | `tasks.md` 1.4 / `design.md` §2.3 / H3「把 cancel 解析顺序扩到子会话」**已是基线事实** | `cli/host.py:900-915` 已先查 `state.sessions`、再 `cancel_child`、再按索引判子会话返回 200；`session/host.py:542` 已有 `cancel_child`；C-02 已合入 exp | 1.4 缩为「补/复核判据」，或直接删除；否则会与 C-02 的 A1–A4 重复做工，且 proposal 的「Why 3：取消只认根会话」是**过期陈述**，需改口 |
| **F2** | **三级派生的第 2/3 级与 C-08 熔断互相打架**：回执 `status="io_failed"` + `stop_reason="TEAM_BUDGET_EXCEEDED"`；若严格按「回执 status 优先于 stop_reason」，卡片永远显示不出「团队预算超限」 | `tools/subagent.py:561-571`；`components.py:227-236`；`design.md` §4.2；`specs/web-shell` Scenario「熔断成员显示失败态」 | 人裁：把「原因文案」与「状态 tone」拆开——tone 由 `status` 族定，**原因文本以 `stop_reason` 优先**；或在规格里把 `TEAM_BUDGET_EXCEEDED` 写成 `status` 优先级的显式例外 |
| **F3** | **结束成员不在 `/team`**：`roster_of` 只投影活条目；而卡片终态要求读回执。`design.md` §4.1 的字段表又把「名字、preset」的唯一来源写成 `/team` 的 `member`、缺失时「不渲染该行」——两句合起来会让已结束的卡无处取名字。**且 web-shell delta 的 Scenario「停止后行收敛」要求该行「变 `ended`」而不是消失**，所以「结束即消失」与规格直接冲突 | `session/host.py:382-400`；`design.md` §4.1 vs §4.2；`specs/web-shell`「每张卡对应一个成员或委派会话」+ Scenario「停止后行收敛」 | 人裁卡片的行集与名字来源：① 板面 = roster ∪ 父日志回执（需给 end 卡定名字来源：回执无名字，只能取 `/sessions` 的 `title` 或保留最后一次 roster 快照），或 ② 明确改成「结束即从板面消失」并同步改 Scenario。当前规格两头都沾 |
| **F4** | design 写的回执 `status` 词表（`completed`/`blocked`/`needs_decision`/`failed`/`cancelled`）**在代码里不存在** | `components.py:227-236` 的真实八值；`tools/subagent.py:460-476` 原样透传 `outcome.status` | 规格改成代码真值（八值），并在 §4.2 写明每一值落哪个 tone；否则实现者会照着写出一套永远不匹配的分支 |
| **F5** | **面板挂载点未钉**：design 只列「`TeamPanel.tsx` 新增 + `SessionHeader.tsx` 加标识」，没说面板从哪弹、占哪块 | `design.md` §2.4 落点表；`shell/src` 无 `TeamPanel` | 建议按 §8 的「会话头胶囊 + 锚定浮层」落（只新增 TeamPanel + 改 SessionHeader，严格不越出落点表）；若选右栏第 5 页签，要把 `RightRail.tsx` 写进落点表 |
| **F6** | **`stopLabelOf` 是共享函数**：轮尾（`endLabelOf`）也用它；若在它里面把未知改成「未识别结束原因」，会**改掉既有轮尾文案**，把本 change 的范围溢出到既有面 | `core/groups.ts:198-206`；`proposal.md` 证据表（把这条列为壳侧待修） | 只在新增的 `core/team.ts` 的 `cardStateOf()` 里做「未识别」，不动 `stopLabelOf`；若确要改轮尾，另立条目并补既有判据 |
| **F7** | **「未启用团队」与「还没成员」不可区分**：`/team` 对两者都回 200 空 `members`（design §2.1），壳拿不到「这个 Lead 有没有开 Team」 | `design.md` §2.1、§4.3 | 接受一个文案（「还没有成员」）并写进规格；否则要加字段（=协议面扩张，不建议） |
| **F8** | **加载态与 `/team` 非 404 错误未定义**：design 只写了空 roster 与 404 回退 | `design.md` §4.3；`tasks.md` 3.1/3.2 无对应判据 | 补两条 Scenario（首帧加载、请求失败保留旧行），或明确「由壳既有约定兜底」 |
| **F9** | **主规格与已合入行为矛盾**：主规格写「子代理会话 MUST NOT 出现在左栏」，但 exp 上侧栏已按 `parent_session_id` 一层嵌套渲染子会话（C-04 已合入、未归档） | `openspec/specs/web-shell/spec.md:580` vs `SessionSidebar.tsx:790-813`；C-04 proposal「壳：① 侧栏…嵌套」 | C-11 归档 sync 时必然会撞到这条；先决定「侧栏到底列不列子会话」，再决定成员是否会在侧栏与面板重复出现 |
| **F10** | 壳的 `SessionEntry` 类型**只有九键**（缺 `parent_tool_call_id`），与 A1/A3 的「十键对齐」不一致 | `shell/src/runtime/types.ts:24-34` | 若壳真要对齐十键，类型与 `GET /sessions` 消费点要一起补；若不需要，A3 的措辞应改成「按 `session_id` 对齐」 |
| **F11** | 路线图与 proposal 的 roster 字段不一致：路线图 2.3 写「权限档位」，proposal 写「生效模型」；UAT U4 又写 idle 卡「仍可被消息唤醒」（消息是 C-07/Phase 4，本 change 明确不做消息输入） | `docs/agent-team/01-roadmap.md:138-145`；`proposal.md`「What Changes」3；`docs/verification/shell-agent-team-mvp-uat.md` U4 | 统一成 proposal 口径（生效模型、无消息输入），并改 U4 的措辞为「仍为 idle、可被后续消息唤醒（本 change 只观察）」 |
| **F12** | proposal 证据表把「名字不进读面」的出处写成 `02-architecture-and-boundaries.md:87`，但该行是**宿主**那一行；Web 壳在 `:76` / `:94` | `docs/agent-team/02-architecture-and-boundaries.md:76`、`:87`、`:94` | 改引用到 `:76`/`:94` + C-06 `design.md` §6 F1（低优先，不影响判据） |

**范围结论（一句话）**：规格的**边界**是干净的（加法端点 + 加法能力键 + 壳内投影，零协议破坏、零 durable 事件、完全可回滚），但**验收面**有三处没钉死——结束卡从哪来（F3）、`status` 与 `stop_reason` 谁优先（F2）、面板挂哪（F5）。这三条不裁，apply 阶段会出现「实现者自己选一种」的分叉，正好违反本仓库「不许默默选一种读法」的规矩。另有 F1 这条**已经做完的活**应剔出范围。

## 8. 给「生成 UI 原型」那个会话的执行清单

### 8.1 先决假设（照做，不要自行改）

1. 三栏骨架不变：左栏 240px（可拖）、主区自适应、右栏 320px（可折叠）；深色为默认主题。
2. **推荐挂载**：会话头 Team 胶囊 → 下方 360px 锚定浮层。理由：design 的落点表只列了 `SessionHeader.tsx` 与新增 `TeamPanel.tsx`，这个挂法严格不越界。**备选**（右栏第 5 页签「团队」）需要改 `RightRail.tsx`，属范围扩张，原型可做成 A/B 两版供人挑。
3. 面板内两段：上「成员」（面 3 的行），下「轻任务板」（面 4 的卡）。UAT 期望「两行 + 两卡」。
4. 所有时钟/计时器只用于展示相对时间，**不得**用 `setInterval` 轮询 roster。

### 8.2 可直接复用的设计令牌与度量

| 用途 | 值 | 出处 |
| --- | --- | --- |
| 行高 | 28px（最小高 28、`padding: 0 6px`、圆角 8px） | `shell.css:419-430` |
| 子级缩进/字号 | `padding-left: 22px`、12px | `shell.css:453-458` |
| hover / selected 底 | `--interactive-hover` / `--ghost-active-fill` | `shell.css:439-451` |
| 运行中 | 字 `#8fb6ff`、底 `rgba(91,141,239,.12)`、点 2s 脉冲 | `shell.css:898-915` |
| 空闲 | `--label-tertiary`、底 `rgba(255,255,255,.05)` | `shell.css:893-896` |
| 已结束 | `--label-caption`、底 `rgba(255,255,255,.04)` | `shell.css:908-911` |
| 等待/琥珀 | `rgb(var(--warn))`、底 `rgba(245,158,11,.1)` | `shell.css:903-906` |
| 失败/红胶囊 | `#f39a9a`、底 `rgba(242,90,90,.1)` | `shell.css:1848-1851` |
| 弱文本 | `--fg-muted`；标题 13px、次要 11px | `index.css:56`；`shell.css:872-891` |
| 浮层 | `--surface-raised` + `--line-strong` + `shadow-float` + `z-popover` | `SubagentDirectory.tsx:30` |
| 相对时间 | `relativeTime()`：刚刚 / N 分钟前 / N 小时前 / N 天前 | `core/time.ts:10-20` |
| 用时 | `formatElapsed()` | `core/elapsed.ts`（`core/groups.ts:177` 已在用） |

### 8.3 建议的 `data-testid` 命名（与现有 `session-*` / `subagent-*` 风格一致）

`team-panel-toggle`、`team-panel`、`team-count`、`team-roster`、`team-row-<session_id>`、`team-row-name`、`team-row-preset`、`team-row-status`、`team-row-activity`、`team-stop-<session_id>`、`team-board`、`team-card-<session_id>`、`team-card-state`、`team-card-reason`、`team-card-meta`、`team-empty`、`team-loading`、`team-error`、`team-retry`、`team-limit`。

### 8.4 数据 fixture（形状就是端点形状：十键 + `member`）

```json
{
  "max_members": 8,
  "members": [
    {
      "session_id": "3f9c1a7e-5b2d-4c81-9a44-0d6b2e7f1c30",
      "title": "读 AGENTS.md 首段并汇报约束",
      "status": "running",
      "workspace": "/tmp/shell-team-uat/ws",
      "created_at": "2026-12-21T14:02:11+08:00",
      "last_seq": 42,
      "turns": 2,
      "parent_session_id": "b7d0e2f4-1c3a-4f58-8e21-7a6d9c0b2e11",
      "depth": 1,
      "parent_tool_call_id": "call_01HZX3K4Q7",
      "member": {
        "name": "scout",
        "session_id": "3f9c1a7e-5b2d-4c81-9a44-0d6b2e7f1c30",
        "status": "running",
        "preset": "explorer",
        "last_seq": 42,
        "started_at": "2026-12-21T14:02:11+08:00"
      }
    },
    {
      "session_id": "9a1d4c02-77e5-4b3f-8d10-2c5e6f8a9b47",
      "title": "整理变更清单",
      "status": "idle",
      "workspace": "/tmp/shell-team-uat/ws",
      "created_at": "2026-12-21T14:05:40+08:00",
      "last_seq": 18,
      "turns": 1,
      "parent_session_id": "b7d0e2f4-1c3a-4f58-8e21-7a6d9c0b2e11",
      "depth": 1,
      "parent_tool_call_id": "call_01HZX9B2M4",
      "member": {
        "name": "scribe",
        "session_id": "9a1d4c02-77e5-4b3f-8d10-2c5e6f8a9b47",
        "status": "idle",
        "preset": null,
        "last_seq": 18,
        "started_at": "2026-12-21T14:05:40+08:00"
      }
    }
  ]
}
```

**结束卡（不来自 `/team`，来自父日志的 `tool/result.subagent`，八键原样）**——原型要做到「看起来是第三张卡」但数据源不同：

```json
{
  "receipt": 1,
  "child_session_id": "c4e70b91-2f6d-4a83-b512-9e0f1d3c8a25",
  "status": "io_failed",
  "stop_reason": "TEAM_BUDGET_EXCEEDED",
  "turns": 3,
  "steps": 9,
  "duration_ms": 184000,
  "failure_code": "TEAM_BUDGET_EXCEEDED"
}
```

对应卡面：「aurora · 团队预算超限 · 3 轮 · 9 步 · 3 分 4 秒」，红色 tone，**页面上不能出现「已完成」**。

### 8.5 原型必须能演示的 8 个状态（缺一不可）

1. 旧宿主：无 Team 胶囊、无面板（与改动前同构）。
2. 有 Team、roster 空：`Team 0/8` + 面板一行「还没有成员」。
3. 两成员：一 `running`、一 `idle`；行与卡都出现。
4. 停止中的瞬间：按钮 busy、行仍 `running`。
5. 成员被停：行变「已结束」、无 `running` 残留。
6. 预算熔断卡：红色 + 「团队预算超限」。
7. 未知 `stop_reason`：琥珀 + 「未识别结束原因」。
8. `/team` 请求失败：面板内红字 + 重试，旧行保留。

### 8.6 原型不许做的事（对应硬判据）

- 不出现第 11 个键：`name` 只在 `member` 里，行顶层没有 `name`/`preset`/`display_name`。
- 不出现「新建任务 / 认领 / 重开 / 编辑」任何入口。
- 不给成员消息输入框；打开成员时 composer 灰显且写明「子代理会话（只读查看）」。
- 不出现轮询/自动刷新的可视证据（如倒计时、进度条）。
- 不出现「团队成员上限」设置项。
- 停止只以一个动作表达（单按钮），不出现「取消本轮」与「停止成员」两个并列语义。

## 9. 出处索引（按本文件出现顺序）

| 主题 | 位置 |
| --- | --- |
| change 五个文件 | `openspec/changes/shell-agent-team-mvp/{proposal,design,tasks}.md`、`specs/{host-api,web-shell}/spec.md` @ `7df16aa` |
| UAT 场次骨架 | `docs/verification/shell-agent-team-mvp-uat.md` |
| 十键读面 | `openspec/specs/host-api/spec.md:189`、`:291`、`:305-308` |
| capabilities 五键 | `openspec/specs/host-api/spec.md:322`、`:687-690`；`src/mini_harness/cli/host.py:348-360` |
| 路由清单（无 `/team`） | `src/mini_harness/cli/host.py:400-430` |
| 子会话取消（已实现） | `src/mini_harness/cli/host.py:900-915`；`src/mini_harness/session/host.py:542` |
| `MemberView` 六字段 | `src/mini_harness/session/host.py:368-380` |
| roster 只投影活条目 | `src/mini_harness/session/host.py:382-400` |
| 成员状态派生 | `src/mini_harness/session/host.py:348-365` |
| 回执八键 | `src/mini_harness/tools/subagent.py:460-476`；`openspec/changes/subagent-structured-receipt/specs/…` |
| 取消不带回执 | `src/mini_harness/tools/subagent.py:479-487` |
| 熔断映射 `io_failed` | `src/mini_harness/tools/subagent.py:561-571` |
| 回执 status 真实词表 | `src/mini_harness/components.py:227-236` |
| 上限 8 | `src/mini_harness/session/delegation.py:15-20`；`src/mini_harness/tools/team_messaging.py:228-232` |
| 既有 `STOP_LABEL` | `shell/src/core/groups.ts:188-201` |
| 通知文案词表 | `shell/src/core/notify.ts:35-44` |
| 子代理目录（浮层范式） | `shell/src/components/SubagentDirectory.tsx:17-47` |
| 会话头 | `shell/src/components/SessionHeader.tsx:19-97` |
| 侧栏子会话行（C-04 已合入） | `shell/src/components/SessionSidebar.tsx:790-813` |
| 只读 composer / 停止按钮 | `shell/src/components/Composer.tsx:141-143`、`:657`、`:779-804` |
| 子会话直播 vs 回放 | `shell/src/stores/app.ts:345-358`、`:1141-1145` |
| 壳类型（九键） | `shell/src/runtime/types.ts:7-34` |
| 行/状态/胶囊视觉 | `shell/src/shell.css:419-469`、`:747-755`、`:872-915`、`:1824-1851` |
| 时间格式 | `shell/src/core/time.ts:10-20` |
| 主规格冲突 | `openspec/specs/web-shell/spec.md:580` |
| 路线图 C-11 | `docs/agent-team/01-roadmap.md:57`、`:138-145`；`docs/agent-team/README.md:27-28`、`:45-62` |
| 分层边界 | `docs/agent-team/02-architecture-and-boundaries.md:76`、`:94` |
| 十键条目来源 | `openspec/changes/team-member-surface/tasks.md:0.1`、`design.md` §6 F1 |
| C-02 取消三态 | `openspec/changes/subagent-live-control/proposal.md`「What Changes 2/4」 |
