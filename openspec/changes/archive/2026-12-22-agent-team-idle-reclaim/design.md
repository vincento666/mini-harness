# agent-team-idle-reclaim：design

## 1. 范围与分层

改动只落在三处写侧 + 一处判据：

- **配置层**（`src/mini_harness/config/assembly.py`）：新增 `build_team_idle_timeout`，并把 `idle_timeout_seconds` 加进 `[team]` 的**已知键字面量**（契约缺口 D-1，见 §7）。
- **设置面**（`src/mini_harness/loop/settings.py` + `src/mini_harness/session/assembly.py`）：`SessionSettings.team_idle_seconds: float = 0.0`；装配点把它填进 `SessionSettings(...)`。
- **等待面**（`src/mini_harness/loop/turn_loop.py`）：`wait_team_message` 增加 `timeout` 参数与单调时钟死线；调用点传 `env.settings.team_idle_seconds`。
- **判据**（`tests/test_team_idle_reclaim.py`，新）。

零改动：`session/host.py`（只读核对）、`tools/**`（含 `subagent.py` 的 `_run_member`）、`events/**`、`cli/host.py`、`components.py`、`protocol`（仍 `1`）。

## 2. 现状（measured，均在 `7b8e3eb` 读代码或实跑核过）

| # | 事实 | 赋值点 |
|---|---|---|
| 1 | `wait_team_message(env, cancel)` 是 `while not cancel.is_set()` 的无超时轮询；步长 `MEMBER_POLL_SECONDS = 0.02` | `loop/turn_loop.py:2027-2038`、`:2024` |
| 2 | 调用点：轮收尾 → 停轮判定 → 先 `take_team_message`，成员再阻塞等 | `loop/turn_loop.py:2082-2089` |
| 3 | 等到 `None` 之后走既有 `break` → `end_session(stop_reason=turn.stop_reason, steps=steps)` | `loop/turn_loop.py:2086-2089`、`:2114` |
| 4 | 额度归还与摘句柄在 `_run_member` 的 `finally`：`active -= 1`、`member_tasks.pop`、`on_child_finished(env)` | `tools/subagent.py:352-360` |
| 5 | 宿主侧接线：`child_finished` → `notify_lead`（给 Lead 一条完成通知）→ `drop_child` → `register_child_session`（写索引 `ended`） | `session/host.py:596-610`、`:635-650`、`:556-562` |
| 6 | 成员身份判定只有一处：`env.settings.team_member_name is not None` | `loop/turn_loop.py:2063`、`loop/settings.py:160` |
| 7 | `[team]` 的未知键闸门在 `build_team_budget` 里，允许集合是字面量 `{"budget", "enabled"}` | `config/assembly.py:253` |
| 8 | `session/start.payload` 是**显式键字典**，不是从 `SessionSettings` 反射生成 → 新增设置字段不会漏进 payload | `loop/turn_loop.py:1190-1215` |
| 9 | **实跑**：一个 `idle` 成员被置取消位后，子日志末条是 `session/end` 且 `stop_reason == "MODEL_COMPLETED"`（= 它最后一轮 `turn/end` 的词），不是 `ABORTED` | 本会话 probe（基线 `7b8e3eb`，成员 fixture 单条 `stop`） |

**结论**：回收不需要新路径。缺的只有「等待循环的死线」与「死线从哪来」两项。

## 3. 语义：形状、默认值、边界、错误

### 3.1 形状

| 面 | 值 |
|---|---|
| 配置键 | `[team] idle_timeout_seconds`，浮点秒；`0` = 关闭 |
| 设置字段 | `SessionSettings.team_idle_seconds: float = 0.0`（进程内、进程间都不落盘） |
| 函数签名 | `wait_team_message(env, cancel, timeout: float = 0.0)` |
| 截止方式 | `time.monotonic() + timeout` 的死线；每轮轮询前判一次 |
| 到点返回 | `None`（与「取消」同一个返回值，调用点无需分支） |
| 终态 | 走既有 `break` → `end_session(stop_reason=turn.stop_reason, …)` |

### 3.2 默认值与等价性

