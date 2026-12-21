# agent-team-messaging：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开。基线 `change/subagent-live-control-impl@1cd6063`。

## 1. 目标与非目标

**目标**：队友之间、队友与 Lead 之间的消息以接收方日志的 `user/message` 为唯一载体，只在轮边界投递，且不改变目标权威与记忆证据的归属。

**非目标**：mid-step steer；人直接给 teammate 发消息；持久队列；消息渲染（C-11）；审批上抛；C-06/C-08 的范围。

## 2. 形状

### 2.1 数据

```python
# 接收方日志里（durable，加法字段）
{"type": "user/message",
 "payload": {"turn_id": "...", "content": "…",
             "source": {"kind": "agent",
                        "from_session_id": "<发送方 id>",
                        "from_name": "<roster 名，可选>"}}}
```

```python
# session/host.py（进程内，不落盘）
@dataclass
class Inbox:
    pending: deque[AgentMessage]   # 上限 64，满则 send_message 显式失败
```

### 2.2 接口

- `message_source_of(payload)`：`kind` 取值域扩为 `user` / `goal` / `agent`；`agent` 必须显式识别并原样返回，未知 kind 与缺字段仍按 `user` 读（旧日志兼容口径不变）。
- `opened_by_human(events)`：只把 `kind == "user"`（含缺省）读作人类；`goal` 与 `agent` 都不是。
- `deliver_agent_message(receiver_handle, msg) -> bool`（新增，宿主）：把消息放进接收方 `Inbox`；接收方在轮边界取走，经**它自己的** `run_turn(user_message=…, message_source={"kind": "agent", …})` 落账。
- `send_message`（Team preset 工具）：写发送方 `tool/call` + `tool/result`，然后调 `deliver_agent_message`；结果词见 §4。
- `list_agents` / `wait_agent` / `interrupt_agent`：`list_agents` 读 C-06 的 roster 投影；`wait_agent` 只等轮收尾（不造事件）；`interrupt_agent` 走 C-02 的取消通道。

### 2.3 落点（基线 `1cd6063`）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/goals.py:343-350` | `message_source_of` 只认 `goal`，其余回落 `user` | 加 `agent` 分支，原样返回（含 `from_session_id` / `from_name`） |
| `src/mini_harness/goals.py:327-340` | `opened_by_human` 用 `!= "goal"` 判 | 改成 `== "user"` 才算人类（缺字段仍算人类） |
| `src/mini_harness/session/host.py:70` | `QUEUE_DEPTH = 1`（人消息队列） | 不改；agent 消息走独立的 `Inbox`，不占这 1 格 |
| `src/mini_harness/session/host.py`（会话句柄一带） | 无收件箱 | 加 `Inbox` 与轮首取件 |
| `src/mini_harness/tools/memory.py:254-260` | `user/message` 一律当证据 | 只收 `source.kind == "user"`（缺省也算） |
| `src/mini_harness/components.py` | 无 Team 工具 | 注册 `send_message` / `list_agents` / `wait_agent` / `interrupt_agent`（仅 Team preset 暴露） |

## 3. 机制（谁在何时做什么）

1. 发送方的模型调 `send_message(to=<名字或 id>, content=…)`；工具把 `tool/call` 写进**发送方**日志。
2. 宿主解析 `to`：先按 roster 名字匹配（同一 roster 内唯一，C-06 保证），再按 `session_id` 匹配；都不可达 → 结果词 `TEAM_TARGET_UNKNOWN`（建议值，design F2）。
3. `deliver_agent_message` 把消息放进接收方 `Inbox`；此刻**不写任何日志**（接收方不在跑也要等它自己的轮首）。
4. 接收方轮边界（人消息队列优先；空则取 `Inbox` 队首）→ `run_turn(user_message=…, message_source={"kind":"agent",...})` → `turn/start` 与 `user/message(source=agent)` 同批落账。**只有接收方自己的 `EventLog` 实例写这条记录**，`seq` 因此连续。
5. 成员轮次收尾 → 给 Lead 发一条完成通知（同一通道，`content` 是回执的 `summary`），Lead 的下一个轮边界可见。
6. 接收方在跑一轮期间到达的消息留队；本轮收尾后按 FIFO 逐个开新轮（`QUEUE_DEPTH` 只管人消息，agent 队列 64）。

## 4. 语义

