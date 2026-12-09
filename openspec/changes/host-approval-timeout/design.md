# host-approval-timeout：设计

## 1. 形状

### 1.1 CLI

```text
minihns host --http --approval-timeout SECONDS
```

| 项 | 值 |
|---|---|
| 类型 | `int`（argparse `type=int`；**非整数按 argparse 标准错误**以退出码 2 拒绝，不承诺 `INVALID_ARGUMENT` 文案） |
| 范围 | `>= 0`；负数由 `host_main` 在 bind 之前校验，`INVALID_ARGUMENT` + 退出码 2 |
| 缺省 | `300`（与 `APPROVAL_TIMEOUT_SECONDS` 同值） |
| 语义 | `0` = 无限等待；`> 0` = 该秒数后超时 |
| 归属 | 仅 `host`；`run` / `chat` / `serve` 不注册该参数 |

### 1.2 运行时状态

`HostState.approval_timeout_seconds: float` 已存在（A⑤ 引入），本 change 让它成为唯一真源：

```text
flag (int) → HostState.approval_timeout_seconds (float)
           ├─ _wire_handle → HostApprovalGate(timeout=...)
           ├─ _wire_handle → HostQuestionGate(timeout=...)
           └─ _capabilities → int(state.approval_timeout_seconds)
```

`_wire_handle` 做一次语义映射：`0 → None`，其余原样。门的类型改为 `float | None`，`None` 表示无 deadline。映射放在构造点而不是门内：门只表达「等多久（秒）或不设上限」，`0` 是 host 启动配置的语义。

### 1.3 SSE 心跳

`GET /sessions/{id}/events` 的空闲心跳是 SSE 注释行：

```text
: keepalive

```

固定常量 `HEARTBEAT_SECONDS = 15.0`。帧无 `id` / `event` / `data`，按 SSE 规范客户端必须忽略注释行。它只出现在活会话事件流的空闲期；`/history/events` 有界回放不发，`serve` 的帧序列不动。

## 2. 机制

### 2.1 审批 / 问答等待

- 门登记 future 的路径不变；`resolve_approval` / `resolve_question`、取消、服务关停的既有收尾不变。
- `timeout is None`：等待 future，不设 deadline；只有 HTTP 应答、取消（`stopping`）、或未来新增的明确撤回才会结束。
- `timeout is not None`：沿用 `async with asyncio.timeout(timeout)`；超时分别塌成 `UNAVAILABLE` / `None`。
- `0` 的转换只发生在 `_wire_handle`：若把 `0` 直接交给 `asyncio.timeout` 会立即超时，是必须被杀死的坏法。

### 2.2 心跳发送

在 `_events` 的 `while True` 循环内维护 `last_write`（`loop.time()`）：

1. 每写一帧 durable / chunk / projection / stream-end，刷新 `last_write`；
2. 每轮循环结束前，若 `loop.time() - last_write >= HEARTBEAT_SECONDS`，写一次注释帧并刷新；
3. backlog 一次性写完后把 `last_write` 置为写入完成时刻，避免启动即心跳。

只包一个本地写函数（更新 `last_write` 后调用既有 `_write_frame`），不引入新类。心跳不进入 `after`/游标，不触发 `pump`，不影响 `stream/end` 判定。

### 2.3 协议版本

注释心跳是传输层加法帧，不新增 `event` 类型、不改变既有帧语义，按 `host-protocol`「协议版本策略」保持 `protocol: 1`。冻结面的 SSE 枚举需同步补一行，避免「清单没写 = 不许发」的误读。

## 3. 语义与边界

| 情形 | 结果 |
|---|---|
| 缺省启动 | 审批 / 问答 300 s 后超时，行为与今天逐点相同 |
| `--approval-timeout 5` | 5 s 后超时；审批失败为 `UNAVAILABLE`，不自动批准 |
| `--approval-timeout 0` + 无人应答 | 一直等待；等待期间第一条额外消息 `202 queued:true`，第二条额外消息 429 `SESSION_BUSY`；cancel 把当前等待塌成 `UNAVAILABLE`，已排队消息随后开新轮 |
| `--approval-timeout 0` + 应答 | 与缺省相同的 200 + `approval/response` |
| 负数 | bind 之前退出 2、stderr 含 `INVALID_ARGUMENT`，不建日志 |
| 非整数 | argparse 标准错误，退出 2，不建日志（不要求 `INVALID_ARGUMENT` 文案） |
| 非 host 入口给该 flag | argparse 未知参数，退出 2 |
| 空闲 `/events` | 每隔约 15 s 收到 `: keepalive`；日志零写入、游标不变 |
| `/history/events`、`serve` | 无注释心跳 |

