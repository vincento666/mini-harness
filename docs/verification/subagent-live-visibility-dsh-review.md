# subagent-live-visibility：DSH 一手对齐复核（2026-12-19）

> 产物名沿用历史的 `<change-id>-dsh-review.md`。逐条对的是 **DSH 上游一手源码与官方文档**（不是本仓库 `docs/dsh-reference/` 的摘要）；结论只用 `aligned / simplified / deferred`，差异是否「有意」由人裁（2026-12-19 已裁 F1–F4）。

## 0. 对照面与来源

| 面 | 一手来源 |
| --- | --- |
| 目录（catalog）形状与投影 | `packages/subagent/subagent/src/catalog.ts`、`projection-types.ts`（`subagentCatalog`，stateVersion 6） |
| 子会话自述（descriptor） | `packages/subagent/subagent/src/descriptor.ts` |
| activity 语义 | `control-types.ts` 的 `SubagentCatalogRow.activity`、`README.zh.md`（目录「不携带执行状态」一段） |
| 读取与遍历 | `list-children.ts`、`list-descendants`（`observeSession` 回落） |
| 过程量 | `projection-types.ts` 的 `subagentTiming`（`lastTurnCompleted` / `lastTurnEndedAt`） |
| 界面语义 | `apps/web/tests/subagent-conversation.e2e.ts`（打开子会话、断言 `agents.get(childId)` 仍 undefined）、`snapshots/.../tree.expected.md` |

## 1. catalog / descriptor 形状

- **DSH 事实**：成员关系记在**父日志**的 `subagent/catalog`（载荷 `{childId, childCreatedAt, version, mode, label?, name?}`，log-only、durable、版本化）；子会话的**自述**记在**子日志**的 `subagent/descriptor`（`mode: 'one-shot' | 'continuable'`、`provider`、`label`），同样 log-only、不进模型历史、survives compaction。两份形状分开、职责分开。
- **mini 现状**：成员关系由 1.1 的进程内活登记表（`HostState.children`，不落盘、不追加事件）+ 收尾后的磁盘索引（保留 `<session_id>.jsonl` 即可重建）承担；子会话自述沿用子日志既有的 `session/start` 字段（没有独立的 `subagent/descriptor` 记录）。1.2 只读**子日志本身**，不新增任何记录类型。
- **差异是否有意**：**有意**。R-1 已裁「不新增 durable 目录」，故 1.1 用「活登记 + 索引重建」替代 `subagent/catalog`；`subagent/descriptor` **deferred**（要它先要版本化的子会话自述协议，属 1.3/后续 change）。

## 2. `activity` 是观察值，不是持久结果

- **DSH 事实**：`SubagentCatalogRow.activity: 'running' | 'inactive'`，注释明确「**does not encode a durable outcome**」；README 写「目录仅在创建时记录一次成员关系，**不携带执行状态**」。落盘结果（`completed/failed` 之类）来自子会话自己的日志，目录只给「现在看起来怎样」。
- **mini 现状**：`status` 在活登记表里恒 `running`、收尾从索引读 `ended`；`ChildEntry.view()` 每次现算 `last_seq`，`turns` 由 `live_turns()` 现算。**没有任何「进程内记下的结果」被写进 durable 面**。
- **差异是否有意**：**aligned**（同一语义，甚至更保守：mini 连 `inactive` 这种中间观察值都不造，只有 `running` / `ended`）。

## 3. 收尾后的语义

- **DSH 事实**：子会话收尾后仍**可寻址**：`listChildren`/`listDescendants` 读目录，未命中再 `observeSession`；打开子会话只是读它的日志（e2e 断言打开后 `agents.get(childId)` 仍 `undefined`，即「打开不等于运行」）。
- **mini 现状**：收尾即 `stream/end{session_ended}`，同 id 的 `/events` **回落 404**，客户端改用 `/history/events?from=0` 读整份日志；列表条目从活登记表转到索引（`status=ended`、`turns` 同一算法）。打开已收尾子会话走只读回放。
- **差异是否有意**：**simplified（有意）**。DSH 的活流在收尾后仍可续订（由投影 + 日志衔接），mini 的 `protocol: 1` 只承诺「活流」与「历史回放」两段，收尾即收口、之后只能回放；代价是**客户端要多切一次请求**（壳已按 F3 实现），收益是宿主不需要「已结束但仍可订阅」的第三种流状态。
- **回滚/风险**：若后续要接「收尾后继续跟着看」，第 3 条要重开（新 change），不能在本 change 内偷偷放宽。

## 4. `turns` 现算

- **DSH 事实**：过程量来自子会话自己的投影 `subagentTiming`（`settledMs`、`active.since/through`、`lastTurnCompleted`、`lastTurnEndedAt`），**不是**目录字段，也不是父会话替子会话记的计数。
- **mini 现状**：`ChildEntry.live_turns()` 直接数子日志里的 `turn/start`，与收尾登记（`register_child_session`）同一表达式；只在 `last_seq` 前进时重算（不缓存跨帧快照）。1.1 的 `turns == 0` 判据随 F2 改成「两处同值 + 合法轮数」，精确映射由 2.1 钉。
- **差异是否有意**：**simplified（有意）**。mini 不引入投影层，用「同一日志、同一算法」达到等价：**同一个数只能从子日志来**。代价是没有 `subagentTiming` 那么细（`settledMs` / 活跃区间 deferred 到确实需要度量时）。

## 5. 壳的侧栏嵌套与打开语义

- **DSH 事实**：子会话是可寻址会话——面包屑「Session hierarchy / Switch subagent: `<label>`」、面板一行一条（label 主文本，hover card `completed · continuable`）、树行给状态与度量；**打开不等于运行**。
- **mini 现状**：侧栏按 `parent_session_id` 把子会话挂在父行之后，渲染一层紧凑只读行（`data-subagent`、`side-row subagent-row`），点击 `selectSession`；`groupSessions` 仍只分组根会话（子行不进工作区分组、不计入组计数）。面包屑切换器、hover card 度量、fold 隐藏**都不做**（F4）。
- **差异是否有意**：**simplified（有意）**。「一层嵌套 + 可点开」是与 DSH 同语义的最小面；面包屑与度量是体验层，等内核 + UI 壳稳定后另立 change（团队规范：体验类功能不先立项）。

## 6. 结论

| 面 | 结论 |
| --- | --- |
| catalog 形状 | `simplified`（R-1 已裁：活登记 + 索引重建替代 durable 目录） |
| descriptor 形状 | `deferred`（要版本化自述协议，不在 1.2） |
| activity 是观察值 | `aligned` |
| 收尾后语义 | `simplified`（收尾即收口，回落 404；客户端切回放） |
| `turns` 现算 | `simplified`（无投影层，用「子日志 + 同一算法」等价） |
| 壳嵌套与打开 | `simplified`（F4：一层 + 可点开） |

无 `aligned` 之外的**未标注**差异；没有一项放宽 A–F 运行时不变量（`protocol` 仍 `1`、无新 durable 目录、无新事件类型）。
