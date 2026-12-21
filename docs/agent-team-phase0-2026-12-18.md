# Agent Team · Phase 0 评审包（2026-12-18）

**基线**：`change/turn-viewport-and-rate@c3cf1ce`（**0.1.5 线**）。实验分支 `exp/agent-team` 自该提交切出，**不从 `main`**；路线文档写作时的基线 `main@dd45448` 只作历史注明。核实方式：`git ls-remote --heads origin` 得 `c3cf1ce9a…`，`git rev-parse FETCH_HEAD` 一致。
**范围**：只写方案与 OpenSpec，不含产品代码。**本文件不改变仓库行为。**
**输入**：Agent Team 路线文档四份（README / 01-roadmap / 02-architecture-and-boundaries / 03-decisions-and-risks，草案 v0.1）——它们未入库，本文把它们锚成可评审的仓内条目。

---

## 0. 结论先行

1. **四份文档的建议值成立，已按默认值落稿**：ADR-0071（共享底座 + 双策略面）、ADR-0072（团队消息载体）、ADR-0073（任务账本门控）、`subagent-live-registration` proposal。**D1/D2/D4/D5/D6/D8/D9/D10 仍待用户确认**；D3/D7 属「讨论已收敛」，按建议执行。
2. **R-1 已裁（2026-12-18）**：运行中子会话取**进程内登记**，不新增 `subagent/catalog` durable 事实、`protocol` 保持 `1`。代价——宿主被硬杀重启后看不见那次运行中的子会话——已写进 ADR-0071 与 proposal 的 Known Cost；R-2/R-3/R-4 不是裁决项，留作 Phase 1.1 的实施说明。
3. **基线改成 0.1.5 线后，偏差清单重核过**：14 条里 **13 条在 `c3cf1ce` 上照样成立**（结构没变，只是行号整体后移）；**1 条已过期**——文档「当前最新 ADR-0067」在 0.1.5 线上不成立，该线已到 `0070`（`0068-desktop-distribution` / `0069-desktop-update-feed` / `0070-network-permission`），所以本轮草案编号从 0068 顺延改为 **0071–0073**。
4. **DSH 一手对齐复核还没做**：proposal 的 §DSH 对齐 来自一手 README（commit `fcc0ad46`）的转述，逐条复核（`<change-id>-dsh-review.md`）是 apply 前的阻塞项。

---

## 1. 交付物索引

