# agent-team-cancel-propagation：design

## 1. 范围与分层

改动只落在两层：

- **宿主取消面**（`src/mini_harness/session/host.py`）：`cancel_session` 在置自身取消位之后级联到 roster 内的成员；抽出 `cancel_members` 作为「命中哪些成员」的单一筛选口径，`stop_members` 改用它（行为不变，只去掉重复遍历）。约 45 行（含注释）。
- **判据**（`tests/test_team_cancel_propagation.py`，新）：经真实 host 应用（`HostServer._application` + aiohttp `TestClient`）跑 HTTP 取消面，经 `dispatch_call` 跑 Team 工具面。

`cli/host.py` 零改动；`tools/**`、`loop/**`、`config/**`、`events/**`、`components.py` 零改动；`session/delegation.py` 零改动（`member_tasks` 只读遍历已够用，不需要新增辅助）；`protocol` 仍 `1`。

## 2. 现状（measured，均在 `e121807` 读代码核过）

| # | 事实 | 赋值点 |
|---|---|---|
| 1 | `cancel_session` 只做三件事：置自身取消位、把未决 `questions` / `approvals` 塌成 `UNAVAILABLE`。它**不知道成员的取消位** | `session/host.py:1697-1711` |
| 2 | 成员的取消通道是 `cancel_child`：命中活登记就 `entry.cancel.set()` 并返回 `True`，只发信号、不等收尾、不摘条目 | `session/host.py:543-553` |
| 3 | `stop_members` 遍历 `state.children` 按 `roster_root` 置位，再等 Lead 账本里的 `member_tasks` 收尾；只在 `close_session` / `DELETE` / 根轮自然收尾三条路径上被调用，**取消路径不在其中** | `session/host.py:653-674`、`:1692-1694`、`cli/host.py:933` |
| 4 | `stop_members` 的退化路径已存在：根句柄缺失时 `tasks=[]` → 只置取消位、立即返回、不等待 | `session/host.py:667-669` |
| 5 | 普通 `subagent` 的传播是完整且已验收的：父轮取消 → `CancelledError` → `child_cancel.set()` + 二次 `shield` 等它收尾。成员跨轮存活，走的不是这条路径 | `tools/subagent.py:303-309` |
| 6 | 成员的 `idle` 是「轮边界等消息」：`wait_team_message` 在取消已置位时立刻返回 `None`，成员随即按最后一轮的 `stop_reason` 写 `session/end` | `loop/turn_loop.py:2027-2038`、`:2082-2089`、`:2114` |
| 7 | `POST /cancel` 的返回口径已冻结：`cancel_session` 为真 → `202 {"cancelled": true}`；假 → `200 {"cancelled": false}`；无句柄但活登记命中 → 走 `cancel_child` 的 `202` | `cli/host.py:900-915` |

**结论**：级联要的通道（`cancel_child`）与要的筛选（`roster_root`）都已存在，缺的只是 `cancel_session` 里的那一次遍历与一条把行为钉住的规格。

## 3. 语义：形状、默认值、边界、错误

### 3.1 谁被级联

| 面 | 值 |
|---|---|
| 触发条件 | `handle.status == SESSION_RUNNING` 且 `handle.cancel is not None`（即 `cancel_session` 本来就会返回 `True` 的那一支） |
| 命中集合 | `state.children` 里 `entry.roster_root == handle.log.session_id` 的全部条目（与 `roster_of` / `stop_members` 同一谓词） |
| 对每个命中做 | `cancel_child`：只 `entry.cancel.set()`，不等待、不摘条目、不写记录 |
| 根空闲（无轮在跑） | **不级联**：`cancel_session` 在置位之前就返回 `False`，成员一个都不碰 |
| 别的根的成员 / 普通 subagent / 成员自己 | 不命中（`roster_root` 不相等或为 `None`） |
| 根会话本身 | 行为不变：`202`、写 `error/abort` → `step/end(ABORTED)` → `turn/end(ABORTED)`、回到 `idle`、**不结束会话** |
| `interrupt_agent` | 行为不变：只命中发送方 roster 里的那一个目标（`host.py:1206-1225`） |

### 3.2 取消路径与收尾路径的分工

- **取消面只置位**：`cancel_session` 是同步函数，`POST /cancel` 的 `202` 在成员收尾之前返回。级联不 `await` 任何东西，不新建任务。
- **收尾仍由成员自己完成**：成员的 `run_session_env` 看到取消位 → 当前轮 `ABORTED` → 轮边界不取团队消息（`cancel.is_set()` → `message = None`）→ `wait_team_message` 立刻返回 `None` → 写 `session/end(ABORTED)` → `child_finished` 摘活条目、写索引 `ended`。
- **等待是另一条路径的事**：`stop_members`（根收尾 / `DELETE`）与 `team_stop` 才等待；本 change 不把等待加进取消面。

