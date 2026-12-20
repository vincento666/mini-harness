# agent-team-messaging（C-07）UAT 场次

**状态**：**待独立代理执行与判决**。执行者与判决者都不是本 change 的实现者。

**判据来源**：`openspec/changes/agent-team-messaging/specs/{subagent-delegation,goal,memory}/spec.md`；基线 `change/team-budget-and-limits@7ff88a3`，本 change 在 `change/team-messaging`。

本 change **无 tty 交互、无屏幕观感**（消息气泡渲染属 C-11），因此 0 个人专场次，五场全由独立代理跑。

## 跑前准备

```bash
cd <本仓库>
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
uv run --frozen ruff check src tests && uv run --frozen mypy --strict src   # 先确认树是绿的
rm -rf /tmp/team-msg-uat
```

**造场（mock，确定性）**：`docs/verification/agent-team-messaging-uat-scene.py` 用生产的装配路径造一个 Lead + 两个成员（`builder` 会被跑、`queued` 只排队），把日志写进 `/tmp/team-msg-uat/sessions`，并打印一份 JSON 观察值。

```bash
uv run --frozen python docs/verification/agent-team-messaging-uat-scene.py /tmp/team-msg-uat | tee /tmp/team-msg-uat/report.json
```

它**不写仓库**，只写 `--root` 参数指向的目录。

## 场次

### U1 · 消息在接收方下一边界可见（A1）

看报告里的 `U1_member_turns` 与 `U1_member_messages`：

- 成员有两轮（`["s1","s2"]`），消息的 `turn_id` 是 `s2`（不是 `s1`）；
- `U1_member_messages[0].source` 逐字等于 `{"kind": "agent", "from_session_id": "<lead_id>"}`，`<lead_id>` 与报告里的 `lead_id` 相同。

再跑一条黑盒重放（两个 id 都从报告里取）：

```bash
uv run --frozen minihns replay <member_id> --session-dir /tmp/team-msg-uat/sessions; echo "exit=$?"
uv run --frozen minihns replay <lead_id>   --session-dir /tmp/team-msg-uat/sessions; echo "exit=$?"
```

看：两条都 `exit=0`（`replay` 自己会逐点重算装配）。

### U2 · 轮内到达的消息不打断（2.4）

看 `U2_delivery` 与 `U2_log_before_run`：

- `U2_delivery.outcome == "OK"` 且 `U2_delivery.meta.queued == true`（接收方还没起轮）；
- `U2_log_before_run` 是空串——投递那一刻接收方日志一条记录都没写。

### U3 · 权威与证据（A2 / A3）

看 `U1_member_tool_outcomes == ["GOAL_AUTHORITY_REQUIRED"]` 且 `U3_goal_updated_count == 0`。

证据那一半在 mock 判据里（同一批断言的另一半）：

```bash
uv run --frozen pytest -q tests/test_team_messaging.py -k "memory_evidence"
```

看：`test_agent_messages_are_not_memory_evidence` 与 `test_human_messages_are_still_memory_evidence` 各 1 passed（前者断言 `MEMORY_CONSOLIDATION_REJECTED` 且 `MEMORY.md` 逐字未变）。

### U4 · 队列与人优先（A4）

看报告：

- `U4_human_first_queued == false`、`U4_human_second_queued == true`、`U4_human_third == "SESSION_BUSY"`（人的一格仍是深度 1）；
- `U4_overflow == "TEAM_QUEUE_FULL"` 且 `U4_queue_depth_kept == 64`（不静默丢最旧）；
- `U4_lead_message_order` 里 `("人的第二句","user")` 排在 `("队友 0","agent")` 之前。

### U5 · 单写者与冻结面（A5 / A6）

看报告：`U5_member_seq_sequential == true`、`U5_lead_seq_sequential == true`、`U5_lead_types` 只含既有事件类型（无新类型）。

再跑冻结面那两道：

```bash
uv run --frozen pytest -q tests/test_event_vocabulary.py tests/test_cli_host_protocol_surface.py
```

看：全 passed（`protocol` 仍为 `1`、九键不变）。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |

**判决口径**：只认命令输出与日志值，不接受实现者自述；任一场次不通过即 `ISSUES`，写清观察值与期望值的差。
