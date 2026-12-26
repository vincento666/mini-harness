# team-write-scope-lease：design

## 1. 范围与分层

改动只落在两层：

- **会话账本层**（`src/mini_harness/session/`）：租约表本体、父子身份、宿主共享一张表的装配。
- **工具管线层**（`src/mini_harness/tools/`）：执行前获取、`finally` 释放、冲突落成既有结果词。

**内核循环 `src/mini_harness/loop/` 零改动**，`tools/file_tools.py` 零改动，`tools/registry.py` 的结果词表零改动，事件词表与 `error/fence` 的 `code` 词表零改动，`protocol` 仍为 `1`。这是本 change 的硬边界：租约是「管线里的互斥」，不是围栏的第四条轴，也不是工具自己的能力。

## 2. 机制：谁在何时做什么

| 时点 | 谁 | 做什么 |
|---|---|---|
| 装配 | `session/host.py:_session_env` | 宿主进程给所有根会话注入**同一张** `WriteLeaseTable`（跨根会话互斥） |
| 装配 | `tools/subagent.py` 的 `spawn` | 子会话拿到**父的那张**表（同树共享）；`DelegationState.active` 仍是每父一份 |
| 装配 | `cli/main.py`、`loop/turn_loop.py` | 不传即为 `DelegationState` 的默认新表：一个进程一个会话，天然够用 |
| 派发 | `tools/fences.py:from_settings` | 把 `session.delegation.leases` 挂到 `DispatchContext.leases`（无会话即 `None`） |
| 执行前 | `tools/dispatch.py` | 围栏与 approval 都通过后、`definition.run` 之前 `acquire` |
| 执行后 | `tools/dispatch.py` | 同一个 `finally` 里 `release`（成功、结果词失败、`OSError`、`TimeoutError`、`CancelledError` 都覆盖） |

**不做的事**：不在 `read`/`glob`/`grep` 上取锁（读不互斥）；不在 `judge_fence` 里判租约（围栏两条轴不被稀释）；不在工具实现里判租约（工具仍是纯能力，`write_file` / `edit_file` 一行不改）；不落任何事件。

## 3. 语义：形状、默认值、边界、错误

### 3.1 键与粒度

- 键 = `path_key(context.workspace, raw_path)`（`tools/fences.py:143`），即 realpath + 大小写折叠后的绝对路径。文件级；目录不租（`write` 建目录时目录本身不持有租约）。
- 复用 `path_key` 而不是 `resolve_target`：前者解析符号链接与 `..`，两种写法指向同一文件时必是同一把锁。

### 3.2 租约记录

```python
@dataclass
class WriteLease:
    owner: str                     # 持有者 session_id
    parent: str | None             # 持有者的父 session_id（深度 0 为 None）
    tool: str                      # 记账用：'write' / 'edit'，只进拒绝文案
    expires_at: float              # 持有上限（兜底）
    released: asyncio.Event        # 唤醒等待者
```

表是 `dict[path_key, WriteLease]`，进程内、单事件循环、无锁。**不入日志**（不变量 A 的例外不新增：租约不是「事实」，它是可重建的执行期协调状态，照 `goal_runtime` 的「进程内、不落盘」先例）。

### 3.3 获取规则（`acquire` 返回三选一）

给定请求者 `owner`、`parent`、路径 `path`：

| 表中状态 | 结果 |
|---|---|
| 无租约，或已有租约 `expires_at <= now`（过期兜底） | **获准**：写入新租约 |
| 持有者 `owner` 与请求者相同 | **获准**（重入，刷新 `expires_at`，不计数） |
| 持有者的 `parent == 请求者 owner`（请求者是持有者的直接父会话） | **抢占获准**：作废原租约（`released.set()`），写入请求者的租约。与普通获准一样返回 `None`——抢占不单独返回值，也不产生文案 |
| 其余（兄弟、子请求直接父、不同树） | **有界等待**：按 `_LEASE_POLL_SECONDS`（0.05 s）分片轮询，每片重判「是否已释放 / 是否已过期」；过期立即接管、不睡满上限。到 `LEASE_WAIT_SECONDS` 仍不可用 → **拒绝**，`holder=<持有者>` |

