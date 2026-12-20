# agent-team-messaging（C-07）真实端点记录

**端点**：DeepSeek（`deepseek-chat`，`DEEPSEEK_API_KEY` 走环境变量，经沙箱代理 `http://127.0.0.1:18080`，用 `--proxy` 等价的 `AssemblyRequest(proxy=…)` 显式给）。
**时间**：2026-12-21（D2 收口后重跑一次，下表是重跑的值）。**性质**：验收三半里的「真实那一半」——不进 CI、不替代四道门禁。

## 跑法

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/c07-real/ws
uv run --frozen python docs/verification/agent-team-messaging-real-endpoint.py /tmp/c07-real/ws
```

造场：一个 Lead（`create_session`，真 provider）+ 一个成员（`assemble(entry=subagent)` + `register_child_started(name="builder")`），
顺序是「先登记成员 → Lead 用 `send_message` 发一条 → 成员跑两轮（第一轮是它的任务，轮边界取件后第二轮才看见 Lead 的消息）」，
因此不需要模型并发也能撞上投递边界。

## 结果（原样摘录 `report.json`）

```text
[1] Lead 会话 e42f53affbd2423d9c831f65192adf81
[2] 成员会话 ed9345c3b802494b8f60e8a85dbba82f 已登记为 builder
[3] Lead 第一次收尾：1 轮，工具结果 ['OK']
[4] 成员收尾：MODEL_COMPLETED
[6] PASS
```

成员日志（`/tmp/c07-real/ws/sessions/ed9345c3b802494b8f60e8a85dbba82f.jsonl`）的轮次骨架：

| 事件 | 关键值 |
| --- | --- |
| `turn/start s1` → `model/response` → `turn/end s1` | 成员还没收到消息，自己收尾 |
| `turn/start s2` | 轮边界取件之后开的新轮 |
| `user/message s2` | `content="收到请用 send_message 回我一句：收到"`、`source={"kind":"agent","from_session_id":"e42f53affbd2423d9c831f65192adf81"}` |
| `tool/call send_message` → `tool/result OK` | 成员显式回给 Lead |
| `turn/end s2` → `session/end` | `MODEL_COMPLETED` |

Lead 日志里三条 `user/message`：

1. `{"kind":"user"}` —— 人打的那句；
2. `content="收到"`、`source={"kind":"agent","from_session_id":"ed93…","from_name":"builder"}` —— 成员的显式回信；
3. `content="成员 builder 收尾：status=ok；已通过 `send_message` 向 Lead 回复「收到」。"`、`from_name="builder"` —— 收尾自动通知（F4）。

## 七条判据对照

「真实端点观察值」一列只写真实端点跑出来的值；mock 判据给的值标 **mock** 并注明，不与真实场次混列（D6）。

| # | 判据 | 真实端点观察值 | 结论 |
| --- | --- | --- | --- |
| A1 | 消息在接收方下一边界可见，`source.kind=agent`、`replay` 逐点相等 | 见上表 `user/message s2`；`member_replay_equal=true`、`lead_replay_equal=true` | 通过 |
| A2 | 被队友消息开启的轮 `human_driven=False` | `member_second_turn_human=false`（第一轮为 `true`，是 prompt 轮，行为未变） | 通过 |
| A3 | 队友消息不进记忆证据池 | 证据那一半由 mock 判据给（`tests/test_team_messaging.py -k memory_evidence`）；真实链路里成员没有 consolidate 调用 | mock 通过 |
| A4 | 人与队友消息的仲裁稳定、队列上限 | **本条不由真实端点给值**：`U4_human_second_queued=true`、`U4_human_third=SESSION_BUSY`、`U4_overflow=TEAM_QUEUE_FULL`、`U4_queue_depth_kept=64` 是 **mock 造场**（`docs/verification/agent-team-messaging-uat-scene.py`）的读数，列在这里只作指针，不算真实端点证据 | **mock 通过 / 真实端点未测** |
| A5 | 单写者、`seq` 连续 | `member_seq_sequential=true`、`lead_seq_sequential=true`；发送方只有自己的一对 tool 记录 | 通过 |
| A6 | 冻结面不变 | `tests/test_event_vocabulary.py`、`tests/test_cli_host_protocol_surface.py` 全绿（见门禁日志） | **mock 通过**（这条判据只能在 mock 侧钉，真实端点不产事件词表） |
| — | `interrupt_agent` 后无孤儿 | mock 判据 `test_interrupt_stops_a_member_without_leaving_an_orphan`（真实端点不跑打断，避免对真人账的会话做破坏性操作） | mock 通过 |

## 已知边界

- 成员的**首轮**是 prompt 轮（`session/start` 里的 prompt，没有 `user/message`），`opened_by_human` 沿用旧回落读成人类来源，因此它仍有目标权威。这是 C-07 之前就有的行为（所有 subagent 都这样），本 change 只把「队友消息开启的轮」变成非人类来源，未改首轮语义。
- 一次运行只跑了一个成员、两条消息；成员并发与跨轮成员属 C-10。
