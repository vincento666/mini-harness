# subagent-live-entry-shape（Agent Team C-03）：proposal

> 基线 `exp/agent-team-0.1.5@e952e1d`（Phase 1.1 `subagent-live-registration` 的代码与 C-02 `subagent-live-control` 的取消句柄均已在该提交里；两者的 change 目录尚未归档）。单写线分支 `change/subagent-live-entry-shape` 自该提交切出，不走 `main`。

## 术语

- **子会话条目**：宿主读面里表示一个由 `subagent` 派生的子会话的那一条，来源两处——活登记表 `HostState.children`（运行中）与磁盘索引 `HostState.index`（收尾后）。
- **条目形状**：`_session_entry` 产出的那份 JSON 键集，列表、详情、resume 与 delete 共用。
- **spawn 入参**：`DefaultSubagentPolicy.spawn(request, parent, *, parent_tool_call_id)` 的入参——`request.task`（子任务正文）与 `parent_tool_call_id`（父会话里那次 `tool/call` 的 id）。

## Why

C-06（Team roster）要在壳上把「哪次工具调用派生了哪个子会话」画出来，因此读面必须能拿到该子会话的 `parent_tool_call_id`，且它不能随子会话收尾消失：

- 现状 1.1 只把 `parent_tool_call_id` 留在进程内的 `ChildEntry` 上，读面**不返回**（`openspec/changes/subagent-live-registration/specs/host-api/spec.md` 的「运行中子会话的活登记」明写「1.1 的 `GET /sessions` 与 `GET /sessions/{id}` MUST NOT 返回该字段」）；而收尾路径 `register_child_session` 用一个**不含该字段**的九键形状重建条目，于是子会话一收尾这条配对事实就没了（`src/mini_harness/session/host.py:356`）。
- 标题也有同类断点：运行中由 spawn 入参 `request.task` 派生（`register_child_started` → `derive_title`），收尾却改从子日志重算（`register_child_session` → `_title_from_records`）。两处口径今天恰好同值，但这是**两条派生路径的巧合**，不是保证：任何一条改动（首条人类消息与任务正文不一致、注入消息规则变化）都会让同一条子会话在收尾前后换标题。
- `parent_tool_call_id` 已经是子日志里的 durable 事实（子 `session/start.payload.parent_tool_call_id`，`src/mini_harness/loop/turn_loop.py:1184`），所以重启后的索引扫描也能重建它，不需要新事件类型、不需要落盘新格式。

## What Changes

1. **条目形状加一个键**：`_session_entry` 产出十键，新增 `parent_tool_call_id`（`str | null`）。根会话的该键是 `null`，与 `parent_session_id` / `depth` 同口径。四处调用点同源：启动扫描从子日志 `session/start.payload` 取、活子条目取 `ChildEntry.parent_tool_call_id`、收尾登记取子 `SessionSettings.parent_tool_call_id`、活根句柄取自身 `SessionSettings`。
2. **收尾保留配对事实**：`register_child_session` 写出的条目带上 `parent_tool_call_id`，收尾后 `GET /sessions` / `GET /sessions/{id}` 仍读得到。
3. **标题单一来源**：收尾登记取活条目在派发时刻定下的标题（spawn 入参 `task` 的 `derive_title` 结果），MUST NOT 从子日志重新派生；`child_finished` 在摘活条目时把标题交给登记路径。取不到活条目时（派发期登记抛异常被吞）才回落到既有的日志派生。
4. **旧壳兼容**：只加键、不改既有九键的名称、类型与语义；`status` / `title` / `parent_session_id` / `depth` 等旧壳消费的值逐点不变，缺默认值的旧客户端忽略新键照常渲染。
5. **测试**：seam ⑥ 判运行中与收尾后两个时点的列表/详情（十键、`parent_tool_call_id`、标题逐字相同、旧九键的值不变、重启后仍在）；seam ⑦ 判「收尾标题取自 spawn 入参、不从日志重算」（子日志里写一份不同的提示与首条人类消息，收尾后标题仍是 spawn 入参）。

## 明确不做

- 不做 C-06 roster、C-07 消息、C-08 预算；不做 Team 面板、不做壳侧渲染。
- 不改 `protocol`（仍 `1`）、`features`（仍 `["delta","chunks"]`）、`capabilities` 五键、路由清单、父 SSE 帧序列、durable 事件类型。
- 不改 `cli/host.py` 的读面合并逻辑：它在 `ChildEntry.view()` / `handle.view()` 之上做合并，形状变化在 `session/host.py` 一处收口。
- 不把子会话的父子字段写进父日志、不加 `subagent/catalog` 之类的 durable 目录事实（沿用 R-1 裁决）；不新增落盘格式或 sidecar。
- 不做「标题可由客户端改写」：`title` 仍是派生值 + 既有 sidecar，本 change 不新增键、不改 sidecar 语义。
- 不重排 1.1 的收尾清理路径（摘活条目先于写索引），也不改取消句柄的登记时机（C-02 已裁）。

## 与相邻 change 的关系

| 项 | 状态 | 处置 |
| --- | --- | --- |
| 1.1 `subagent-live-registration` | 代码已合入 exp，change 未归档 | 本 change 的 delta 以它的 delta 文本为累积基线；**归档顺序 1.1 → C-03** |
| C-02 `subagent-live-control` | 代码已合入 exp（同一提交），change 未归档 | 写面重叠但语义正交（它加取消句柄，本 change 加读面键）；后合者负责 rebase |
| 1.2 `subagent-live-visibility` | 未合入 exp | 同写面（`ChildEntry.view()` 与 `cli/host.py`）；**串行**，后合者 rebase 并合并两份 delta |

## 风险与代价

- 读面多一个键就是客户端可见的形状变化：只读九键的客户端不受影响（结构化类型、无运行期校验），但「恰为九键」的断言必须改成本 change 的十键——1.1 的 `test_a_running_child_view_stays_nine_keys` 按此改写。
- 标题改由 spawn 入参单向决定后，收尾不再「自愈」：如果派发时 `task` 与子日志首条人类消息不一致，列表标题跟随 `task`。这是刻意的（spawn 入参是这次委派的权威事实），代价写进 delta 的标题段。
- 重启扫描仍从子日志派生标题，与派发时同源（`session/start.payload.prompt` 就是同一个 `task`）；若将来子日志的 `prompt` 与 `task` 分叉，重启后标题会与收尾前不同——本 change 不引入这种分叉，判据也不承诺分叉后的行为。

## 完成判据（本 change 只负这三条，不含 UAT）

1. 运行中与收尾后两个时点，`GET /sessions` / `GET /sessions/{id}` 的条目都是十键，`parent_tool_call_id` 等于那次委派的父 `tool/call` id，`title` 逐字相同。
2. 旧九键的名称与值逐点不变（只读九键的旧壳仍能渲染）；重启后已收尾子会话的 `parent_tool_call_id` 仍读得到。
3. 四道门禁：`ruff format --diff` / `ruff check` / `mypy --strict` / pytest + 覆盖率 ≥ 94.2%（高于 `pyproject.toml` 的 94 地板）；`openspec validate subagent-live-entry-shape --strict` 无 ERROR。

> UAT、真实端点、变异与 Learning Gate 由 C-06 的主 change 统一承担：本 change 是它的前置形状切片，只落形状与门禁（见 `tasks.md` §4）。
