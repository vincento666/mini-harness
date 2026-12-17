# Agent Team · Phase 0 评审包（2026-12-18）

**基线**：`main@dd45448`（核实：`git rev-parse HEAD` = `main` = `origin/main` = `dd45448`；工作区仅 `.attachments/` 未跟踪）。
**范围**：只写方案与 OpenSpec，不含产品代码。**本文件不改变仓库行为。**
**输入**：Agent Team 路线文档三份（README / 01-roadmap / 02-architecture-and-boundaries / 03-decisions-and-risks，草案 v0.1）——它们未入库，本文把它们锚成可评审的仓内条目。

---

## 0. 结论先行

1. **四份文档的建议值成立，已按默认值落稿**：ADR-0068（共享底座 + 双策略面）、ADR-0069（团队消息载体）、ADR-0070（任务账本门控）、`subagent-live-registration` proposal。**D1/D2/D4/D5/D6/D8/D9/D10 仍待用户确认**；D3/D7 属「讨论已收敛」，按建议执行。
2. **一处结构性缺口必须记在账上**：DSH 的运行中子会话可发现性靠**父日志里的 durable 事实**（`subagent/catalog`）实现，mini 若照做就是新增 durable 事件、`protocol` +1。本 Phase 0 按「Phase 1–2 不新增 durable 事件」取进程内登记，代价是**宿主重启后看不见那次运行中的子会话**。要不要为它付协议，属 L3（§3 R-1）。
3. **文档里的三处事实与代码不符**（`SessionHandle` 不存在、"子会话不占 `MAX_SESSIONS`"已是现状、`SubagentPolicy` 具体实现不在 `components.py`），已列清单（§4）。这三处不影响结论，但会误导实现者找文件。
4. **DSH 一手对齐复核还没做**：proposal 的 §DSH 对齐 来自一手 README（commit `fcc0ad46`）的转述，逐条复核（`<change-id>-dsh-review.md`）是 apply 前的阻塞项，已写进 proposal。

---

## 1. 交付物索引

| 交付物 | 路径 | 状态 |
| --- | --- | --- |
| ADR 草案：共享委派底座与双策略面（D1/D3） | `docs/adr/0068-shared-delegation-base-two-policy-surfaces.md` | proposed |
| ADR 草案：团队消息载体与投递语义（D9） | `docs/adr/0069-team-message-carrier-and-delivery-semantics.md` | proposed |
| ADR 草案：任务账本触发门控（D5，只写门不选型） | `docs/adr/0070-task-ledger-trigger-gate.md` | proposed |
| Phase 1.1 proposal | `openspec/changes/subagent-live-registration/proposal.md` | 草案 |
| Phase 1.1 design（提纲） | `openspec/changes/subagent-live-registration/design.md` | 提纲 |
| Phase 1.1 tasks（草案） | `openspec/changes/subagent-live-registration/tasks.md` | 未开工 |
| Phase 1.1 验证契约 | `openspec/changes/subagent-live-registration/verification-contract.md` | 待人审 |
| Phase 1.1 规格 delta | `openspec/changes/subagent-live-registration/specs/host-api/spec.md` | 草案 |
| Phase 1.1 UAT 场次骨架 | `docs/verification/subagent-live-registration-uat.md` | 未跑 |

---

## 2. D1–D10 拍板表

「默认」= 按路线文档的建议值落稿，不代表已拍板。**推翻任何一条都要改对应稿件**，见最后一列。