| 交付物 | 路径 | 状态 |
| --- | --- | --- |
| ADR 草案：共享委派底座与双策略面（D1/D3） | `docs/adr/0071-shared-delegation-base-two-policy-surfaces.md` | proposed |
| ADR 草案：团队消息载体与投递语义（D9） | `docs/adr/0072-team-message-carrier-and-delivery-semantics.md` | proposed |
| ADR 草案：任务账本触发门控（D5，只写门不选型） | `docs/adr/0073-task-ledger-trigger-gate.md` | proposed |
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
| **D1** | 是否重开 gap-decisions 里 deferred 的「多 agent 编排 / 任务板 / 团队预设」 | 重开，但限最小对齐集：运行中登记、独立只读活流、结构化回执、Team 策略实验；账本与产品化按阶段门推进 | 待用户确认 | ADR-0071、proposal | 撤回 proposal；ADR-0071 标 `superseded` |
| **D2** | 子代理/成员权限：能否问人、父/Lead 能否代答、团队写入怎么给 | 不开代答通道；成员审批仍 `UNAVAILABLE`；写入只由部署 `--allow-auto-approval` + `workspace-write` + 写工具 preset + 写作用域租约；「审批呈到根 UI 由真人批」留 Phase 4 opt-in | 待用户确认 | 仅约束（无本阶段稿件） | 需改 Phase 2 proposal 的权限章 |
| **D3** | 单运行时共享底座，还是两套 | 共享 `AgentSession` / 日志 / 装配；普通 subagent 保持同步 one-shot；Team 是同一底座的 opt-in 策略（默认关）；禁 `TeamSession` / `TeamLoop` | 按建议 | ADR-0071 | ADR-0071 重写；proposal 的回调缝作废 |
| **D4** | 子代理/成员模型分层 | 仅 `[team.presets.*]` 静态 model 白名单，默认关；工具 schema 不收 `model`/`tier`/`auto`；无选择函数、无 fallback、无自动升降级；`model/request` 是每调用真相 | 待用户确认 | 仅约束（Phase 3） | 需改 Phase 3 proposal 与 ADR-0065 的引用 |
| **D5** | 任务板真相源 A/B/C | Phase 2 用 B（会话树只读派生）；只有触发条件成立才另立 ADR 在 A（`protocol` +1）与 C（旁路账本，默认不推荐）间选型 | 待用户确认 | ADR-0073（只写门与判据） | ADR-0073 重写并立即选型 |
| **D6** | worktree / 文件隔离 | 默认不做；首版用写作用域租约/单写者；真实同文件并发写成瓶颈后 Phase 4 opt-in | 待用户确认 | 仅约束（Phase 4） | 需新增 worktree ADR 并改 Phase 2 装配 |
| **D7** | plan 模式与团队工具 / 计划审批 | `team_*` 与 `subagent` 一样被 `DENIED_BY_PLAN`；计划审批只走真人；不复制「Lead 自动批计划」 | 按建议 | 仅约束（Phase 2 落地） | 需改 ADR-0041 的拦截表说明与 Phase 2 判据 |
| **D8** | 是否豁免 E1 基线 + 真实多子任务场景门槛 | 不豁免；Phase 1 先补基线测试，Phase 2 必须有真实多子任务场景与 E1 读数 | 待用户确认 | proposal 的判据与 `tasks.md` 收尾四项 | 撤回 tasks 的 4.1/4.2 判据 |
| **D9** | 团队成员消息写在哪个事件、队列是否跨重启 | 入站消息写接收方日志的既有 `user/message` + `source.kind="agent"` / `from_session_id`；步/轮边界投递；不新增 durable 事件；队列 v1 仅进程内并在 UI 明示 | 待用户确认 | ADR-0072 | ADR-0072 重写，可能改 `protocol` 2 |
| **D10** | 验证器如何在不写工作区的前提下跑测试 | 独立 verifier 会话 + 无写工具；测试走受控 check-runner 缝（白名单命令）或经证明不可改产物的独立沙箱；门在代码层判 | 待用户确认 | 仅约束（Phase 3） | 需改 Phase 3 proposal 的 D10 章 |

**与既有 ADR 的关系**：0071 扩展 0036/0037（不改其默认值）；0072 依赖 0060（不新增 durable 事件）与 0067（`turn/start` 是权限真相）；0073 依赖 0042（`todo` 轮作用域、`goal` 单目标）与 0060。三条草案都标 `status: proposed`，被重新审视时按 ADR-FORMAT 加 `Status` 并另开新份。

---

## 3. R-1 已裁 · 其余三条是实施说明

### R-1 运行中子会话的可发现性：取进程内登记（**已裁，L3，2026-12-18**）

- **裁定**：不新增 `subagent/catalog` 之类 durable 事实，不写父日志；运行中子会话只登记在宿主进程内存里，`protocol` 保持 `1`。
- **一手对照**：DSH 在"本地创建成功后……都会向父 Session 追加 `subagent/catalog` 事实"，因此"已完成的本地工作流子级仍可被发现、打开或继续"（`packages/subagent/subagent/README.zh.md` @ `fcc0ad46`）。mini 不照做——照做即新增 durable 事件类型，属破坏性升级。
- **代价（已写进 ADR-0071 与 proposal）**：宿主被硬杀时正在跑的子会话，其子日志尾部不闭合，重启后 `_scan_session_index` 不收它，因此**那次子会话在宿主里完全不可见**（既不在列表也不在详情），壳也不会出现"未知节点"。这不是 bug，是本裁定的已知边界。
- **再议触发条件**：出现「重启后必须继续或审计那次运行中的子会话」的真实需求，或 Team 成员需要跨重启存活时——届时另立 ADR、协议 +1、壳 fail-loud，不在 Phase 1 里顺手改。

