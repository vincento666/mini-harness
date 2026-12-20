# subagent-live-control：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开成可实施细节。基线 `exp/agent-team-0.1.5@edba530`，行号以该提交为准。

## 1. 目标与非目标

**目标**：宿主能取消**一个**运行中的子会话，取消只作用于该子会话——子日志以 `ABORTED` 闭合、父轮照常跑完、父 `tool/result` 词不变且不带结构化回执；普通 subagent 的行为逐点不变。

**非目标**：C-06 roster / C-07 消息 / C-08 预算；Team 面板与任务板；壳的取消按钮；可续聊（interrupt 后再发消息）；跨重启的句柄恢复；`outputSchema`；任何 `protocol` 变更。

## 2. 形状

### 2.1 数据

```python
# session/host.py
@dataclass
class ChildEntry:
    log: EventLog
    parent_session_id: str | None
    parent_tool_call_id: str | None
    title: str
    workspace: str
    created_at: str
    depth: int
    # 新增：子会话自己的取消事件——`spawn` 传给 `run_session_env(cancel=…)` 的同一个对象。
    # 只在进程内持有；不进 `view()`，读面仍是九键。
    cancel: asyncio.Event
```

```python
# session/delegation.py —— 起跑回调加第四参（唯一的新增面）
on_child_started: Callable[[SessionEnv, str | None, str, asyncio.Event], None] | None = None
```

`ChildEntry` 不加状态位（不加 `cancelled` / `cancelled_at`）：取消的**唯一真相**是子日志里的 `error/abort` 与 `session/end(ABORTED)`（不变量 A），内存里再记一份就是第二份真相。

### 2.2 接口

- `register_child_started(state, env, parent_tool_call_id, task, cancel)`：多收一个句柄，写进 `ChildEntry.cancel`；其余不变。
- `cancel_child(state, session_id) -> bool`（新增，`session/host.py`）：命中活子会话则 `set()` 并返回 `True`；不在活登记表返回 `False`（不写任何记录）。
- `_cancel_session`（`cli/host.py`）：根会话分支现状不动；根未命中时依次查 `children` → `index`（仅取 `parent_session_id` 非空的条目）。
- 读面（`GET /sessions`、`GET /sessions/{id}`）**零改动**：九键不变，`cancel` 不出现在 `view()` 里。

### 2.3 落点（现状代码位置，基线 `edba530`）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/session/delegation.py:19-27` | `on_child_started: Callable[[SessionEnv, str \| None, str], None]` | 第四参加 `asyncio.Event` |
| `src/mini_harness/tools/subagent.py:238` | `child_cancel = asyncio.Event()`（局部变量） | 不改创建点；只把它多传一参出去 |
| `src/mini_harness/tools/subagent.py:240-245` | 调 `started(child_env, parent_tool_call_id, request.task)` | 加 `child_cancel` 第四参 |
| `src/mini_harness/tools/subagent.py:246-267` | `create_task` → `shield` 等待 → 父取消时 `child_cancel.set()` | **不改**（父取消的传播路径原样保留） |
| `src/mini_harness/session/host.py:253-282` | `ChildEntry` 七字段 + `view()` 九键 | 加 `cancel: asyncio.Event`；`view()` 不改 |
| `src/mini_harness/session/host.py:285-302` | `register_child_started(state, env, ptcid, task)` | 加第五参并写进条目 |
| `src/mini_harness/session/host.py:799-803` | `on_child_started` 的 lambda 三参 | 改四参 |
| `src/mini_harness/cli/host.py:896-903` | `_cancel_session` 只查 `state.sessions`，否则 404 | 根未命中时查 `children`（`set()` → 202）与 `index`（已知未在跑 → 200） |
| `src/mini_harness/session/host.py:1153-1167` | `cancel_session(handle)`（根） | 不改；子会话走新增的 `cancel_child` |
| `src/mini_harness/tools/subagent.py:389-413` | `_to_tool_result` 无条件带 `meta=_receipt(...)` | `stop_reason == "ABORTED"` 时不带 `subagent` 键（其余路径不动） |
| `openspec/specs/host-api` 「取消只结束当前轮」 | 只写根会话口径 | delta 里 MODIFIED 到「按 id 解析，根与子同一入口」 |

