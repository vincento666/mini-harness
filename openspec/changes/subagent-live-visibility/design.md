# subagent-live-visibility：design（提纲）

> **这是提纲，不是终稿**：分叉处只给推荐与理由，人审后再展开成可实施细节。基线 `exp/agent-team-0.1.5@24040a3d`（含 1.1）；行号以该提交为准。

## 1. 目标与非目标

**目标**：运行中子会话从「列表里有一行」变成「可打开、可看它正在写什么」——`GET /sessions/{id}/events` 对运行中子会话返回只读 durable 直播，收尾时 `stream/end` 收口；`turns` 现算；壳能从侧栏/目录点开它，且不触发 resume、不发变更请求。

**非目标**：停止/续聊/改模型（1.4）、结构化回执（1.3）、`/projections/*`、durable 目录（R-1）、协议 +1、token 级流（R-3）。

## 2. 形状

### 2.1 数据（只加进程内状态，不落盘）

```python
# cli/host.py（宿主进程内）
class HostApp:
    # 既有：_session_streams: dict[str, int]（每会话在连流计数，用于 429 上限）
    # 新增：子会话收尾时要能找到在连流并收口
    _child_streams: dict[str, set[asyncio.Queue[Any]]] = {}   # 或复用同一队列形态
```

`ChildEntry`（`session/host.py:253-282`）**不改字段**：它已持 `log: EventLog`（`subscribe()` 可用）、`parent_session_id`、`depth`、`title`、`workspace`、`created_at`，足够直播面用。`parent_tool_call_id` 继续只在进程内、不上线（F1）。

### 2.2 接口

- `GET /sessions/{id}/events`：解析顺序 `state.sessions` → `state.children` → `404`。
  - 命中 `children` → 走**子会话分支**（§3）。
  - 命中 `sessions` → 现路径不动。
- `GET /sessions/{id}/history/events`：解析顺序不动（`sessions` → `index` → 404）。运行中子会话仍在 `children` 而不在 `index`，因此继续 404，**故意不改**。
- `GET /sessions` / `GET /sessions/{id}`：`ChildEntry.view()` 的 `turns` 从字面量 `0` 改为「子日志 `turn/start` 条数」（现算，与 `_scan_session_index` 同一口径）；键集合仍九键。

### 2.3 落点（现状 → 本 change）

| 文件 | 现状 | 改动 |
|---|---|---|
| `src/mini_harness/cli/host.py:599-608` | 列表合并三处来源 | 不改（1.1 已做） |
| `src/mini_harness/cli/host.py:639-652` | 详情 `sessions → children → index` | 不改 |
| `src/mini_harness/cli/host.py:1035-1039` | `_events` 只认 `state.sessions`，否则 404 | 加 `children` 分支，抽出可复用的「durable 帧发送」 |
| `src/mini_harness/cli/host.py:1048-1112` | snapshot / backlog / 订阅 / 排队全在 `_events` 一个函数里、绑在 `HostSession` 上 | 拆两层：① `_durable_frames(log, status, cursor, snapshot)`（根会话与子会话共用）；② 根会话独有的 ephemeral delta / `StreamPump` / 队列保留在原分支 |
| `src/mini_harness/cli/host.py:1169` | 根会话收尾发 `stream/end{session_ended}` | 子会话收尾也发同一个 `reason`；触发点由 `child_finished`（`session/host.py:332-339`）调一个新钩子 |
| `src/mini_harness/session/host.py:332-339`（`child_finished`） | 先 `drop_child` 再 `register_child_session` | 在同处（摘条目**之后**）通知宿主「这个子会话收尾了」，让在连流收口；顺序不能反，否则客户端可能在收尾帧之后再读到一条 `running` |
| `src/mini_harness/session/host.py:269-282`（`ChildEntry.view`） | `turns=0` | `turns=` 子日志 `turn/start` 条数 |
| `src/mini_harness/session/host.py:261-288`（`ChildEntry.created_at`） | 活条目用 `datetime.now()`、索引登记读 `records[0].ts`，同一子会话 running → ended 漂移约 3.5 ms（UAT O1） | `created_at` 单一来源＝子日志首条记录的 `ts`：`started_at()` 在首条记录写出后换成它并记住（之前用登记时刻兜底），索引登记本就用 `records[0].ts` |
| `src/mini_harness/session/host.py:800-803`（`_wire_handle` 里挂回调处） | 只挂 `on_child_started` / `on_child_finished` | 不改；收口钩子从 `child_finished` 内部走，避免多一条回调签名 |
| `shell/src/stores/app.ts:346-357` | `depth > 0` 一律只读回放 | 运行中（`status == "running"`）走 `/events?snapshot=1` 直播；`ended` 仍回放 |
| `shell/src/core/workspaces.ts:237` | `depth > 0` 整行过滤 | 改为「不进工作区分组，但作为父会话的子行渲染」 |
| `shell/src/components/SubagentDirectory.tsx:1-60` | 列当前会话的子会话、点开 | 行加 `running/ended` 区分（已有 `status` 字段）；点开走同一 `selectSession` |
| `shell/src/components/SessionCanvas.tsx:548` | 挂目录 | 不改 |
| `shell/src/components/Composer.tsx:141` | `childReadOnly` 只读 | 不改（运行中子会话同样只读） |