- **抢占的可观察后果是「父不必等」**，不是「子被永久拉黑」：持有期只有一次调用，所以子被抢占后，它下一次对同一路径的写会在父释放后正常获准。判据因此钉「父的写耗时远小于 `LEASE_WAIT_SECONDS` 且结果为 `OK`」，不要写成「子的后续写必被拒」——那是误读。
- 子请求直接父持有的路径：只等待、不抢占（父的轮次是子成员的发起者，且它的结果必须返回；让子把它顶掉会让父的写静默失败）。
- 深度上限是 `MAX_DEPTH = 1`（`session/delegation.py:14`），父子链最多一跳，所以只记 `parent` 一个字段；若将来放宽深度，规则按 `parent` 逐级上溯、记录改为 `ancestors: tuple[str, ...]`（本次不实现）。
- 重入不计数：同一会话在一次调用内只会进一次，计数没有第二个观察者。
- **排队者不会睡满上限**：等待不是一次性 `wait_for(..., remaining)`，而是按 0.05 s 分片轮询；每一片结束都回到循环顶部重判，因此租约在等待期间过期会被立即接管（spec「过期兜底可被接管」），而不是等到 `LEASE_WAIT_SECONDS` 才被拒。0.05 s 是内部常量，不开放配置。

### 3.4 默认值与常量

| 常量 | 值 | 位置 | 语义 |
|---|---|---|---|
| `LEASE_WAIT_SECONDS` | `5.0` | `session/delegation.py` | 冲突时的有界等待上限；超时即结果词 |
| `LEASE_HOLD_SECONDS` | `60.0` | 同上 | 单次持有上限（兜底）；正常路径永不触发，因为释放写在 `finally` |

不进 `pyproject.toml`、不开 CLI flag、不进配置层：**不加没被要求过的可配置性**。两个值都是模块常量，测试用 `monkeypatch` 钉小值（照 `max_active` 的既有手法）。

### 3.5 释放与失效

- **释放**：`dispatch` 的 `finally` 里 `release(path, owner)`；只释放自己持有的那一条，别人的不动（防止误放）。
- **失效**：`expires_at` 到期即视为不存在，被下一个请求者接管；原持有者的那次调用已在执行中，不再被拦（**不做 fencing token**，理由见下）。
- **不做会话级兜底清账**：因为持有期就是一次调用，`finally` 已覆盖取消与异常；为「会话结束」再写一次清账是**不可达分支**。这是刻意不做，不是遗漏。

### 3.6 错误语义

- 拒绝时产出 `ToolResult(outcome="DENIED_BY_FENCE", content=...)`，`fence_code` 保持 `None`。`loop/turn_loop.py:564` 与 `:592` 只在 `fence_code is not None` 时写 `error/fence` 并 `stop`，因此：**没有 `error/fence`、不终止回合、退出码不变（不是 3）**。
- 文案（模型看得到）：`文件 {相对路径} 正被会话 {owner 前 8 位} 写入，等待 {n} 秒后仍未释放；稍后重试或换别的文件。`（抢占不产生文案——抢占是获准。）
- 词表：`ToolOutcome`（`tools/registry.py:39`）与 `FenceCode`（`tools/fences.py:22`）都**零新增**。语义分叉（同一个词两种收尾）写进 `docs/adr/0076-write-scope-lease-in-process.md` 与 fences 的 MODIFIED delta。

## 4. 接线点（文件:行 + 符号，行号以 `exp/agent-team-0.1.5@7df16aa` 为准）

> **重锚记录（tasks 0.2）**：propose 时行号写在 `main@dd45448` 上；apply 前已在 `exp/agent-team-0.1.5@7df16aa` 上按符号逐处重定位。基线漂移两处，均不改变定案：① `tools/subagent.py` 把 `child_env = SessionEnv(...)` 收进了 `_prepare`（`spawn` 与 `spawn_member` 共用），表格按 `_prepare` 记；② `session/host.py` 的 `_session_env(prepared)` 只有一个入参，两个调用点（新建 `:1339`、恢复 `:1855`）都要把宿主那张表传进去。