**为什么不改 `turn_loop.py`**：取消事件的消费点（provider 调用、`_race_with_cancel`、步首/步末的 `cancel.is_set()`）已经全都接好了，`run_session_env` 只认 `cancel` 这一个入参（`turn_loop.py:1953-1955`）。C-02 只是让宿主**拿得到**那个 Event，不需要动内核。

## 3. 机制（谁在何时做什么）

1. `subagent` 工具 → `session.components.subagent.spawn(...)`。
2. `DefaultSubagentPolicy.spawn` 建 `child_log` / `child_env` / `child_cancel`（`subagent.py:238`）→ 调 `on_child_started(child_env, parent_tool_call_id, task, child_cancel)`（`:240-245`）→ `create_task(run_session_env(..., cancel=child_cancel))`（`:246-250`）。
3. 宿主的 `register_child_started` 把条目（含 `cancel`）一次写进 `state.children`。**此刻起** `GET /sessions` 可见、`POST /sessions/{child}/cancel` 可命中，两者同源。
4. 客户端 `POST /sessions/{id}/cancel`（子 id）→ `_cancel_session` 在 `children` 命中 → `cancel_child` 里 `entry.cancel.set()` → 立即 `202 {"cancelled": true}`（不等收尾）。
5. 子会话在自己的边界收尾：provider 调用被打断（`turn_loop.py:1607-1615` 把 `cancel` 交给 provider）、在跑的工具调用被 `_race_with_cancel` 塌成 `TOOL_CANCELLED`；步末写 `error/abort` + `step/end(ABORTED)`（`:1771-1778`），轮末 `turn/end(ABORTED)`，会话末 `session/end` 带 `stop_reason="ABORTED"`（`:1999-2001`、`:1807-1812`）。
6. `spawn` 的 `await asyncio.shield(task)` **正常返回**（不是 `CancelledError`）→ `finally` 走既有的 `active -= 1` + `on_child_finished` → `child_finished` 里 `drop_child` 后写索引（两件事全程同步、无 `await`，因此不存在「刚收尾的子 id 既不在 `children` 也不在 `index`」的可观察窗口）。
7. 父轮拿到 `SubagentOutcome(status="ok", stop_reason="ABORTED")` → `_to_tool_result` 产出 `OK` + 三段文本、**不带** `subagent` 回执 → 父步循环照常继续，父 `turn/end` 是 `MODEL_COMPLETED`。

## 4. 语义

- **默认值**：无新配置项、无开关、无默认行为变化。不调取消就等于本 change 不存在（回滚＝revert）。
- **`protocol: 1`**：不新增端点路径、不新增响应字段、不新增事件类型；`/health` 的 `protocol` / `features` / `capabilities` 一字不动。取消动作本身**不写任何 durable 记录**——唯一进日志的是子会话自己的 `error/abort` / `step/end` / `turn/end` / `session/end`，那是它本来就有的取消收尾。
- **父轮**：MUST NOT 被取消。宿主只 `set()` 子的 Event；父的 `handle.cancel`、父的队列、父的 `HostSession.status` 都不碰。判据：父 `turn/end.stop_reason == "MODEL_COMPLETED"`、父日志无 `error/abort`、父会话仍可继续 POST 消息。
- **父结果**（1.3 A 裁决的延伸）：`outcome` 仍是 `OK`（`_child_outcome` 把 `ABORTED` 归到 `status="ok"`，`subagent.py:466-479`），`content` 摘要句是 `子会话 <id> 结束（ABORTED）`，**没有** `subagent` 键。理由：取消的父结果不带结构化回执，子会话的收尾原因只住在子日志里——与「父轮取消」那条路径的可观察口径一致，读者不必分辨两种取消。
- **响应与三态**：
  - 活子会话命中 → `202 {"cancelled": true}`（与根会话的 202 同形，不加字段、不区分类型）。
  - 根命中 → 现状（running `202` / idle `200 {"cancelled": false}`）。
  - 子 id 已收尾（在 `index` 且 `parent_session_id` 非空）→ `200 {"cancelled": false}`：读面认得它（`GET /sessions/{id}` 是 200），取消面就不该说「不存在」。
  - 未知 id → `404 SESSION_NOT_FOUND`（现状不变）。