| 编号 | 决策点 | 默认（按建议） | 标记 | 已落成于 | 推翻要改 |
| --- | --- | --- | --- | --- | --- |
| **D1** | 是否重开 gap-decisions 里 deferred 的「多 agent 编排 / 任务板 / 团队预设」 | 重开，但限最小对齐集：运行中登记、独立只读活流、结构化回执、Team 策略实验；账本与产品化按阶段门推进 | 待用户确认 | ADR-0068、proposal | 撤回 proposal；ADR-0068 标 `superseded` |
| **D2** | 子代理/成员权限：能否问人、父/Lead 能否代答、团队写入怎么给 | 不开代答通道；成员审批仍 `UNAVAILABLE`；写入只由部署 `--allow-auto-approval` + `workspace-write` + 写工具 preset + 写作用域租约；「审批呈到根 UI 由真人批」留 Phase 4 opt-in | 待用户确认 | 仅约束（无本阶段稿件） | 需改 Phase 2 proposal 的权限章 |
| **D3** | 单运行时共享底座，还是两套 | 共享 `AgentSession` / 日志 / 装配；普通 subagent 保持同步 one-shot；Team 是同一底座的 opt-in 策略（默认关）；禁 `TeamSession` / `TeamLoop` | 按建议 | ADR-0068 | ADR-0068 重写；proposal 的回调缝作废 |
| **D4** | 子代理/成员模型分层 | 仅 `[team.presets.*]` 静态 model 白名单，默认关；工具 schema 不收 `model`/`tier`/`auto`；无选择函数、无 fallback、无自动升降级；`model/request` 是每调用真相 | 待用户确认 | 仅约束（Phase 3） | 需改 Phase 3 proposal 与 ADR-0065 的引用 |
| **D5** | 任务板真相源 A/B/C | Phase 2 用 B（会话树只读派生）；只有触发条件成立才另立 ADR 在 A（`protocol` +1）与 C（旁路账本，默认不推荐）间选型 | 待用户确认 | ADR-0070（只写门与判据） | ADR-0070 重写并立即选型 |
| **D6** | worktree / 文件隔离 | 默认不做；首版用写作用域租约/单写者；真实同文件并发写成瓶颈后 Phase 4 opt-in | 待用户确认 | 仅约束（Phase 4） | 需新增 worktree ADR 并改 Phase 2 装配 |
| **D7** | plan 模式与团队工具 / 计划审批 | `team_*` 与 `subagent` 一样被 `DENIED_BY_PLAN`；计划审批只走真人；不复制「Lead 自动批计划」 | 按建议 | 仅约束（Phase 2 落地） | 需改 ADR-0041 的拦截表说明与 Phase 2 判据 |
| **D8** | 是否豁免 E1 基线 + 真实多子任务场景门槛 | 不豁免；Phase 1 先补基线测试，Phase 2 必须有真实多子任务场景与 E1 读数 | 待用户确认 | proposal 的判据与 `tasks.md` 收尾四项 | 撤回 tasks 的 4.1/4.2 判据 |
| **D9** | 团队成员消息写在哪个事件、队列是否跨重启 | 入站消息写接收方日志的既有 `user/message` + `source.kind="agent"` / `from_session_id`；步/轮边界投递；不新增 durable 事件；队列 v1 仅进程内并在 UI 明示 | 待用户确认 | ADR-0069 | ADR-0069 重写，可能改 `protocol` 2 |
| **D10** | 验证器如何在不写工作区的前提下跑测试 | 独立 verifier 会话 + 无写工具；测试走受控 check-runner 缝（白名单命令）或经证明不可改产物的独立沙箱；门在代码层判 | 待用户确认 | 仅约束（Phase 3） | 需改 Phase 3 proposal 的 D10 章 |

**与既有 ADR 的关系**：0068 扩展 0036/0037（不改其默认值）；0069 依赖 0060（不新增 durable 事件）与 0067（`turn/start` 是权限真相）；0070 依赖 0042（`todo` 轮作用域、`goal` 单目标）与 0060。三条草案都标 `status: proposed`，被重新审视时按 ADR-FORMAT 加 `Status` 并另开新份。

---

## 3. 待裁决风险（发现必须越界时停在这里，不直接做）

### R-1 重启后的可发现性要不要 `protocol +1`（L3）

- **一手事实**：DSH 在本地子级创建成功后向**父 Session** 追加 `subagent/catalog` durable 事实，目录"仅在创建时记录一次成员关系，不携带执行状态"，因此"已完成的本地工作流子级仍可被发现、打开或继续"（`packages/subagent/subagent/README.zh.md` @ `fcc0ad46`）。
- **mini 现状**：成员关系只存在于子日志的 `session/start`（`parent_session_id` / `depth`），父日志里没有对应事实；重启靠 `_scan_session_index` 扫盘，且只收**尾部闭合**的日志（`src/mini_harness/session/host.py:161-177`）。
- **后果**：宿主在子会话运行期间被硬杀 → 该子日志尾部不闭合 → 重启后既不在 `index` 也不在内存 → 该会话**完全不可见**。本 Phase 0 接受这个代价（不加事件）。
- **要付的价**：照 DSH 写父日志 → 新增 durable 事件类型 → `protocol` +1 + 新 ADR + 壳 fail-loud。**这是硬边界，故列为待裁决而非顺手做。**