| 文件 | 位置（exp 基线） | 改动 | 行数量级 |
|---|---|---|---|
| `src/mini_harness/session/delegation.py` | `:23-38` `DelegationState` | 加字段 `leases: WriteLeaseTable = field(default_factory=WriteLeaseTable)`；新增 `WriteLease`、`WriteLeaseTable`（`acquire` / `release` / 两个常量） | +70 |
| `src/mini_harness/tools/fences.py` | `:62-125` `DispatchContext` / `from_settings` | 加字段 `leases: WriteLeaseTable \| None = None`；`from_settings` 里从 `session.delegation.leases` 取值 | +8 |
| `src/mini_harness/tools/dispatch.py` | `:149` `stages("guard")` 之后、`:190` `stages("execute")` 之前（approval 段 `:161-188` 之后） | 获取：仅当 `mutates and args.target_path() is not None and context.leases is not None`；拒绝即 `finished(DispatchOutcome(ToolResult("DENIED_BY_FENCE", 文案)))` | +12 |
| `src/mini_harness/tools/dispatch.py` | `:190-238` 执行段（含 5 个 `except`） | `try/finally` 包住 `definition.run`，`finally` 里释放 | +6 |
| `src/mini_harness/tools/subagent.py` | `:193` 取父账本；`:249-260` `child_env = SessionEnv(...)`（在 `_prepare` 内） | 传 `delegation=DelegationState(leases=parent.delegation.leases)` | +1 |
| `src/mini_harness/session/host.py` | `:1078-1104` `HostState.__init__` | `self.leases = WriteLeaseTable()` | +2 |
| `src/mini_harness/session/host.py` | `:1251-1258` `_session_env`、调用点 `:1339` / `:1855` | `delegation=DelegationState(leases=state.leases)` | +3 |
| `src/mini_harness/loop/turn_loop.py` | `:238` `SessionEnv.delegation`、`:430` `DispatchContext.from_settings(...)` | **零改动**：`DelegationState` 已是 `SessionEnv` 字段，`from_settings(session=session)` 已把会话传进来 | 0 |
| `src/mini_harness/tools/file_tools.py` | `:139-153` `write_file`、`:156-190` `edit_file`、`:284-299` 两个定义 | **零改动**：必须持租的写路径由管线保证，工具不感知租约 | 0 |
| `src/mini_harness/tools/registry.py` `:39`、`tools/fences.py:22-28` | `ToolOutcome` / `FenceCode` | **零改动**（复用 `DENIED_BY_FENCE`） | 0 |

**哪些写路径必须持租**：`write` 与 `edit`——它们是仅有的「带 `target_path()` 且 `mutates()` 为真」的内置工具（`file_tools.py:284-299`）。`read`/`glob`/`grep` 的 `mutates=False`，不取锁；`bash` 的 `target_path()` 返回 `None`，跳过；`memory` / `memory_write_topic` / `goal` / `todo` / `present` 的目标不是工作区路径（或 `target_path()` 为 `None`），跳过。

`dispatch.py:107` 的 `mutates = definition.mutates and args.mutates()` 已是唯一「这次调用会不会改动」的判据，租约直接用它的结果，不另造判据。

## 5. seam 与测试策略

只用既有的两个缝，不新增缝：

- **seam ②（工具注册与管线）**：`tests/test_write_scope_lease.py`（新）。用真实的 `file_tool_definitions()` 与 `dispatch_tool_call`，注入两个共享一张表的 `DispatchContext`，用 `asyncio.gather` 造真并发。判据钉 `tool/result.outcome`、文件最终内容、以及「没有 `error/fence`」。
- **seam ⑦（委派与目标）**：`tests/test_subagent.py` 追加 1–2 条。判据钉「子会话与父共用一张表」的外部可观察后果：父的写在飞时子的同路径写得到 `DENIED_BY_FENCE`（而不是各写各的）。
- **宿主层**（seam ⑥ 的既有宿主测试面）：`tests/test_host_tool_gating.py` 追加一条：两个根会话经由宿主共享表互斥。
- **不写 CLI 黑盒（seam ⑥）用例**：单会话串行派发没有第二个写者，冲突不可达（教训：不为不可达路径造测试）。

## 6. 已知缺口与不做的事

