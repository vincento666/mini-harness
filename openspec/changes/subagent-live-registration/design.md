# subagent-live-registration：design（提纲）

> 本文件是**提纲**，不是终稿：分叉处只给推荐与理由，等人审后再展开成可实施细节。基线 `change/turn-viewport-and-rate@c3cf1ce`（0.1.5 线）；行号以该提交为准。

## 1. 目标与非目标

**目标**：子会话从「派发成功」那一刻起就在宿主的可查询集合里（`GET /sessions` / `GET /sessions/{id}`），收尾后状态收敛、无残留；根配额 `MAX_SESSIONS = 4` 的语义不变。

**非目标**：运行中子会话的实时流、停止端点、壳的会话树（1.2/2.3）；结构化回执（1.3）；跨重启恢复成员关系。

## 2. 形状

### 2.1 数据

```python
# session/delegation.py
@dataclass
class DelegationState:
    active: int = 0
    on_child_finished: Callable[[SessionEnv], None] | None = None
    # 三参：子 SessionEnv、父的 tool_call_id、委派任务正文。
    # 登记发生在子日志写出 session/start 之前，标题只能由任务正文派生（§4）。
    on_child_started: Callable[[SessionEnv, str | None, str], None] | None = None
```

```python
# session/host.py
class HostState:
    ...
    # 活子会话：只放读面需要的引用，不放 HostSession（理由见 §7 F2）
    children: dict[str, ChildEntry] = field(default_factory=dict)

@dataclass
class ChildEntry:
    log: EventLog                 # 读 last_seq 用；EventLog 不反向引用 state，无环
    parent_session_id: str | None
    parent_tool_call_id: str | None   # 只在进程内持有：view() 不吐它（1.1 读面九键）
    title: str
    workspace: str
    created_at: str
    depth: int
```

`ChildEntry.view()` 每次现算 `last_seq = log.last_seq`，不缓存（见 §5 S3）；返回的仍是 `_session_entry` 的**九键**，`turns` 恒 `0`、不含 `parent_tool_call_id`（见 §4）。

### 2.2 接口

- `register_child_started(state, env, parent_tool_call_id: str | None, task: str) -> None`：写 `state.children[env.log.session_id]`，`title` 由 `task` 派生。
- `drop_child(state, session_id: str) -> None`：从 `children` 移除（幂等）。
- `_wire_handle` 里与 `on_child_finished` 并列挂上 `on_child_started`。
- 读面：`_get_session` 依次查 `state.sessions` → `state.children` → `state.index`；`_list_sessions` 用 dict 覆盖合并 `index` → `sessions` → `children`（`children` 最高优先，理由见 §7 F3）。同一 `session_id` 只出一条。

### 2.3 落点（现状代码位置）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/session/delegation.py:19-24` | `DelegationState` 只有 `active` + `on_child_finished` | 加 `on_child_started` |
| `src/mini_harness/tools/subagent.py:224-239` | 建子日志 → 建 `child_env` → `create_task` | 在 `create_task` **之前**调 `on_child_started`（`suppress` 包住，回调失败不影响派发） |
| `src/mini_harness/tools/subagent.py:254-260` | `finally` 里 `active -= 1` + `on_child_finished` | 同一 `finally` 里**先** `drop_child` **再** `on_child_finished` |
| `src/mini_harness/session/host.py:253-272` | `register_child_session` 写 `index`（`ended`） | 不改；新增 `register_child_started` / `drop_child` |
| `src/mini_harness/session/host.py:730-733` | 只挂 `on_child_finished` | 并列挂 `on_child_started` |
| `src/mini_harness/session/host.py:697` | `active_session_count()` 只数 `state.sessions` | 不改（活子会话不在 `sessions`，配额天然不受影响） |
| `src/mini_harness/cli/host.py:599-604` | 列表 = `index` ∪ `sessions` | 再加一份 `children`，按 id 去重 |
| `src/mini_harness/cli/host.py:635-646` | 详情 = `sessions` → `index` → 404 | 中间插一层 `children` |

## 3. 机制（谁在何时做什么）