### R-2 宿主退出是否补 `drainDescendants` 等价物（L3）

- **一手事实**：DSH 要求"宿主必须在释放根句柄前等待 `drainDescendants([root])`，以停止所有成员并等待正在启动的工作"。
- **mini 现状**：`subagent` 在父轮内 `asyncio.shield` 等待，父轮结束即子会话结束；但宿主进程被 SIGKILL / Ctrl-C 时没有任何 drain，子会话随进程消失、日志不闭合。
- **后果**：1.1 的「无孤儿」只能限定在「父轮取消 / 子收尾 / 干净退出」三条路径；进程级强杀不在判据内。补 drain 会改 host 退出路径（`cli/host.py` 的终止流程），超出本 change 的边界。

### R-3 子会话是否装 `SessionStream`（L2，属 1.2，但决定 1.1 形状）

- **事实**：子 `SessionEnv` 现在不传 `stream`（`src/mini_harness/tools/subagent.py:227-234`），因此子会话**不产生** ephemeral delta / `assistant/chunk`；`attach_durable`（把 chunk 写进日志）只在宿主句柄上挂（`src/mini_harness/session/host.py:653-655`）。
- **分叉**：1.2 的"直播"若只播 durable，则 1.1 的登记表就是最终形状；若要播 ephemeral，必须给子 env 装 `SessionStream`，而装了就必然改变子日志内容与 `seq`（chunk 落盘）——那不是"新增事件类型"，但会改变既有会话的可观察日志。
- **建议**：1.2 只播 durable，不装 stream；若人裁要 ephemeral，1.2 单独立项并重估 1.1 的条目字段。

### R-4 旧壳中间态（L2）

1.1 合入后，旧壳 `SubagentDirectory` 会列出 `running` 子会话，点开走 `GET /sessions/{id}/events` 得到 `404 SESSION_NOT_FOUND`（`src/mini_harness/cli/host.py:881-883` 只认活根句柄）。两条路：接受降级（推荐，1.2 一起做），或把「目录只列 `ended`」并进 1.1（+1 壳判据）。见 design §7 F5。

### R-5 宿主级子会话总配额（L2）

当前上界是 4 根 × 8 活子 = 32，**不可达**（第 5 个根进不来），所以本 change 不加常量——加了也是测不出来的 dud 条件。若 Phase 2 把 `maxMembers` 抬到 16，乘积变 64，届时要单独立项。

---

## 4. `main@dd45448` 代码与文档描述的偏差清单