### R-2 宿主退出没有 `drainDescendants` 等价物（实施说明，L2）

DSH 要求"宿主必须在释放根句柄前等待 `drainDescendants([root])`"。mini 的父轮在 `asyncio.shield` 里等子会话，但宿主进程被 SIGKILL / Ctrl-C 时没有任何 drain。**因此 Phase 1.1 的「无孤儿」只覆盖三条路径：父轮取消、子会话收尾、干净退出**；进程级强杀不在判据内。补 drain 会改 `cli/host.py` 的终止流程，超出本 change，写进 `tasks.md` 的说明与 design §3。

### R-3 子会话没有 `SessionStream`（实施说明，L2，属 1.2）

子 `SessionEnv` 不传 `stream`（`src/mini_harness/tools/subagent.py:229-236`），所以子会话当前不产生 ephemeral delta / `assistant/chunk`；`attach_durable`（chunk 落日志）只挂在宿主句柄上。**结论**：1.2 的"直播"只播 durable，不装 stream；装了会改变子日志内容与 `seq`，届时要重估 1.1 的条目字段。

### R-4 旧壳中间态（实施说明，L2）

1.1 合入后旧壳 `SubagentDirectory` 会列出 `running` 子会话（`shell/src/components/SubagentDirectory.tsx:12`），点开走 `GET /sessions/{id}/events` 得到 `404 SESSION_NOT_FOUND`（`src/mini_harness/cli/host.py:1027-1031` 只认活根句柄）。**结论**：1.1 不改壳，接受降级，1.2 一起做；若人裁要求无中间态，把「目录只列 `ended`」并进 1.1（+1 壳判据）。

### R-5 宿主级子会话总配额（L2）

上界是 4 根 × 8 活子 = 32，**不可达**（第 5 个根进不来），所以不加常量——加了也是测不出来的 dud 条件。若 Phase 2 把 `maxMembers` 抬到 16，乘积变 64，届时单独立项。

---

## 4. 代码与文档描述的偏差清单（两线对照）

**左列是路线文档的说法；两列实况分别是 `main@dd45448`（文档写作基线）与 `change/turn-viewport-and-rate@c3cf1ce`（0.1.5 线，本实验分支基线）。**