## 3. 机制（谁在何时做什么）

1. 客户端 `GET /sessions/{child_id}/events[?snapshot=1][?from=N]`。
2. 宿主解析到 `state.children[child_id]`，取 `child.log`。
3. **先取 backlog 再订阅**（顺序与根会话相同，避免漏帧）：`read_events(child.log.path)` → 送 `seq > cursor` 的 durable 帧；`snapshot=1` 时先发 snapshot 帧（`status` 取 `running`，`last_seq` 取 `child.log.last_seq`），随后从 `last_seq + 1` 续。
4. 订阅：`child.log.subscribe(cb)`（`events/writer.py:34`，回调在写入方线程/事件循环内同步触发）；回调把记录塞进本连接的 `asyncio.Queue`，发送协程按 `seq` 去重后写帧。**不装 `StreamPump`、不订阅 `handle.stream`**，因此不会出现 `model/delta` / `assistant/chunk`。
5. 收尾：`child_finished` 摘条目后通知宿主 → 宿主对该 id 的在连流写 `stream/end{reason:"session_ended"}` 并结束响应；此后同 id 的 `/events` 404（F3 推荐语义），客户端改用 `/history/events`。
6. 慢读者：沿用根会话的 `slow_consumer` 处理（写超时即断，不反压 durable 序列）。

**为什么订阅 `EventLog` 而不是轮询文件**：子日志由本进程写，`EventLog.subscribe` 是精确的「写入即回调」，没有轮询间隔与读半行的问题；文件轮询只在跨进程（不存在）时才需要。

**为什么不复用 `HostSession`**：1.1 design §7 F2 已裁——活子会话如果包成 `HostSession` 会顺带获得审批门/问答门/队列/`pending` 配额语义，并让 `_cancel` / `_delete` 意外接受子会话。本 change 只加「读」，不加「写」。

## 4. 语义

