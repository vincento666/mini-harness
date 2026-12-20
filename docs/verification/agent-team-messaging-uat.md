# agent-team-messaging（C-07）UAT 场次

**状态**：**复核 PASS**。第一轮由独立代理判 ISSUES（D1 / D2 / D6 / D7），四条修复后**复核代理确认通过**（2026-12-21，测试工程师，独立会话）；D3 / D5 按裁定记为已知限制并留在 `tasks.md`。下表是修复后重跑的实测值，判决栏为复核终值。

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

复跑：`rm -rf /tmp/team-msg-uat && uv run --frozen python docs/verification/agent-team-messaging-uat-scene.py /tmp/team-msg-uat`，读数取自它打印的 JSON（`/tmp/team-msg-uat/report.json`）。

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | `U1_member_turns=["s1","s2"]`；`U1_member_messages[0].turn_id="s2"`、`content="请报告 src 的文件数"`、`source={"kind":"agent","from_session_id":"<lead_id>"}`（与报告 `lead_id` 相同）；`minihns replay` 两条都 `exit=0` | **PASS** |
| 2 | U2 | `U2_delivery={"outcome":"OK","meta":{"queued":true,"depth":1}}`；`U2_log_before_run=""`（投递那一刻接收方日志零字节） | **PASS** |
| 3 | U3 | `U1_member_tool_outcomes=["GOAL_AUTHORITY_REQUIRED"]`、`U3_goal_updated_count=0`；`pytest -k memory_evidence` 2 passed（`MEMORY_CONSOLIDATION_REJECTED` 且 `MEMORY.md` 未变） | **PASS** |
| 4 | U4 | `U4_human_first_queued=false`、`U4_human_second_queued=true`、`U4_human_third="SESSION_BUSY"`；`U4_overflow="TEAM_QUEUE_FULL"`、`U4_queue_depth_kept=64`；顺序 `[收尾通知(agent), 人的第一句(user), 人的第二句(user), 队友 0(agent), 队友 1(agent), 队友 2(agent)]` | **PASS** |
| 5 | U5 | `U5_member_seq_sequential=true`、`U5_lead_seq_sequential=true`；`U5_lead_types` = `context/assembled, model/request, model/response, session/start, step/end, step/start, turn/end, turn/start, user/message`（既有九类，无新类型）；`pytest tests/test_event_vocabulary.py tests/test_cli_host_protocol_surface.py` 全绿 | **PASS** |

**第一轮 ISSUES 的处置**（见 `tasks.md` 4.2 与本文件顶部状态）：

- **D2（已修）**：Team 四件套原本对所有宿主会话无条件暴露。现在只有 `[team] enabled = true` / 显式 `team_enabled` 的会话才挂通道与四个工具，普通会话派生的 subagent 的 `session/start.tools` 里没有它们；判据 `test_a_session_without_the_team_preset_has_no_team_tools`、`test_a_plain_subagent_never_sees_the_team_tools`。
- **D1（已修）**：ADR-0072 转 `accepted`（附实施记录）。
- **D6（已修）**：真实端点表里原本混列的 A4 行改成 mock 来源标注，A6 同办。
- **D7（本条）**：观察表按实测值回填。
- **D3 / D5（不修）**：根会话系统提示与工具表的漂移、`goal edit` 无独立判据——记进 `tasks.md` 的已知限制，留给 C-10 / C-09。

**判决口径**：只认命令输出与日志值，不接受实现者自述；任一场次不通过即 `ISSUES`，写清观察值与期望值的差。

**复核记录**：2026-12-21 · 测试工程师（独立 UAT 代理，与本 change 实现者不同会话）· 结论 **PASS**（五场全部通过；第一轮四条 ISSUES 的修复经复核，剩一条文档问题——变异表 M8 的杀死数——已在 `docs/verification/agent-team-messaging-mutation.md` 按实测改为 2 条）。

**未在真实端点验的两处（D3 已知限制的一部分）**：Team preset 打开后，`session/start.tools` 记 18 项而同一会话 `model/request` 的 `tools` 是 22 项——`session/start` 在 `_wire_handle` 接上 Team 面之前写出，因此少报那四个工具。这是根会话「系统提示与工具表漂移」的同一族问题，归 C-10（与提示词收敛一起处理），本 change 不修。
