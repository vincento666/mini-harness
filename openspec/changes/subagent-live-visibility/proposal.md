# subagent-live-visibility：proposal

> 基线 `exp/agent-team-0.1.5@24040a3d`（含已合入的 Phase 1.1 `subagent-live-registration`）。结构决策见 ADR-0071（**accepted**）；路线出处 `docs/agent-team-phase0-2026-12-18.md`（Phase 1.2）。**状态（2026-12-19）**：propose 草案，**待人审**；DSH 一手调研已做（§DSH 对齐，commit `9e7a0955`），逐条复核留 apply 前的 `-dsh-review.md`。

## 术语

- **运行中子会话**：由 `subagent` 派出、已建日志、尚未写 `session/end` 的子会话（1.1 已把它放进活登记表 `HostState.children`）。
- **直播面**：`GET /sessions/{id}/events` 这条 SSE，对根会话是「durable + ephemeral delta」，对本 change 的子会话是**只播 durable**。
- **只读回放**：`GET /sessions/{id}/history/events`，只对已结束会话（进磁盘索引的）开放。
- **活登记**：1.1 的进程内子会话表，不落盘、不新增事件类型、`protocol` 仍 `1`。

## Why

1.1 让运行中子会话**可查**，但还**看不见**：

- `GET /sessions/{id}/events` 只认 `HostState.sessions`（`src/mini_harness/cli/host.py:1035-1039`），运行中子会话直接 404；
- `turns` 在 1.1 里恒为 `0`（`openspec/specs/host-api` 的「运行中子会话的活登记」），客户端拿不到任何进度量；
- 壳打开 `depth > 0` 的会话一律走只读回放（`shell/src/stores/app.ts:346-357`），运行中的子会话回放会 404，于是 1.1 的已知降级（design §7 F5 / R-4）表现为「目录里有一行 `running`，点开空白 + 404」；
- 侧栏把 `depth > 0` 的会话整行过滤掉（`shell/src/core/workspaces.ts:237`），父子关系在壳上不可见。

DSH 的分工正好是这两层：**成员关系**是父日志里的 durable 目录事实，**执行状态与过程**永远读子会话自己的日志/投影，目录不携带执行状态。mini 已裁 R-1 不新增 durable 目录事实，所以 1.2 只补第二层——把「子会话自己的日志」这条只读面接到运行中的子会话上。

## What Changes

- **直播面（子会话）**：`GET /sessions/{id}/events` 对运行中子会话 SHALL 返回 `200` 的 SSE，帧集**只含 durable 记录**（`id` = `seq`、`data` = 整行 JSON），支持 `?from=` / `Last-Event-ID` 与 `?snapshot=1`（`snapshot` 帧含 `session_id` / `status` / `last_seq` / `messages`，随后从 `last_seq + 1` 续）。MUST NOT 送 `model/delta` / `reasoning/delta` / `assistant/chunk`（子会话没有 `SessionStream`，R-3）；查询 MUST NOT 写子日志、MUST NOT 激活子会话。
- **收尾帧**：子会话收尾（正常 / 内核失败 / 父轮取消）时，宿主 SHALL 向该子会话所有在连流发 `stream/end`，`reason` 与根会话收尾一致（`session_ended`）；此后同 id 的 `/events` 与已结束会话一样回落 404，客户端 SHALL 用 `/history/events` 读完整日志。
- **进度量**：运行中子会话的 `turns` SHALL 由子日志现算（`turn/start` 条数），不再恒 `0`；`last_seq` 保持现算。读面仍是**九键**，MUST NOT 新增键。
- **边界不变**：`/history/events` 与 `/projections/*` 对运行中子会话仍 `404 SESSION_NOT_FOUND`（前者是「已结束会话的只读回放」，后者属后续 change）；`protocol` 仍 `1`、`features` 仍 `["delta","chunks"]`、`capabilities` 仍五键；不动 `POST /cancel` / `DELETE` / `POST /resume`（1.4）。
- **壳**：① 侧栏按 `parent_session_id` 把子会话嵌套在父会话下（一层、只读、不参与工作区分组）；② 会话头子代理目录的行点开运行中子会话时走直播面（只读、无 composer、无审批/问答）；③ 子会话收尾后该行变 `ended`、流以 `stream/end` 收口，点开回落只读回放；④ 修掉 1.1 留下的「`running` 行点开 404」中间态。
- **测试**：seam ⑥ CLI 黑盒（真实 `minihns host` 子进程 + 慢子会话）判直播面、收尾帧、`turns`、冻结面；壳判据只补「打开运行中子会话走直播」与「侧栏嵌套」两条必需项。

## 明确不做

- 不给子会话装 `SessionStream`，不产生 ephemeral delta；不改子日志内容与 `seq`（R-3）。
- 不新增 durable 事件（不做 DSH 的 `subagent/catalog` / `subagent/descriptor`），`protocol` 不 +1，重启后运行中子会话仍不可见（R-1 的已裁代价，原样保留）。
- 不做对子会话的停止 / 续聊 / 改模型（`subagent-live-control`，1.4）。
- 不做结构化回执（`subagent-structured-receipt`，1.3）。
- 不开子会话的 `/projections/*`、不把子会话的事件转发进父流（父流逐帧不变）。
- 不做深层嵌套（`MAX_DEPTH = 1`）、不做 fork / worktree。

## DSH 对齐（一手，commit `9e7a0955`）

来源均取 `https://github.com/deepseek-ai/deepseek-harness/blob/9e7a0955/<path>`，2026-12-19 取：