1. **`bash` 不受租约约束**（无目标路径，无法枚举命令会写哪些文件）。`bash` 与 `write` 混写同一文件时仍可能丢失更新；`--os-write-deny` 只管「能不能写」，不管「谁在写」。这是本 change 明确接受的缺口。
2. **跨进程 / 跨机不互斥**：表随进程消失，不写锁文件、不做 OS 级强制（与「围栏不做 OS 级强制」同一条边界）。
3. **不做 fencing token**：`expires_at` 兜底到期后被接管时，原持有者正在执行的那次写不会被拦；要拦就得在写前后各校验一次令牌，属细粒度冲突控制，本期不做。
4. **跨调用的「读后写」丢失更新不在承诺内**：`write` 的写前必读只要求「读过」，不比较内容；`edit` 已有 `STALE_EDIT` CAS。租约只覆盖「同路径并发写」这一窗口。
5. **记忆存储不动**：ADR-0048 的「最后写入者胜」原样保留。

## 7. 判据的坏法清单（每个 Scenario 先列「怎么把它做坏」）

| 坏法 | 被哪条判据钉住 |
|---|---|
| 忘了 `finally` 释放 | 「同一会话连续两次写同一文件都 OK」 |
| 释放时把别人的租约也放掉 | 「跨会话互斥」在两个方向各跑一次 |
| 用 `resolve_target` 当键 | 「`a.md` 与 `./a.md` 互斥」 |
| 冲突时顺手写了 `error/fence` | 「没有 `error/fence` 且回合继续」 |
| 冲突时 `stop.set()`（终止回合） | 同上（`outcome.stop_reason` 不是 `FENCE_DENIED`） |
| 子会话拿到**新**表（没共享） | seam ⑦ 的「父在写时子被拒」 |
| 直接父不抢占、退化成双方等待 | 「父抢占子」 |
| 子抢占直接父 | 「子不抢占父」 |
| 无界等待（死等） | 「超时落在 `LEASE_WAIT_SECONDS` 附近且产出结果词」 |
| 给 `read` 也取锁 | 「同文件一读一写并发时读不等待」 |

## 8. 规模估算与切段

| 文件 | 估算改动行 |
|---|---|
| `session/delegation.py` | +70 |
| `tools/dispatch.py` | +18 |
| `tools/fences.py` | +8 |
| `session/host.py` | +3 |
| `tools/subagent.py` | +1 |
| `tests/test_write_scope_lease.py` | +150 |
| `tests/test_subagent.py`（追加） | +25 |
| `tests/test_host_tool_gating.py`（追加） | +20 |
| **合计** | **约 295 行 / 8 文件** |

在「单 PR ≤ 400 改动行且 ≤ 20 文件」之内，**不拆段**，一个 change 一支 `change/team-write-scope-lease`。

若 apply 期间测试膨胀越过 400 行，按下面顺序切两段（每段仍满足门禁四道）：

1. **S1（表 + 管线互斥）**：`session/delegation.py`、`tools/fences.py`、`tools/dispatch.py` 与 `tests/test_write_scope_lease.py` 的「同路径并发」「顺序释放」「超时结果词」「父抢占子」四条。合入后 CLI 单会话已受保护，宿主多会话尚不互斥。
2. **S2（树与宿主共享）**：`tools/subagent.py`、`session/host.py` 与 seam ⑦ / 宿主两条判据。S2 依赖 S1 的表，必须后做。

顺序不可对调：S2 只改「表从哪来」，S1 才定义「表怎么判」。

## 9. 与既有规格的关系

- `openspec/specs/fences/spec.md`「围栏拒绝是终止结果」需要 **MODIFIED**：把「复用 `DENIED_BY_FENCE` 但不停轮」的租约冲突显式排除在外，否则下一个 agent 会把它读成围栏拒绝并「修」成终止。
- 新能力 `write-scope-lease` 承载机制本身（6 条 Requirement：持租、键、释放、冲突结果、树与抢占、范围边界）。
- `openspec/specs/subagent-delegation/spec.md`、`session`、`file-tools`、`event-log` 均**不改**：租约不改子会话生命周期、不改会话事件、不改文件工具契约、不落事件。