1. `subagent` 工具调 `session.components.subagent.spawn(...)`。
2. `DefaultSubagentPolicy.spawn` 校验深度/容量/preset → 建子日志（`EventLog.start`）→ 建 `child_env` → **通知宿主 `on_child_started`** → `create_task(run_session_env(...))`。
3. 宿主把条目写进 `children`（`status=running`）。此时子日志可能还没有 `session/start`，`last_seq = -1`——允许，读面现算。
4. 子会话跑自己的轮，写自己的日志；父日志只多一对 `tool/call` + `tool/result`（不变）。
5. 收尾（正常 / 异常 / 父取消）都走 `spawn` 的 `finally`：`drop_child(session_id)` → `on_child_finished(child_env)`（→ `register_child_session` 写 `index`，`status=ended`）。
6. `GET /sessions` 任一时刻把三处来源合并；子会话收尾后从 `children` 消失、在 `index` 出现，形状不变（同一个 `_session_entry`）。

**为什么回调放在 `create_task` 之前**：放在之后会漏掉「子会话已经开始但回调还没跑」的窗口；放在 `EventLog.start` 之前则没有 `session_id`。这是唯一同时满足「派发成功即可见」与「不缓存 `last_seq`」的位置。

## 4. 语义

- **默认值**：无新配置项、无开关。活登记是既有 `GET /sessions` 语义的补全，不是 Team 能力；回滚＝revert 本 change。
- **边界**：
  - 子会话 `parent_session_id` 取 `env.settings.parent_session_id`，`depth` 取 `env.settings.depth`（与 `register_child_session` 同源，避免父子字段两处口径）。
  - `title` 用 `derive_title(request.task, session_id=...)`；子日志写出 `session/start` 之后不改标题（与「首条消息后固定」口径一致）。
  - `parent_tool_call_id` 来自 `spawn` 的入参；`subagent` 之外没有调用方，所以恒非空，但类型仍留 `None`（与 `SubagentPolicy.spawn` 签名一致）。它**只在进程内**持有，`ChildEntry.view()` 不吐该键——1.1 的读面仍是九键（`protocol: 1` 不动），直播面到 1.2 再暴露。
  - `turns` 恒 `0`：活条目只承诺 `last_seq` 是活的；1.1 **不承诺进度**，真实轮数等 1.2 的直播面再定（不缓存、不猜测）。
- **错误**：
  - 回调抛异常 → `suppress(Exception)` 吞掉，派发照常（与 `on_child_finished` 现状一致）。宿主 MUST NOT 因为登记失败而拒绝派发。
  - 子日志建不出来 → 不回调、不登记，`TOOL_IO_FAILED` 照旧。
  - 收尾时 `register_child_session` 读不出日志 → 索引没有条目（基线语义），但 `children` 条目 MUST 已移除。壳上表现为「子会话在列表里消失」——记为已知缺口，不在本 change 修。
- **配额**：`MAX_SESSIONS` 只看 `state.sessions`；活子会话不入该表，因此**结构上**不占根槽。每父 8 仍由 `SubagentPolicy.max_active` 判，深度 1 仍由 `max_depth` 判。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑦ 委派 | `spawn` 成功后、子会话跑完前，`on_child_started` 已收到该 `session_id`；`finally` 之后 `on_child_started` 的次数与 `on_child_finished` 相等（正常/异常/取消三路） | `tests/test_subagent.py` |
| S2 | ⑥ CLI 黑盒 | 派发一个慢子会话，在父轮结束前 `GET /sessions` 能拿到该子会话且 `status == "running"`、`parent_session_id` / `depth == 1` / `title == 任务正文`；父轮结束后同一 `session_id` 变成 `ended` 且只出现一次 | `tests/test_cli_subagent.py` |
| S3 | ⑥ CLI 黑盒 | 运行中 `GET /sessions/{id}` 与列表返回同一 `title`；`last_seq` 随子日志增长（两次采样不同）；不因为查询而写任何记录（前后 `last_seq` 只被子会话自己推高） | `tests/test_cli_subagent.py` |
| S4 | ⑥ CLI 黑盒 | 4 个根会话都在跑、各自带活子会话时：`GET /sessions` 条数 > 4、`active_session_count` 仍是 4、第 5 个 `POST /sessions` 仍是 429 `TOO_MANY_SESSIONS` | `tests/test_cli_host.py` |
| S5 | ⑥ CLI 黑盒 | 父会话取消后子会话收尾：`GET /sessions` 不再有该子会话的 `running` 条目，`ended` 条目在 | `tests/test_cli_subagent.py` |
| S6 | ⑥ 冻结面 | 父会话 SSE 帧序列与基线逐帧一致（`session_id` 与子 `session/start` 一次都不出现）；`protocol` 仍 `1`、`capabilities` 仍五键 | `tests/test_cli_host_protocol_surface.py` |
| S7 | ⑥ 冻结读面 | 运行中子会话的列表条目与详情条目**恰为九键**（`session_id` / `title` / `status` / `workspace` / `created_at` / `last_seq` / `turns` / `parent_session_id` / `depth`），**不含** `parent_tool_call_id`，`turns == 0` | `tests/test_cli_subagent.py` |