- **幂等**：活子会话重复取消仍 `202`；**已收尾**的子会话按三态回 `200 {"cancelled": false}`——两者都不多写记录。`Event.set()` 幂等，「取消了几次」不是可观察事实，日志里「恰一条 `error/abort` 与 `session/end`」才是判据。
- **延迟**：不承诺瞬时。取消在最近的边界生效：正在进行的模型调用由 provider 按其取消语义收尾，在跑的工具调用被塌成子日志里的 `TOOL_CANCELLED`。与根会话 cancel 同一口径。
- **错误**：
  - `set()` 失败不可能（`asyncio.Event` 无失败路径）；`cancel_child` 只返回布尔。
  - 子日志收尾读不出 → 索引没有条目（1.1 的既有缺口），但活条目 MUST 已移除，列表里不得残留 `running`。
  - 取消与收尾赛跑：若条目已被 `drop_child` 摘掉且索引已写，得到 `200 {"cancelled": false}`；两者在同一事件循环里同步完成（`child_finished` 全程无 `await`），因此除「子日志读不出、索引没写进去」这条 1.1 的既有缺口外不会出现 404。
- **配额**：活子会话不进 `state.sessions`，取消不触碰 `MAX_SESSIONS`；`/health` 的 `capabilities.max_sessions` 仍是 4。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑦ 委派 | 起跑回调收到的第四参就是子会话真正在等的那个 Event：对它 `set()` 一次 → 子日志最后一条 `session/end` 且 `stop_reason == "ABORTED"`；`on_child_started` / `on_child_finished` 仍各一次 | `tests/test_subagent.py` |
| S2 | ⑦ 委派 | 子会话被取消后父结果：`outcome == "OK"`、`stop_reason == "ABORTED"`、`meta` 里没有 `subagent` 键；父会话日志里该 `tool/result` 之后仍有后续步 | `tests/test_subagent.py` |
| S3 | ⑥ CLI 黑盒 | 真实 host 子进程 + 慢 fixture（子会话的模型调用由测试控制时长）：派发 → `POST /sessions/{child}/cancel` 得 `202 {"cancelled": true}` 且此刻子日志**尚未**闭合（证明不等静止）→ 轮询到子日志尾 `session/end(ABORTED)` | `tests/test_cli_subagent.py` |
| S4 | ⑥ CLI 黑盒 | 父轮跑完：父 `turn/end.stop_reason == "MODEL_COMPLETED"`、父日志无 `error/abort`、`GET /sessions` 里该子会话只剩一条 `ended`、没有 `running` 残留 | `tests/test_cli_subagent.py` |
| S5 | ⑥ CLI 黑盒 | 三态：空闲根 `200 {"cancelled": false}`、已收尾子 `200 {"cancelled": false}`、未知 id `404 SESSION_NOT_FOUND`、运行中子 `202` | `tests/test_cli_subagent.py` |
| S6 | ⑥ 冻结面 | `protocol=1`、`features=["delta","chunks"]`、`capabilities` 五键、`GET /sessions` 九键、独立端点清单不新增路径（同路径错方法仍 405、未知路径仍 route-missing 404）、父 SSE 帧序列与基线逐帧一致 | `tests/test_cli_host_protocol_surface.py` |
| S7 | ② 工具管线 | 普通 subagent 零回归：成功委派的 `tool/result.subagent` 八键与三段文本逐字不变；无取消路径下父子日志形状与基线一致 | `tests/test_subagent.py` |