- **默认值**：无新配置项、无开关；直播面是既有 `GET /sessions/{id}/events` 语义对运行中子会话的补全。
- **游标**：与根会话同一套——`?from=` 覆盖 `Last-Event-ID`；没有游标时从第一条开始（`_cursor`，`cli/host.py:299-308`）；负数/非整数 `400 INVALID_ARGUMENT`。子会话日志初始 `last_seq == -1`，此时「无游标」直接送 0 起的记录，不需要负游标。
- **`snapshot` 帧**：字段与根会话相同四键；`status` 恒 `running`（子会话只在这一层可见）。
- **`turns`**：`turn/start` 条数，运行中与已收尾口径一致（已收尾走 `_scan_session_index` / `register_child_session`，同一算法）。
- **错误**：未知 id → 404 `SESSION_NOT_FOUND`；超过每会话/全局流上限 → 429 `TOO_MANY_STREAMS`（沿用 `_acquire_stream`）；子日志读不出 → 发 `stream/end{reason:"error",code:"LOG_UNREADABLE"}` 并返回（与根会话一致）；游标非法 → 400。
- **冻结面**：`protocol` / `features` / `capabilities` 一字不动；父会话流不转发子事件（既有判据继续成立）；不新增路由路径。
- **不写**：查询 MUST NOT 追加任何记录；`last_seq` 只因写入方（子会话自己）增长。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
|---|---|---|---|
| S1 | ⑥ CLI 黑盒 | 父轮未结束时 `GET /sessions/{child}/events?snapshot=1`：首帧 `snapshot` 的 `status == "running"`、`last_seq` 与列表一致；随后能收到子会话的 durable 帧（`id == data.seq`），帧里 `session_id` 是子会话 | `tests/test_cli_subagent.py` |
| S2 | ⑥ CLI 黑盒 | 运行中子会话的 `/events` **没有** `model/delta` / `reasoning/delta` / `assistant/chunk` 帧；同一子日志里也不出现 `assistant/chunk` | `tests/test_cli_subagent.py` |
| S3 | ⑥ CLI 黑盒 | 子会话收尾后流以 `stream/end{reason:"session_ended"}` 结束；随后 `GET /sessions/{id}/events` 是 404，`/history/events?from=0` 能读全量；`GET /sessions` 里同一条变 `ended` | `tests/test_cli_subagent.py` |
| S4 | ⑥ CLI 黑盒 | `turns` 跟着子日志的 `turn/start` 增长（两次采样不同）；查询本身不写日志（前后字节相同）；九键不变 | `tests/test_cli_subagent.py` |
| S5 | ⑥ 冻结面 | 父会话 `/events` 帧序列与 1.1 基线逐帧一致；`/health` 的 `protocol` / `features` / `capabilities` 不动；`/projections/*` 对运行中子会话仍 404 | `tests/test_cli_host_protocol_surface.py`、`tests/test_cli_subagent.py` |
| S6 | ⑥ 黑盒（壳） | 打开运行中子会话：请求的是 `/events?snapshot=1`（不是 `/history/events`），画布出现子会话记录，composer 只读，不发 `POST /messages` / `POST /resume` | `shell/tests/…`（选定落点后定） |
| S7 | ⑥ 黑盒（壳） | 侧栏：父会话行下有它的子会话行（`depth > 0` 仍不进工作区分组）；子会话收尾后行状态变 `ended` | `shell/tests/…` |

**坏法清单（变异种子）**：① 子会话分支也订阅 `handle.stream`（出现 delta/chunk 帧）；② 先订阅后读 backlog（漏掉首帧或重复帧）；③ 收尾不发 `stream/end`（客户端挂着不结束）；④ 收尾后 `/events` 仍 200 但不再发帧（F3 选错会让人以为流断了）；⑤ `turns` 缓存成 0（S4 两次采样相同）；⑥ 子会话分支复用 `handle.view()` 路径导致 `status` 写成 `ended`；⑦ 壳对 `running` 子会话仍走 `/history/events`（S6 的请求路径断言）。

## 6. 已裁（2026-12-19，人裁；原「分叉」）

- **F1 不上线 `parent_tool_call_id`**：九键冻结面不动（`ChildEntry` 仍进程内持有，仅不吐给客户端）。
- **F2 `turns` 现算**（见 §2.3 与 §4）：1.1 的 `turns == 0` 判据随本 change 改成「随 `turn/start` 增长」。
- **F3 收尾即 `stream/end` 并回落 404**：§3 第 5 步按此实现。
- **F4 壳只做侧栏一层嵌套 + 目录行打开**：不做面包屑切换器 / hover card 度量 / fold 隐藏。
- **F5 子会话仍不可写**：`POST /messages` 等变更端点对运行中子会话继续 404（1.4 的范围）。

## 7. 回滚

`git revert` 整支 change 即回到 1.1：`_events` 恢复只认 `state.sessions`，壳对 `depth > 0` 恢复「一律回放」，侧栏恢复过滤子行。没有落盘格式、没有事件、没有配置、没有协议面变化，旧壳读新宿主仍是 `protocol: 1`（只是多了一个能打开的 200 端点）。