### 3.3 默认值与边界

- 不新增开关、常量或配置项；超时上限沿用既有 `MEMBER_STOP_TIMEOUT_SECONDS = 30.0`（只被 `stop_members` / `team_stop` 用）。
- **返回时刻**：`202` 不因级联延后（同步置位是内存写）；成员写出 `session/end` 的时刻**晚于** `202`，这是 A 案的确定性代价，判据用轮询 + 硬上限等它，不用 `sleep` 猜。
- **幂等**：成员已被 `interrupt_agent` 置过位时再置一次是空操作（`asyncio.Event.set` 幂等）。
- **无递归**：`cancel_child` 不回调用 `cancel_session`，级联不会沿父链向上或向下扩散。
- **根句柄缺失时**（`stop_members` 的退化路径）：成员照常置位，然后**立即返回、不等待**——没有 `member_tasks` 可等，等也没意义。

### 3.4 错误语义

零新增。级联不产生任何结果词：成员收尾的 `session/end(ABORTED)` 与 `team_stop` 产生的完全同形（同词、同字段），不新增事件类型。

## 4. 接线点（文件:行，基线 `exp/agent-team-0.1.5@e121807`）

| 文件 | 位置 | 改动 |
|---|---|---|
| `src/mini_harness/session/host.py` | `:653-674` `stop_members` | 5 行遍历换成 `cancel_members(...)`；注释补「与取消面同一筛选口径」「根句柄缺失只置位不等待」 |
| `src/mini_harness/session/host.py` | 新 `cancel_members`（紧随 `stop_members` 之后） | 「命中哪些成员」的唯一实现：按 `roster_root` 逐个 `cancel_child` |
| `src/mini_harness/session/host.py` | `:1697-1711` `cancel_session` | 置自身取消位之后、塌 future 之前，级联 `cancel_members`；docstring 写清 A 案与「只置位、不等待」 |
| `tests/test_team_cancel_propagation.py` | 新 | C1 / C1b / C2 / C3 / C4 / C5 六组判据（C6 是门禁，不单立用例） |
| `openspec/changes/agent-team-cancel-propagation/specs/**` | 新 | `host-api` / `subagent-delegation` 两份 ADDED delta |
| `docs/verification/agent-team-cancel-propagation-*.md` | 新 | UAT 骨架（propose 立）、变异、真实端点 |

## 5. seam 与测试策略

不新增缝：

- **seam ⑥（宿主 HTTP 面）**：`HostServer._application` + `aiohttp.test_utils.TestClient` 跑真实路由与中间件，钉 `POST /cancel` 的状态码与正文、`GET /sessions` 的 `status`。与 `tests/test_host_heartbeat.py` / `test_team_restart_semantics.py` 同手法。
- **seam ⑦（委派与目标）**：`team_spawn` / `interrupt_agent` / `list_agents` 经 `dispatch_call` 直跑；成员的后台生命周期用真实 `run_session_env` 任务，不 mock。
- **单元级（C4）**：`stop_members` 的退化路径在 HTTP 层不可达（`DELETE` 需要句柄，`close_session` 本来就是「有句柄」才走到这里），所以判据落在 `stop_members(state, root_session_id=…)` 直调——`asyncio.wait_for(..., 1.0)` 断言它立即返回。

**「根轮在跑」怎么造**：根会话的 fixture 首条是一个 `bash` 慢命令（与 `tests/test_cli_host.py::_slow_fixture` 同手法），轮停在工具执行上；成员共用父的 `Provider` 实例（`tools/subagent.py:250`），所以 fixture 里放**多条同形的慢命令**，根与两个成员各取一条，谁先取都一样。成员被取消时 `process_containment` 会收掉子进程，判据不会真的等满慢命令的时长。

## 6. 与既有取消面 / `cancel_child` 路径的冲突检查（任务卡要求）