`capabilities` 仍是启动期快照；运行中改 flag 必须重启（与 allow flags 同模式）。

## 4. 不变量与失败路径

- **A**：心跳不写日志；`0` 的等待只是内存 future，超时不产生新事件类型。
- **B**：审批超时仍是工具结果：`approval/response(UNAVAILABLE)` + `tool/result(DENIED_BY_APPROVAL)`，不抛异常打断轮。
- **C/D/E/F**：不触碰主循环、预算、围栏或可观测性；审批/问答仍走既有 HTTP 回程与事件。
- 取消 / 关停的既有路径优先于超时：`stopping` 时门返回 `UNAVAILABLE` / `None`，与今天一致。

## 5. 测试策略（seam ⑥ + 现有单元缝）

| 判据 | 位置 | 关键点 |
|---|---|---|
| 缺省 300 不回归 | `tests/test_cli_host.py` 既有审批用例 | 既存判据继续绿 |
| flag 有界生效 | 新子进程用例：`--approval-timeout 5`，触发 `write`，约 5 s 后 `approval/response(UNAVAILABLE)` + `tool/result(DENIED_BY_APPROVAL)` + `error/fence(APPROVAL_UNAVAILABLE)` | 证明 flag 进入门，且钉住超时的三个产物 |
| `0` = 无限（黑盒） | 新子进程用例：`--approval-timeout 0`，先等日志出现 `approval/request`，0.2 s 后批准 → 200、`APPROVED`、`tool/result(OK)` | 若把 `0` 交给 `asyncio.timeout` 会立即 `UNAVAILABLE`，此判据变红 |
| `0` = 无限（配置值） | in-process：`HostState(approval_timeout_seconds=0)` + `create_session` → `handle.env.approval_gate._timeout is None`；缺省为 `300.0` | 杀死「`0 → 300.0` / `0 → 任意长超时」的变异 |
| 问答门同配置 | in-process：`HostState(approval_timeout_seconds=0)` + `create_session` → `handle.env.question_gate._timeout is None`；`5` → `5.0`。单元：`HostQuestionGate(timeout=None)` 0.2 s 后仍 pending，应答后返回答案；`timeout=0.05` 约 50 ms 返回 `None` | 杀死「只给审批门传 timeout」的 wiring 变异 |
| 负数拒绝 | 子进程：`--approval-timeout -1` → 退出 2、`INVALID_ARGUMENT`、不绑定、无日志 | argparse + 启动校验 |
| 非整数拒绝 | 子进程：`--approval-timeout abc` → 退出 2，不建日志 | 只钉退出码与无日志，不钉文案 |
| 其它入口拒绝 | 子进程：`run --approval-timeout 0` → 退出 2 | flag 表边界 |
| capabilities 跟随 flag | 子进程：`--approval-timeout 120` / `0` 两次 `GET /health` | int 值，`protocol` 不变 |
| 心跳（in-process） | `HostServer` + `monkeypatch HEARTBEAT_SECONDS=0.05` | 注释行、无字段、日志与游标不变；心跳后写一条 durable 记录仍按正确 seq 送达；`history` 无心跳；另断言常量 `HEARTBEAT_SECONDS == 15.0` |
| 心跳（seam ⑥） | 子进程：空闲 `/events` 用真实 15 s 间隔，20 s 内读到 `: keepalive` | 冻结面的传送帧由真实 host 子进程钉住 |

心跳不用 15 s 真实等待来覆盖全部语义：常量在循环里读取，in-process 用例 monkeypatch 到 0.05 s（与 `test_host_slow_consumer.py` 压队列上限同法）；另保留一条 seam ⑥ 子进程用例按真实间隔跑一次。

## 6. 被否备选

- 把 `0` 直接传给 `asyncio.timeout`：立即超时，语义反了；否。
- 在门内把 `0` 映射成 `None`：门测试会因此无法表达「立即超时」这种显式意图，且语义归属埋在门里；否。
- 心跳只在 `0` 或超 1 h 时开启：多一个条件分支与配置面，收益只是少几个注释字节；否（见人裁项 2）。
- 给 `serve` 也加心跳：`serve` 是一会话一进程、有界收尾，无长期空闲连接；否。
- 新增 `--unattended` 标记：当前没有无人值守入口与消费者，属于为假设需求加配置；否（见人裁项 4）。