**坏法清单（变异种子）**：① 把「副本 Event」登记进去（不是子会话在等的那个）→ S1/S3/S4 红；② `_cancel_session` 只查 `sessions` → S3 红（子 id 仍 404）；③ 取消子会话时顺带 `handle.cancel.set()` → S4 的父 `MODEL_COMPLETED` 红；④ `meta` 无条件写回执 → S2 红；⑤ 只回 202 不 `set()` → S3/S4 红；⑥ 已收尾子 id 也回 202 → S5 红；⑦ 取消处理器里手工 `drop_child` → S4 出现「无 ended 条目」或父子回调计数不等，S1 红；⑧ 取消时给父/子日志补一条新记录 → S6 红。

## 6. 分叉（等人裁）

- **F1 路由形状**：扩展 `POST /sessions/{id}/cancel`（**推荐**）vs 新增 `POST /sessions/{id}/children/{child_id}/cancel`。推荐前者：子会话 id 从 1.1 起就是 `GET /sessions` / `GET /sessions/{id}` 的一等公民，「凡是读面认得的运行中会话都能取消」是最小惊讶；且不新增路径，1.1 的「端点清单不新增路径」判据继续成立。代价是要 MODIFY 主规格「取消只结束当前轮」一条的措辞（根 → 任意运行中会话）。
- **F2 已收尾/未知目标**：三态（**推荐**，已收尾子 `200 cancelled:false`、未知 `404`）vs 一律 `404`（只认活句柄，最小 diff）vs 照 DSH 一律接受（`202`，`tool-subagent-control/README.md:153`）。推荐三态：读面 200 的 id 在取消面回 404 会让后续壳/面板无法区分「取消晚了」与「id 打错」；照 DSH 则会动到既有 `404` 判据与根会话的现状口径。
- **F3 句柄怎么到宿主**：`on_child_started` 第四参（**推荐**）vs 另立一个「登记取消句柄」的回调。推荐前者：登记与句柄原子完成，不存在「列表可见但取消 404」的窗口；另立回调必然引入窗口，且 `DelegationState` 再多一个缝。
- **F4 取消的父结果词**：`OK`（**本 change 按任务约束钉定**，沿用 `_child_outcome` 的既有映射）vs 新造 `TOOL_CANCELLED`。后者不采用：`TOOL_CANCELLED` 在 mini 里是「工具执行被打断」的词，由 `dispatch.py:202-209` 的兜底产出并配 `tool/cancelled`；子会话被取消时父的这次工具调用**正常返回了**，写 `tool/cancelled` 就是往日志里写没发生过的事（违反 A）。代价见 §8：父侧只能用 `content` 里的 `（ABORTED）` 判，不能只看词。
- **F5 是否写 ADR-0075**：推荐写（三条判据都成立：HTTP 面难回退 / 无上下文会困惑「为什么子 id 能进根取消口」/ 真取舍在 F1 与 F2）。目录现状最大号 `0074`。本 propose 不落 ADR，等 F1/F2 裁完再写，避免把未裁定案写成事实。
- **F6 取消要不要留痕到父日志**：**推荐不留**（只有子日志的 `error/abort`）。给父补一条记录的替代案能提升可观测性（不变量 F），但要新增事件类型或改写 `tool/result` 形状，与「不加 durable 事件、父 `tool/result` 词不变」直接冲突。

## 7. DSH 一手对齐（commit `fcc0ad46`，2026-12-20 取）

来源：`packages/subagent/subagent/src/types.ts`、`packages/subagent/subagent/README.zh.md`、`packages/subagent/tool-subagent-control/README.md`（`https://github.com/deepseek-ai/deepseek-harness/blob/fcc0ad46/`）。