**坏法清单（变异种子）**：① 回调放在 `create_task` 之后（S1/S2 应红）；② `finally` 只 `drop_child` 不 `on_child_finished`（S2 收尾后查不到 ended）；③ `finally` 只 `on_child_finished` 不 `drop_child`（S2/S5 出现重复条目或残留 `running`）；④ 把活子会话塞进 `state.sessions`（S4 的 `active_session_count` 变 8）；⑤ 列表不去重（同一 id 两条）；⑥ `last_seq` 缓存成快照（S3 两次采样相同）；⑦ `ChildEntry.view()` 多吐 `parent_tool_call_id`（S7 键集合变十）。

## 6. 配额账

- 根：`MAX_SESSIONS = 4`（`session/host.py:65`），只数 `state.sessions` 里非 `ended` 的句柄。
- 每父子会话：`MAX_ACTIVE_SUBAGENTS = 8`（`session/delegation.py:16`），并发活跃，`finally` 归还。
- 深度：`MAX_DEPTH = 1`（`session/delegation.py:14`）。
- 宿主级子会话总数上界 = 4 × 8 = 32，**当前不可达**（第 5 个根进不来），所以本 change **不加**总配额常量——加了也是一个不可测的 dud 条件。若 Phase 2 把 `maxMembers` 抬到 16，再单独立项。

## 7. 分叉（等人裁）

- **F1 回调签名（已定：三参）**：`(env, parent_tool_call_id, task)`。第二参给 1.2 的直播面把子会话挂回那次 `tool/call`（1.1 只在进程内持有，不进读面）；第三参是必需的——登记发生在子日志写出 `session/start` 之前，标题只能由委派任务正文派生。不复用 `SubagentOutcome` 之类对象：它带终态语义，用在起点上会误导。
- **F2 活条目存哪**：`HostState.children` 平表（推荐）vs 把子 `SessionEnv` 包成 `HostSession` 放进 `state.sessions`。后者会同时获得审批门/问答门/队列/`stream`/`pending` 配额语义，并让 `_events`、`_cancel`、`_delete` 意外接受子会话——那是 1.2 的范围，且会污染 `active_session_count`。
- **F3 合并顺序（已定）**：`sessions` → `children` → `index`（详情逐层查；列表用 dict 覆盖合并、`children` 最后写，因此 `children` 最高优先）。同一 id 同时出现在 `children` 与 `index` 的窗口极短（`drop` 在 `register` 之前），若 `index` 优先，刚收尾的条目会短暂显示 `ended` 而活表还留着；`children` 优先保证 `running` 不被旧快照覆盖。
- **F4 收尾读日志失败**：保持基线（不登记索引）vs 用活条目最后的快照补一条 `ended`。后者更友好但引入第二份状态，推荐前者并记缺口。
- **F5 旧壳中间态**：`SubagentDirectory` 按 `parent_session_id` 平铺并直接渲染 `status`（`shell/src/components/SubagentDirectory.tsx:12,42`），所以 1.1 合入后旧壳会多出 `running` 行，点开走 `selectSession` → `GET /sessions/{id}/events` 返回 404 `SESSION_NOT_FOUND`（`cli/host.py:1027-1031`）。推荐：**1.1 不改壳**，接受降级并在 1.2 一起做；若人裁要求无中间态，把「目录过滤非 `ended`」并进 1.1（+1 条壳判据，+1 个前端文件）。
- **F6 是否加 capabilities 键**：推荐不加。子会话的「正在跑」由条目自身 `status` 自描述，旧壳按未知条目忽略即可；加键要改 `host-protocol` 的「capabilities 五键」，收益不足以抵消冻结面改动。

## 8. 回滚

`git revert` 整支 change 即回到基线：新面只有 `children` 表、一个回调、两处读面合并，没有落盘格式、没有事件、没有配置、没有协议面。子日志与索引条目形状不变，旧壳读新宿主、新壳读旧宿主都仍是 `protocol: 1`。