- **载体**：不新增 durable 事件；`protocol` 仍 `1`；`GET /sessions` 九键不动。
- **可见时机**：轮边界。工具执行中、步中途都 MUST NOT 插入（`replay` 逐点相等的必要条件）。
- **单写者**：消息只能由接收方运行时的 `EventLog` 实例追加；发送方 MUST NOT 直接写接收方日志（会在 `seq` 上撞车，且会把 `user/message` 写到 `turn/start` 之前，导致 `opened_by_human` 与轮归属全错）。
- **权威**：`agent` 来源的轮 `human_driven == False`；`goal` 工具的 `create/edit/pause/resume` 返回 `GOAL_AUTHORITY_REQUIRED`；`complete` / `blocked` 不受影响（它们本来就允许模型在轮内做）。
- **证据**：记忆证据池只把 `source.kind == "user"` 的 `user/message` 当证据；`agent` / `goal` 都不算。
- **队列**：上限 64/接收方；满时 `send_message` 的 `tool/result.outcome` 是 `TEAM_QUEUE_FULL`（建议值），MUST NOT 静默丢弃、MUST NOT 覆盖已有消息；队列只在进程内，宿主重启即丢（与 1.1 R-1 同一代价），UI 明示。
- **人优先**：人消息队列（`QUEUE_DEPTH=1`）与 agent `Inbox` 分开；轮首取件顺序是人队列优先，其次 `Inbox` FIFO。
- **错误**：未知目标 `TEAM_TARGET_UNKNOWN`（建议值）；目标已 `ended` 同一词（成员不存在，与 C-06 的名字复用口径一致）；消息体超限 `TOOL_ARGS_INVALID`（既有词，不新造）。
- **完成通知**：`wait_agent` 不造事件、不占队列；它只是等接收方本轮收尾（超时返回既有工具超时词）。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑦ 委派 / ④ 日志 | 一条 agent 消息在接收方下一边界可见：`source.kind=="agent"`、`from_session_id` 正确、`turn/start` 在其之前；`replay` 逐点相等 | `tests/test_team_messaging.py` |
| S2 | ① 回合循环 | 权威：`agent` 轮里 `create_goal` → `GOAL_AUTHORITY_REQUIRED`，日志无 `goal/updated`；人轮不受影响 | 同上 |
| S3 | ② 工具管线 | 证据池：只有 agent 消息时 memory 的证据校验不把它算作证据 | 同上 |
| S4 | ⑥ CLI 黑盒 | 队列：人在跑一轮时两条 agent 消息排队，人的下一条仍按 `QUEUE_DEPTH=1` 放行；第 65 条 `TEAM_QUEUE_FULL` | 同上 |
| S5 | ④ 日志 | `seq` 连续：接收方日志无跳号、无重复；发送方日志只有自己的两条记录 | 同上 |
| S6 | ⑥ 冻结面 | `protocol=1`、九键、无新端点、事件词表快照不变 | `tests/test_event_vocabulary.py` / `tests/test_cli_host_protocol_surface.py` |

**坏法清单（变异种子）**：① `message_source_of` 不认 `agent`（回落 user）→ S1/S2 红；② `opened_by_human` 用 `!= "goal"` → S2 红；③ 发送方直接写接收方日志 → S5 红（`seq` 撞车或 `user/message` 落到 `turn/start` 之前）；④ 工具执行中注入消息 → S1 红（`replay` 不相等）；⑤ 队列满时静默丢最旧 → S4 红；⑥ 证据池不按来源过滤 → S3 红；⑦ agent 消息占用 `QUEUE_DEPTH` → S4 的人优先场景红。

## 6. 分叉（等人裁）

- **F1 ADR-0071 的「不得渗进 `turn_loop`」怎么读**：读成「不得新增第二条循环」（**推荐**，本 change 的落账点就是既有 `run_turn` 入口，不改进五阶段）vs 必须改 ADR 措辞再开工。推荐前者，并在 ADR-0072 的 Consequences 里写明「边界落账是既有入口的用法，不是新钩子」。
- **F2 寻址失败词**：新增 `TEAM_TARGET_UNKNOWN`（**推荐**）vs 复用 `TOOL_ARGS_INVALID`。推荐前者：目标不存在与参数格式错是两类事实，复用一个词会让壳与模型都分不清。
- **F3 队列满词**：新增 `TEAM_QUEUE_FULL`（**推荐**）vs 返回 `OK` + `meta.delivered=false` vs 阻塞等待。推荐前者：不变量 B 要求失败也是结果，而「没投递」写成 `OK` 会让模型以为发出去了；阻塞等待会在人机同队列时制造死锁。
- **F4 完成通知是否独立工具**：复用 `send_message` 通道 + 收尾自动发（**推荐**）vs 让成员显式调工具。推荐前者：漏发就等于 Lead 永远等不到，与「不必轮询」冲突。

## 7. 已知代价

1. **回滚后语义漂移**：旧代码把 `source.kind="agent"` 读成人类（proposal §回滚），历史日志的解释会变。
2. **只在轮边界可见**：运行中的成员收到消息也要等当前轮收尾，交互感弱于 DSH 的 mid-step steer。
3. **进程内队列**：宿主重启丢消息，UI 必须明示（与 1.1 R-1 同族代价）。
4. **证据池变窄**：`agent` 消息不再进记忆证据，复现旧记忆写入需要人消息在场。

## 8. 回滚

`git revert` 整支 change：`Inbox`、四个 Team 工具与 `agent` 分支消失，`message_source_of` 回到只认 `goal`，证据池回到「所有 `user/message`」。回滚前须确认历史日志里没有依赖 agent 轮的目标动作（proposal §回滚、§可逆性）。

## 9. DSH 对齐

同 proposal（一手 `fcc0ad46`）：三条 `aligned`（消息是接收方输入、复用既有消息事件、发送方归属 durable）、三条 `simplified`（轮边界投递、进程内队列、权限面）、一条 `deferred`（跨重启恢复）；逐条出处见 `docs/verification/agent-team-dsh-parity-review.md`。