- **默认 `0.0`**：`timeout <= 0` 时**不建死线**，循环体与今天逐点相同（取件 → 睡 `MEMBER_POLL_SECONDS` → 再看取消位）。等价性由判据 I2 的静默窗口钉住，不由代码审阅背书。
- **成员继承**：`_child_settings` 用 `replace(parent, …)`（`tools/subagent.py:156-170`），`team_idle_seconds` 自动随父；普通 `subagent`（非成员）也继承这个值，但它的 `run_session_env` 不会走到 `wait_team_message`（`member` 为假，`:2063`、`:2083`），所以行为不变。
- **谁被回收**：只有「成员身份为真 + 停轮判定不是 `continue` + 取消位未置位 + Inbox 空」的那一支（`:2076-2089`）。根会话没有这一支。

### 3.3 边界

| 情形 | 行为 |
|---|---|
| `timeout` 恰好落在两次轮询之间 | 下一次轮询前判死线，最多多等一个 `MEMBER_POLL_SECONDS`（0.02 s）才返回 | 
| 死线与「消息到达」同时 | 先取件后判死线：**消息优先**（取到就返回它，不回收） |
| 死线与「取消」同时 | 循环条件 `while not cancel.is_set()` 在取件之前判 → **取消优先**；两条路都返回 `None`，终态词都取最后一轮 `stop_reason`，`session/end` 只写一次 |
| `TEAM_BUDGET_EXCEEDED` | 在 `:2077-2079` 就已经 `break`，不进等待，回收不参与 |
| 成员在 `running`（有轮在跑） | 死线不参与：`wait_team_message` 只在轮边界被调用 |
| `timeout` 为负数或非有限值（`nan` / `inf`） | 配置层拒掉（`CONFIG_INVALID_VALUE`）：`nan` 会让 `timeout <= 0` 与死线比较都为假，死线永不成立 → 功能静默退化成关闭，所以它是配置错误而不是「跑着看」；运行期把 `<= 0` 一律当关闭 |

### 3.4 错误语义

零新增词。超时不是错误：它只是让成员按它**最后一轮自己的** `stop_reason` 收尾，与 `team_stop` 对 `idle` 成员的收尾逐字段同形（`session/end` 的键集合仍是 `["steps", "stop_reason"]`）。

配置错误沿用既有口径：类型不对 / 负数 → `CONFIG_INVALID_VALUE`；未知键 → `CONFIG_UNKNOWN_KEY`（都不创建日志、退出码 2）。

## 4. 接线点（文件:行，基线 `7b8e3eb`）

| 文件 | 位置 | 改动 |
|---|---|---|
| `src/mini_harness/config/assembly.py` | 新 `build_team_idle_timeout`（紧随 `build_team_budget`） | `None` / 缺键 → `0.0`；`bool` / 非数字 / 负数 → `CONFIG_INVALID_VALUE`；`int` / `float` → `float` |
| `src/mini_harness/config/assembly.py` | `:253` `build_team_budget` 的已知键字面量 | 加 `"idle_timeout_seconds"`（**契约缺口 D-1**，只此一处、一行） |
| `src/mini_harness/loop/settings.py` | `SessionSettings`（`:154` 的 `team_budget` 之后） | `team_idle_seconds: float = 0.0` + 一句注释 |
| `src/mini_harness/session/assembly.py` | `:365-370` 之后 | 调 `build_team_idle_timeout(layered.team)`，失败映射 `INVALID_ARGUMENT` |
| `src/mini_harness/session/assembly.py` | `:499-527` `SessionSettings(...)` | 加 `team_idle_seconds=team_idle` |
| `src/mini_harness/loop/turn_loop.py` | `:2027-2038` `wait_team_message` | 加 `timeout` 参数 + 死线判定；docstring 写清「0 = 关闭、取消优先、消息优先」 |
| `src/mini_harness/loop/turn_loop.py` | `:2085` 调用点 | 传 `env.settings.team_idle_seconds` |
| `tests/test_team_idle_reclaim.py` | 新 | I1–I5 + 配置解析 + 形状 |
| `openspec/changes/agent-team-idle-reclaim/specs/**` | 新 | `subagent-delegation` 两条 MODIFIED、`config-layering` 一条 MODIFIED |
| `docs/verification/agent-team-idle-reclaim-{uat,mutation}.md` | 新 | UAT 骨架（propose 立）、变异记录 |

## 5. seam 与测试策略

不新增缝：