| # | DSH 的一手说法 | 结论 | mini（本 change） |
| --- | --- | --- | --- |
| 1 | 「Cancellation signal from the spawning context (the tool's `exec.signal`). This is the canonical cancellation channel both before and after startup」——发布前拒启动并清理，发布后取消该次运行剩余的工作（`types.ts:162-169`） | aligned | 句柄就是 `spawn` 传给 `run_session_env` 的 `child_cancel`；宿主拿到的是**同一个对象**，不另造通道 |
| 2 | 「The call returns when the stop request is accepted, not when the target is quiet」（`tool-subagent-control/README.md:51`） | aligned | `202` 立即返回；判据不断言响应时刻子日志已闭合 |
| 3 | 「One short acknowledgement per call; the interrupted turn's abort is visible only in the child's own transcript」（`:157`） | aligned | 父 `tool/result` 词不变、无回执、父日志零新增 |
| 4 | 「Local targets stop only their current turn: queued messages stay parked … descendants keep running, and the child stays available for follow-ups」（`:51`） | aligned（前半） / deferred（后半） | 只停子会话当前轮、父轮继续；迷你深度 1 无后代；可续聊 deferred |
| 5 | 停止原因是 `SubagentStopReason` 里的 `aborted: 'aborted'`（`types.ts:241-255`） | aligned | mini 侧 `stop_reason == "ABORTED"`，既有词表，不新增词 |
| 6 | 中断是**模型可见工具** `interrupt_agent` + 按名字寻址 + 成员权限（self / sibling / stale / 非祖先报错）（`tool-subagent-control/README.md:49-57`） | simplified | mini 是宿主 HTTP 面 + 按 `session_id` 寻址，无名字解析、无成员权限（C-06/C-07 的范围） |
| 7 | 「an absent or settled target still renders the acceptance line」（`:153`） | simplified（**待人裁**） | 见 §6 F2：mini 现行 `404` / `{"cancelled": false}` 口径，不照抄「一律接受」 |
| 8 | 宿主必须在释放根句柄前 `drainDescendants`，`dispose` 要「Cancel remaining work, reach child quiescence, and release resources」（`types.ts:307`） | deferred | R-2 已裁的实施说明：取消只发信号，不等静止、不 drain |
| 9 | 子级目录是父日志里的 durable 事实（1.1 已复核的 `subagent/catalog`） | deferred | 1.1 的 R-1 边界继续有效：本 change 不新增 durable 事实、`protocol` 仍 `1` |

## 8. 已知代价

1. **父侧看不出「被取消」**：父 `tool/result` 是 `OK`、没有 `subagent` 回执，只有 `content` 摘要句里的 `（ABORTED）` 与子日志能判。想让壳区分「完成」与「被取消」，得等一个允许父结果带取消事实的裁定（会推翻 F4）。
2. **`ABORTED` → `OK` 是既有映射第一次可达**：`_child_outcome` 把它归到 `status="ok"`。本 change 不改正它（任务约束「词不变」），但它是一条值得记账的语义欠账，归档时进 `docs/lessons.md` 收件箱。
3. **句柄只在进程内**：宿主重启即失去取消能力（与 1.1 R-1 同一代价），重启后那批子会话本来也不可见。
4. **1.2 的写面冲突**：1.2 未合入且同样改 `ChildEntry` 与 `cli/host.py`，谁后合谁 rebase；本 change 不改壳，也不替 1.2 决定「运行中子会话的流」。

## 9. 回滚

`git revert` 整支 change：`ChildEntry.cancel` 消失、`_cancel_session` 回到只查根会话、`_to_tool_result` 回到无条件写回执。没有 durable 形状、协议面、配置项与迁移；已写下的 `ABORTED` 子日志与索引条目在回滚后仍是合法记录。