| 既有语义 | 是否冲突 | 处理 |
|---|---|---|
| `host-api`「取消只结束当前轮」，且「会话 MUST NOT 因此结束」 | **不冲突**：级联结束的是成员的**会话**（它们是一次性的后台会话），根会话仍回到 `idle` | 规格把这条写进新 Requirement 的正文，不改旧 Requirement |
| `host-api`「取消 MUST NOT 清空队列」 | 不冲突 | 不动队列 |
| `cli/host.py:909` 对**成员 id** 的 `cancel_child` 分支 | 不冲突：那条分支只命中一个成员，不走 `cancel_session` | 不改 |
| `HostTeamChannel.interrupt` 的单目标语义 | 不冲突：`interrupt` 直接调 `cancel_child`，不经过 `cancel_session` | 判据 C3 作防回归 |
| `stop_members` 的三条既有调用点（根自然收尾 / `DELETE` / 关机） | 不冲突：抽 `cancel_members` 只是把同一段遍历搬到一处，等待部分一字不动 | 规格「根会话收尾回收其 roster」不改，只在它相邻处补一条「取消面的级联只置位不等待」 |
| `MEMBER_STOP_TIMEOUT_SECONDS` | 不冲突：取消面不用它；判据用它当等待硬上限 | 不改常量 |

## 7. 已知缺口与不做的事

1. **取消返回不保证成员已收尾**：`202` 之后成员仍在写 `session/end`。要同步等收尾就得把 `cancel_session` 变成协程并改端点映射，`cli/host.py` 在白名单外——不做（记为 A 案代价）。
2. **不做空闲回收**（BL-03）：取消只影响「正在跑」的那一支，`idle` 成员在根空闲时一个都不碰。
3. **不做成员级联的进度上报**：不写新事件、不加读面键。
4. **已收尾根会话的取消面仍 `404`**（BL-04 design §6 已记的既有不一致）：本 change 不碰。

## 8. 判据的坏法清单（每个 Scenario 先列「怎么把它做坏」）

| 坏法 | 被哪条判据钉住 |
|---|---|
| 删掉 `cancel_session` 里的级联循环 | C1（成员不会写 `session/end`，`children` 不归零） |
| 级联条件放宽成「所有 `children`」，不按 `roster_root` 过滤 | C1b（第二个根的成员 `last_seq` 会变） |
| 根空闲时也级联（把级联挪到 `return False` 之前） | C2（`200 {"cancelled": false}` 且成员日志零写入） |
| 级联改成 `await` 等待成员收尾 | C1 的 `202` 时刻断言（响应在成员 `session/end` 之前回来） |
| 把成员的 `session/end` 写成 `MODEL_COMPLETED` | C1 的 `stop_reason == "ABORTED"` |
| 让 `interrupt_agent` 也级联到全 roster | C3（另外两个成员 `last_seq` / `status` 不变） |
| 收尾后不摘条目，留 `running` 残留 | C1 的 `children` 归零与 `GET /sessions` 的 `ended` |
| 顺手在 `session/start` 加键 / 新造 `team/*` 事件 | C5 |
| `stop_members` 在没有根句柄时也去等（退化成超时） | C4 的 `wait_for(..., 1.0)` |

## 9. 规模估算与切段

| 文件 | 实际改动行 |
|---|---|
| `src/mini_harness/session/host.py` | +23 −7（含注释） |
| `tests/test_team_cancel_propagation.py` | +370 |
| `openspec/changes/agent-team-cancel-propagation/**` | +345 |
| `docs/verification/agent-team-cancel-propagation-*.md` | +116（含 UAT 骨架） |

**代码与测试合计 400 行**（23+7+370），正好落在「单 PR ≤400 改动行且 ≤20 文件」的上限上（文件数 11），不拆段。
判据文件为了进这个预算做过两轮收缩：去掉只用一次的助手、把两行注释压成一行、把请求头收成一个常量——断言一条没减。
收尾时为了杀死 M3（根空闲也级联）与消除「失败路径让 pytest 收尾干等」，C2 加静默窗口、收尾统一走 `_cleanup`，这两处是**判据强度**的净增，不是放宽。

## 10. 与既有规格的关系

- `openspec/specs/host-api/spec.md`：**ADDED**「取消根轮级联成员」——「取消只结束当前轮」只说根会话自己，没有一句写成员。
- `openspec/specs/subagent-delegation/spec.md`：**ADDED**「取消与收尾共用一份 roster 筛选」——既有「根会话收尾回收其 roster」只写收尾路径，没写取消路径，也没写根句柄缺失时的退化语义。
- `openspec/specs/event-log`、`session`、`context-budget`、`fences`、`file-tools` 均**不改**：不新增事件、不改读面键。
- **不新增 ADR**：三条判据（难回退 / 无上下文会困惑 / 真实取舍）不同时成立——回退就是恢复这 5 行遍历，行为逐点回到「只停根轮」；取舍（A vs B）已由人裁并写进规格与任务卡。