- **seam ⑦（委派与目标）**：`team_spawn` 经 `dispatch_call` 直跑，成员用真实 `run_session_env` 后台任务，不 mock；配置从 `mini.config.toml`（`AssemblyRequest.config` 显式给）读到 `SessionSettings`，走真实配置链路。
- **seam ⑥（宿主 HTTP 面）**：`HostServer._application` + `aiohttp.test_utils.TestClient` 跑真实 `GET /sessions`，钉回收后的 `status == "ended"`。
- **单元级**：`build_team_idle_timeout` 的取值域（缺省 / 0 / 正数 / 负数 / bool / 字符串）与 `wait_team_message` 的三条时间语义（0 = 不返回、到点返回 None、消息优先）。

**「等一段时间证明没发生」怎么写**：照 BL-05 的教训，判「没发生」用**静默窗口**（每 0.02 s 采样、累计 3 s），不用单次观测；判「发生了」用轮询 + 硬上限（≤5N），不用固定 `sleep` 猜时刻。

## 6. 与既有规格 / 语义的冲突检查

| 既有语义 | 是否冲突 | 处理 |
|---|---|---|
| `subagent-delegation`「v1 的回收路径 SHALL 只有三条… MUST NOT 用定时器自动回收 `idle` 成员」 | **冲突（本 change 的目的）** | MODIFIED：回收路径加第 4 条「配置了空闲上限时成员自己按上限收尾」；仍 MUST NOT 有任何后台定时器 |
| `subagent-delegation`「`cancel` 已置位时 MUST NOT 等待」 | 不冲突 | 循环条件不动，取消仍在取件之前判定 |
| `subagent-delegation`「`TEAM_BUDGET_EXCEEDED` MUST 按停轮理由收尾」 | 不冲突 | 那条 `break` 在等待之前，回收不参与 |
| `subagent-delegation`「空闲不随时间改变状态」Scenario | **冲突（本 change 的目的）** | MODIFIED 的正文补「未配置上限（默认）时」这个前提，Scenario 保留为默认态判据 |
| `config-layering`「`[team]` 段 SHALL 继续只接受 `enabled` 与 `budget`」 | **冲突** | MODIFIED：加 `idle_timeout_seconds`（浮点）；`presets` / `max_members` 之类仍 `CONFIG_UNKNOWN_KEY` |
| `host-api` 读面十键 / `GET /sessions` 形状 | 不冲突 | 只改会话终态与活表，不加键 |
| BL-04 重启语义、BL-05 取消传播 | 不冲突 | 不碰取消面与收尾等待；回收走的是成员自己的协程 |

## 7. 契约缺口（实测推翻任务卡假设，报到人裁）

### D-1 `[team]` 新键必然要动 `build_team_budget` 的一行字面量

- 卡上写：`[team] enabled` 由 `build_team_enabled` 读、**不校验未知键**，因此新键可以「只新增 `build_team_idle_timeout`，不得改 `build_team_budget`」。
- 实测：`[team]` 的未知键闸门**不在** `build_team_enabled` 里，而在 `build_team_budget`（`config/assembly.py:253`：`set(raw) - {"budget", "enabled"}`）。不碰它，`[team] idle_timeout_seconds` 会在会话开始前以 `CONFIG_UNKNOWN_KEY` 失败，功能不可用。
- 处置：只把 `"idle_timeout_seconds"` 加进那个**字面量集合**，预算解析代码一行不动；补判据证明别的未知键仍被拒（`[team] max_members = 2` 仍 `CONFIG_UNKNOWN_KEY`，与 `config-layering` 的既有 Scenario 一致）。语义上这是「新增键必须登记」的必然动作，不是预算语义变更。**若人判为越界，回滚只需删这一个词**。

### D-2 任务卡 I5 期望的 `ABORTED` 与基线实测矛盾