| # | 一手事实 | 出处 | 结论 |
|---|---|---|---|
| D1 | 父日志的 `subagent/catalog` 只记成员关系：「目录仅在创建时记录一次成员关系，**不携带执行状态**」；投影状态版本 6，行形状 `{id, createdAt, mode, label?, name?}` | `packages/subagent/subagent/README.zh.md:147`、`src/catalog.ts`（`SUBAGENT_CATALOG_VERSION = 3`、`subagentCatalogProjectionDefinition`） | **aligned**（方向）：运行状态不进目录；mini 用活登记表承担「成员关系」，状态照旧由子会话自身 `status` 表达 |
| D2 | 「运行中」是**观察到的**属性，不是 durable 结果：`SubagentCatalogRow.activity: 'running' \| 'inactive'`，注释写明「does not encode a durable outcome」 | `src/control-types.ts` | **aligned**：mini 的 `running` 同样只来自「在不在活登记表」，收尾即消失 |
| D3 | 子会话自己的身份写在自己日志里：`subagent/descriptor`（版本 3，`mode: one-shot \| continuable`、`provider`、`label`；log-only、不进模型历史、survives compaction；当前写入方只记身份字段，模型选择在 `model/selection`） | `src/descriptor.ts`（`SUBAGENT_DESCRIPTOR_VERSION = 3`） | **simplified**：mini 不新增事件类型，子日志里承担同一职责的是 `session/start`（已有 `preset` / `tools` / `parent_session_id` / `depth`）；代价是「身份」与「运行参数」不分离 |
| D4 | 读子会话是读它自己的日志/投影：`subagentTiming` 给 `settledMs`、`active.since/through`、`lastTurnCompleted/lastTurnEndedAt` | `src/projection-types.ts` | **simplified**：mini 只给 `turns` + `last_seq` 两个现算量，不做 timing 投影；壳的时长/token 度量不进本 change |
| D5 | 列子会话不激活 Agent：`listChildren` 读 live 或 cached 目录，未命中回落 `observeSession`；`listDescendants` 沿目录递归、「报告不可读分支而不激活 Agent」、跳过外部叶子 | `src/list-children.ts`、`README.zh.md:91` | **aligned**：mini 的直播面 MUST NOT 激活子会话、MUST NOT 写日志；不可读子日志 → `stream/end{reason:"error",code:"LOG_UNREADABLE"}`（与根会话同一处理） |
| D6 | 子会话在界面上是可寻址会话：面包屑「Session hierarchy / Switch subagent: <label>」、会话面板子代理行一行一条（label 主文本，hover card `completed · continuable` + `Name:`）、树里给每行状态与度量；打开不等于运行（断言 `agents.get(childId)` 仍 undefined） | `apps/web/tests/subagent-conversation.e2e.ts:446-530`、`snapshots/web/subagent-conversation/{tree,ui,sidebar}.expected.md` | **simplified**：mini 只做「侧栏一层嵌套 + 目录行点开 + 只读」；不做面包屑切换器、hover card 度量、fold 隐藏 |
| D7 | 已结束子会话可被发现、打开或继续读的是父级投影；查询不会激活 Session | `README.zh.md:147`、`:91` | **deferred**：mini 的「继续」需要 durable 目录 + 续聊端点，属 Phase 1.4 / 协议 +1 |

## 分叉（等人裁）

- **F1 `parent_tool_call_id` 是否上线**：1.1 只在进程内持有、读面九键不变，并写明「字段形状等 1.2 定」。**推荐：仍不上线**——DSH 的目录行没有这个字段，父子关系用 `parent_session_id` 足够；加到九键里会改协议形状且壳的冻结断言要跟着改。若人裁要「点工具调用滚到子会话」，再单独加一个只读子资源端点。
- **F2 `turns` 现算**：把 1.1 的「恒 0」改成子日志 `turn/start` 条数。**推荐：改**，否则壳上运行中子会话没有任何进度量；代价是 1.1 的九键判据里 `turns == 0` 那条要一起改成「随日志增长」。
- **F3 收尾后 `/events` 的后续语义**：收尾即 `stream/end` 并回落 404（**推荐**，与「已结束会话只走 `/history/events`」一致），还是保留 200 并只发 `stream/end`。前者少一条状态机，后者省一次客户端重连。
- **F4 壳的侧栏嵌套范围**：只嵌一层子行（**推荐**），还是同时把子行从「子代理目录」里也保留一份（重复展示）。DSH 是「树 + 面板行」两处都在，mini 先只做树。

## 规格影响

- `openspec/specs/host-api`：MODIFIED「事件流是日志的逐行镜像」（补运行中子会话一节）、MODIFIED「会话列表与状态」（`turns` 现算，替换 1.1 的恒 `0`）。
- `openspec/specs/subagent-delegation`：「Host 视图带父子字段」不改（父流不转发子流的约束继续成立）。
- 不新增 durable 事件、不改 `protocol` / `features` / `capabilities`。

## 已知代价

- 子会话只有 durable 直播，没有逐字增量（子会话不装 `SessionStream`）；壳上看到的是「记录写完就到」，不是「token 级流」。
- 运行中子会话在宿主被硬杀后仍不可见（R-1 已裁，本 change 不动）。
- `/events` 与 `/history/events` 对同一子会话在收尾瞬间有语义切换（404 ↔ `stream/end`），客户端要按 `stream/end` 的 `reason` 判断是收尾还是错误。