| # | 文档说法 | 代码实况 | 证据 | 影响 / 处置 |
| --- | --- | --- | --- | --- |
| 1 | 复用 `SessionHandle`（01 §1.1、02 §1/§11、03 D3） | **没有 `SessionHandle` 类型**；会话句柄叫 `HostSession` | `src/mini_harness/session/host.py:530` | 按 `HostSession` 读；文档改名留给人裁，本文不改 |
| 2 | 「子会话**收尾才**登记」 | 属实，且是唯一路径 | `src/mini_harness/tools/subagent.py:252-258`（`finally` 才回调）、`src/mini_harness/session/host.py:194`（写 `status=ended`）、`src/mini_harness/cli/host.py:609` 注释「子会话只登记在索引里」 | 1.1 的主目标；同时改两处主规格（见 #4） |
| 3 | 「根 `MAX_SESSIONS=4` 不被子会话消耗」写成**待补目标**（01 §1.1） | **现状已成立**，不是缺口：上限只数 `state.sessions`，子会话从未进过该表 | `src/mini_harness/session/host.py:64`、`625-633`（`active_session_count` 只遍历 `state.sessions`） | 真正缺的是「运行中可见」；1.1 的配额判据是**守住现状**，不是修 bug |
| 4 | 主规格允许「子会话运行中可见」 | **主规格把收尾才登记写死了**：`host-api` 与 `subagent-delegation` 各一处 | `openspec/specs/host-api/spec.md:156`（"在收尾时出现"）、`openspec/specs/subagent-delegation/spec.md:77-84`（Host 视图带父子字段） | delta 已改 `host-api` 那一条；`subagent-delegation` 那条不含时序，无需改 |
| 5 | 「每父 8」 | 属实，是**并发活跃**数（`spawn` +1 / `finally` −1），不是累计数；深度 1 | `src/mini_harness/session/delegation.py:14-16`、`src/mini_harness/tools/subagent.py:178-186`、`236`、`253` | 无偏差；注意 `ACTIVATION_LIMIT_REACHED` 在并发上限 8 下只有预置计数能触发（ADR-0036 已记） |
| 6 | `SubagentPolicy` 在 `components.py`（02 §4「组件」行） | **协议与空实现在 `components.py`，具体实现 `DefaultSubagentPolicy` 在 `tools/subagent.py`** | `src/mini_harness/components.py:242`、`260`、`404`、`439`；`src/mini_harness/tools/subagent.py:68` | 找文件会走错；Team 策略扩展点应看 `tools/subagent.py` |
| 7 | 子会话的只读活流可「复用现有 `/sessions/{id}/events`」（01 §1.2） | 该端点只认 `state.sessions`，对未登记的 id 直接 404；只有 `/history/events` 走 index | `src/mini_harness/cli/host.py:879-883`、`841-847` | 1.2 不能"复用现成端点"了事，取决于 1.1 的登记形状（design §7 F2） |
| 8 | 子会话有「直播」（01 §1.2） | 子 `SessionEnv` **不传 `stream`**，所以子会话当前没有 ephemeral delta / `assistant/chunk` | `src/mini_harness/tools/subagent.py:227-234`；对照宿主 `src/mini_harness/session/host.py:653-655` | 见 §3 R-3 |
| 9 | 宿主重启后「幽灵运行中」是风险（02 §4） | 结构上**不会**：扫盘只收尾部闭合的日志，未闭合的子日志直接不索引 | `src/mini_harness/session/host.py:161-177` | 风险方向应改写为「重启后**查不到**那次子会话」，已写进 §3 R-1 |
| 10 | 父子字段来源 | 一个字段两处来源：索引/登记用 `settings.parent_session_id` / `settings.depth`，活句柄用 `settings` 同源 | `src/mini_harness/session/host.py:585-600`、`203-213` | 1.1 的活登记沿用 `settings`，避免第三种口径 |
| 11 | 子日志位置 | 与父**同目录**（`parent.log.path.parent`），文件名 `session_id.jsonl` | `src/mini_harness/tools/subagent.py:222`、`src/mini_harness/events/writer.py:49-52` | 重启扫描会把已收尾子日志一并索引；无需新目录 |
| 12 | `verifier.py` 是 E2 评测侧组件、未进 `SessionComponents` | 属实 | `src/mini_harness/verifier.py` 存在；`SessionComponents` 字段见 `src/mini_harness/components.py:398-410` | 无偏差；Phase 3 另建产品门 |
| 13 | 「当前最新 ADR-0067」 | 属实 | `docs/adr/` 最大编号 `0067-permission-as-turn-fact.md` | 本轮新增 0068–0070 |
| 14 | Phase 0 要求「明确写入 gap-decisions 的 deferred 重开范围」（01 §4 Phase 0） | **未做**：`docs/analysis-harness-gap-decisions-2026-12-01.html` 的 deferred 条目未逐条映射 | — | 列为 Phase 0 剩余项，见 §5 |

---

## 5. 未覆盖 / 下一步

**本 Phase 0 没做（不假装做了）**

1. **gap-decisions 的 deferred 重开范围映射**（偏差 #14）：需要在 `docs/analysis-harness-gap-decisions-2026-12-01.html` 里逐条标「保持 deferred / 重开 / 重开的最小范围」。这是 D1 拍板的支撑材料。
2. **DSH 一手对齐复核**（`subagent-live-registration-dsh-review.md`）：本 proposal 引用的一手 README 段落是转述，需按 `docs/process/devops-loop.md` §0.4 的六项 + 十项逐条核对，结论只用 `aligned / simplified / deferred`。
3. 真实端点、UAT、变异、Learning Gate：属 apply 之后，`tasks.md` 已列。

**Phase 1 的入口条件（Proposal 已写，待人裁）**

- D1 拍板 + 确认「Phase 1 不动协议、不新增 durable 事件」；
- 对齐复核通过；
- 运行中子会话「不占根会话槽」的口径由 R-1/R-5 的结论钉住（当前按「守住现状」写）。