- 卡上写：同时置取消位与超时 → `session/end.stop_reason == "ABORTED"`。
- 实测（§2 第 9 条）：`idle` 成员被置取消位后，`session/end.stop_reason` 是它**最后一轮**的 `turn/end.stop_reason`（`MODEL_COMPLETED`），不是 `ABORTED`。`ABORTED` 只出现在「取消落在轮中间」的那条路径（BL-05 的 C1）；`idle` 成员本来就没有在跑的轮可打断。
- 让 I5 成立只有两条路，都越界：① 新增 `IDLE_TIMEOUT` / 给等待期取消改写成 `ABORTED`——前者是 L3 新词，后者改 BL-04 / BL-05 已验收的冻结语义（`team_stop` 对 `idle` 成员的终态会跟着变）。
- 处置：判据按**实测语义**写「取消优先」= ① 取消后不等到 `N` 就收尾；② `session/end` **恰一条**；③ 词 == 该成员最后一轮 `turn/end.stop_reason`（与 `team_stop` 路径逐字段同形）。这三条能杀死「超时路径写专用词」「二次 `end_session`」两种坏法，正是 I5 想钉的东西。

## 8. 判据的坏法清单（每个 Scenario 先列「怎么把它做坏」）

| 坏法 | 被哪条判据钉住 |
|---|---|
| 忽略 `timeout` 参数（恢复无限等待） | I1（成员永不 `session/end`） |
| 默认值从 `0` 改成任意正数 | I2（默认态 3 s 静默窗口内出现 `session/end` / `last_seq` 变化） |
| 超时路径写「回收专用」`stop_reason` | I4（词 ≠ 最后一轮 `turn/end` 的词）、I5（与 `team_stop` 路径不同形） |
| 超时后来一次额外 `end_session`（二次收尾） | I5（`session/end` 恰一条） |
| 死线判定放到取件之前，把「恰好到达的消息」丢掉 | **无判据**：I3 的消息在死线之前 0.4 s 到达，把判定挪到取件之前仍全绿；靠审阅 + UAT 记录的覆盖缺口（本 change 的 UAT 缺口记录（不可确定性验证））兜住，不假装被杀死 |
| 死线按轮询次数推算（`poll * 15`）而不是单调时钟 | 判据不直接钉（时间抖动下等价），列为可接受简化 |
| 用后台定时器扫 `state.children` 回收 | I1 的「Lead 收到恰一条收尾通知」与 I2 的「默认态零变化」共同钉住（定时器实现要么不通知、要么在默认态也动） |
| 把 `team_idle_seconds` 写进 `session/start` | I7 形状判据（根 `session/start` 键集合 == `ROOT_START_KEYS`） |
| 顺手放宽 `[team]` 的未知键闸门 | 配置判据（`[team] max_members = 2` 仍 `CONFIG_UNKNOWN_KEY`） |

## 9. 规模（实测，`git diff --numstat 7b8e3eb -- src tests`）

| 文件 | 实际改动行 |
|---|---|
| `src/mini_harness/config/__init__.py` | +2 |
| `src/mini_harness/config/assembly.py` | +18 −1 |
| `src/mini_harness/loop/settings.py` | +2 |
| `src/mini_harness/loop/turn_loop.py` | +13 −3 |
| `src/mini_harness/session/assembly.py` | +5 |
| `tests/test_team_idle_reclaim.py` | +356 |
| `openspec/changes/agent-team-idle-reclaim/**` 与 `docs/verification/agent-team-idle-reclaim-{uat,mutation}.md` | 另计（不进代码预算） |

**代码 + 测试 = 396 insertions + 4 deletions = 400 改动行 / 6 个文件**（全部 13 个文件），正好落在单 PR ≤400 改动行、≤20 文件的上限上，不拆段。为进这个预算，判据文件与两处注释做过一轮收缩：删掉只用一次的助手、把两行注释压成一行——断言一条没减。


## 10. 与既有规格的关系

- `openspec/specs/subagent-delegation/spec.md`：**MODIFIED** 两条——「成员在轮之间停在 idle 并等消息」（加空闲上限与「0 = 关闭」）与「根会话收尾回收其 roster」（回收路径从三条变四条，仍无后台定时器）。
- `openspec/specs/config-layering/spec.md`：**MODIFIED** 一条——`[team]` 的键表加 `idle_timeout_seconds`。
- `host-api` / `event-log` / `session` / `fences` 不改：不加读面键、不加事件、不改 `session/start`。
- **不新增 ADR**：三条判据（难回退 / 无上下文会困惑 / 真实取舍）不同时成立——回退就是删 `[team] idle_timeout_seconds` 回到关闭态；D-1 / D-2 的取舍已写在 §7 与规格里。