| # | 文档说法 | `main@dd45448` | 0.1.5 线 `c3cf1ce` | 影响 / 处置 |
| --- | --- | --- | --- | --- |
| 1 | 复用 `SessionHandle` | **无此类型**，句柄是 `HostSession`（`session/host.py:530`） | **仍无**（`src/` 全域 grep 无 `SessionHandle`），`HostSession` 在 `:589` | 按 `HostSession` 读；文档改名留给人裁 |
| 2 | 「子会话**收尾才**登记」 | 属实：`tools/subagent.py:252-258` 的 `finally` 才回调，`session/host.py:194` 写 `status=ended` | **仍属实**：`finally` 在 `subagent.py:254-260`，`register_child_session` 在 `host.py:253`，`on_child_finished` 挂在 `host.py:731` | 1.1 主目标 |
| 3 | 「根 `MAX_SESSIONS=4` 不被子会话消耗」写成待补目标 | **已成立**：上限只数 `state.sessions`（`:64`、`active_session_count :631-633`） | **仍成立**：`:65`、`active_session_count :697`、`create_session :739` | 真正缺的是「运行中可见」；配额判据是**守住现状** |
| 4 | 主规格允许运行中可见 | **写死为收尾**：`openspec/specs/host-api/spec.md:156`、`subagent-delegation/spec.md:77` | **仍写死**：`host-api:195`、`subagent-delegation:77` | delta 已改 `host-api` 那一条；`subagent-delegation` 不含时序，不改 |
| 5 | 「每父 8」 | 属实，并发活跃数（`delegation.py:14-16`；`subagent.py:178-186/236/253`） | **仍属实**（`delegation.py:14-16`；`subagent.py:238/255`） | 无偏差；`ACTIVATION_LIMIT_REACHED` 只有预置计数能触发（ADR-0036 已记） |
| 6 | `SubagentPolicy` 在 `components.py` | 协议在 `components.py:242`，空实现 `:260`，**具体实现 `DefaultSubagentPolicy` 在 `tools/subagent.py:68`** | **同构**：`components.py:242/260`、`tools/subagent.py:70` | Team 策略扩展点看 `tools/subagent.py`，不是 `components.py` |
| 7 | 子会话可「复用 `/sessions/{id}/events`」 | 该端点只认 `state.sessions`（`cli/host.py:879-883`），未登记直接 404；只有 `/history/events` 走 index（`:841-847`） | **仍如此**：`_events :1027-1031`、`_history_events :982-995` | 1.2 不能"复用现成端点"了事，取决于 1.1 的登记形状（design F2） |
| 8 | 子会话有「直播」 | 子 `SessionEnv` 不传 `stream`（`subagent.py:227-234`），无 ephemeral delta | **仍不传**（`subagent.py:229-236`） | 见 §3 R-3 |
| 9 | 重启后「幽灵运行中」 | 结构上不会：只索引尾部闭合日志（`host.py:161-177`），未闭合子日志不索引 | **仍如此**（`host.py:219-237`） | 风险方向应为「重启后查不到」，已按 R-1 写入 ADR |
| 10 | 父子字段来源 | 索引/登记用 `settings.parent_session_id` / `depth`（`host.py:203-213`、`585-600`） | **同源**：`register_child_session :253-272`、`HostSession.view :651-666` | 1.1 活登记沿用 `settings`，不引入第三种口径 |
| 11 | 子日志位置 | 与父同目录（`subagent.py:222`，`events/writer.py:49-52`） | **同**（`subagent.py:224`，`writer.py:50`） | 重启扫描会把已收尾子日志一并索引 |
| 12 | `verifier.py` 是 E2 评测侧、未进 `SessionComponents` | 属实 | **仍属实**（`src/mini_harness/verifier.py` 存在；`SessionComponents :395` 无此字段） | Phase 3 另建产品门 |
| 13 | 「当前最新 ADR-0067」 | 属实（`docs/adr/` 最大 `0067`） | **已过期**：0.1.5 线到 `0070`（`0068-desktop-distribution` / `0069-desktop-update-feed` / `0070-network-permission`） | 本轮草案顺延为 **0071–0073** |
| 14 | Phase 0 要求「明确写入 gap-decisions 的 deferred 重开范围」 | **未做** | **同样未做**（`docs/analysis-harness-gap-decisions-2026-12-01.html` 在两线都在） | 列为 Phase 0 剩余项，见 §5 |

**一句话**：换基线没有推翻任何结论，只改了两件事——**ADR 编号从 0068–0070 顺延到 0071–0073**（0.1.5 线已占用前三号），以及**全部代码行号**。唯一"在 0.1.5 上已不存在"的偏差是第 13 条（文档的 ADR 编号说法过期）。

---

## 5. 未覆盖 / 下一步

**本 Phase 0 没做（不假装做了）**

1. **gap-decisions 的 deferred 重开范围映射**（偏差 #14）：需在 `docs/analysis-harness-gap-decisions-2026-12-01.html` 里逐条标「保持 deferred / 重开 / 重开的最小范围」。这是 D1 拍板的支撑材料。
2. **DSH 一手对齐复核**（`subagent-live-registration-dsh-review.md`）：proposal 引用的一手 README 段落仍是转述，需按 `docs/process/devops-loop.md` §0.4 的六项 + 十项逐条核对，结论只用 `aligned / simplified / deferred`。
3. 真实端点、UAT、变异、Learning Gate：属 apply 之后，`tasks.md` 已列。

**Phase 1 的入口条件（Proposal 已写，待人裁）**

- D1 拍板 + 确认「Phase 1 不动协议、不新增 durable 事件」（R-1 已按此裁定）；
- 对齐复核通过；
- 运行中子会话「不占根会话槽」的口径按 §4 第 3 条**守住现状**，不新增宿主级总配额（R-5）。
