# subagent-live-visibility 真实端点验收（PASS）

**日期**：2026-12-21。**被测代码基线**：`exp/agent-team-0.1.5@6c8bd91`。**状态：PASS**——在真实 OpenRouter 端点（`qwen/qwen4-35b-a3b`）上跑通「父派子 → 运行中订阅子会话 `/events` → 收尾收敛」的七条判据；本记录只覆盖宿主 API 面，不替代 4.2 UAT，也不把 mock 结果算作真实端点。

## 1. 环境与出口

| 项 | 实际值 |
| --- | --- |
| 密钥 | `OPENROUTER_API_KEY`（只从环境变量读；不打印、不写仓库、不进日志） |
| 宿主 token | `MINIHNS_HOST_TOKEN`，本轮用 `secrets.token_hex(24)` 生成（48 字符） |
| 端点 | `openrouter` 预设，`https://openrouter.ai/api/v1` |
| 模型 | `qwen/qwen4-35b-a3b`（当前可用的低价 qwen；`supported_parameters` 含 `tools`） |
| 出口 | 显式 `--proxy http://127.0.0.1:18080`；harness 按既有规则不读 `HTTP(S)_PROXY` |
| 围栏 | `--sandbox workspace-write --yes`；`--allow-auto-approval` |
| 工作区 / 会话目录 | `/tmp/mh12-live/ws`、`/tmp/mh12-live/sessions` |
| 探针 | `/tmp/mh12-live/probe.py`（只在 `/tmp`，副本随证据导出到共享盘） |

启动命令（token 打码）：

```bash
MINIHNS_HOST_TOKEN=*** uv run --frozen minihns host \
  --http --host 127.0.0.1 --port <随机端口> \
  --provider openrouter --model qwen/qwen4-35b-a3b \
  --api-key-env OPENROUTER_API_KEY --proxy http://127.0.0.1:18080 \
  --allow-auto-approval --max-steps 8 \
  --session-dir /tmp/mh12-live/sessions --workspace /tmp/mh12-live/ws \
  --sandbox workspace-write --yes
```

`GET /health` 实测：

```json
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {"allow_danger_full_access": false, "allow_auto_approval": true, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}
```

> 说明：第一次尝试用 `--sandbox read-only`，子会话的 `bash sleep 45` 被围栏拒绝（`tool/result.outcome=DENIED_BY_FENCE`、`error/fence.code=SANDBOX_DENIES_WRITE`、`session/end.stop_reason=FENCE_DENIED`），因此没有可视窗口。这是围栏的正确行为，不是被测功能失败；正式这一轮改用 `workspace-write` 重跑。

## 2. 场次与命令

父会话 `POST /sessions`（`approval: auto`），父任务：

> 请只做这件事：调用 subagent 工具派一个子代理。task 参数原文照抄这一句：用 bash 工具运行命令 sleep 45（timeout_seconds 填 90），命令返回后只回答 done。不要自己运行 bash，不要直接回答，必须先调用 subagent。等子代理返回后，只回答：父结束。

探针命令：

```bash
cd /workspace/mini-harness-3hdf6jh5
uv run --frozen python /tmp/mh12-live/probe.py
```

退出码 **0**。stdout 原文（节选）：

```text
attempts=1 final_error=None
parent=f365ff0df47f48aeab0f335826c24618 child=104ceb6583554f1bae1aeed26e48fa83
PASS C1_events_200 {"pass": true, "actual": 200}
PASS C2_snapshot_running_last_seq {"pass": true, "expected_last_seq": 6, "actual": {"session_id": "104ceb6583554f1bae1aeed26e48fa83", "status": "running", "last_seq": 6}}
PASS C7a_log_unchanged_on_open {"pass": true, "before": {"bytes": 7027, "sha256": "4d55c29f8caa538833dc0acb33892701659610b0c32715702a698648745fd96c"}, "after": {"bytes": 7027, "sha256": "4d55c29f8caa538833dc0acb33892701659610b0c32715702a698648745fd96c"}}
PASS C3_no_gap_after_snapshot {"pass": true, "first_expected": 7, "last_received": 15, "durable_frame_count": 9, "mismatches": [], "delta_or_chunk_events": []}
PASS C4_stream_end_session_ended {"pass": true, "reason": "session_ended", "last_frame": {"id": null, "event": "stream/end", "data": {"reason": "session_ended"}}}
PASS C4_no_frame_after_end {"pass": true}
PASS C3_stream_covers_log_tail {"pass": true, "last_stream_id": 15, "log_last_seq": 15}
PASS C4_events_404_after_end {"pass": true, "actual": 404, "body": "{\"error\": {\"code\": \"SESSION_NOT_FOUND\", \"detail\": \"没有会话 104ceb6583554f1bae1aeed26e48fa83\"}}"}
PASS C5_history_matches_log {"pass": true, "history_status": 200, "history_durable_frames": 16, "log_lines": 16, "first_history_id": 0, "last_history_id": 15, "history_end": "stream/end", "history_end_reason": "history_complete"}
PASS C6_turns_equals_turn_start {"pass": true, "running_turns": 1, "running_turn_start_count": 1, "ended_turns": 1, "final_turn_start_count": 1}
PASS C7b_log_unchanged_on_queries {"pass": true, "before": {"bytes": 12903, "sha256": "ebc17ef3ba407bc8abb814aefcdeb954eceac8ea712a993d1b3ccbb7e20bc701"}, "after": {"bytes": 12903, "sha256": "ebc17ef3ba407bc8abb814aefcdeb954eceac8ea712a993d1b3ccbb7e20bc701"}}
RESULT=PASS
```

## 3. 逐条判据

| # | 判据 | 实测 | 结论 |
| --- | --- | --- | --- |
| C1 | `/events` 返回 200 | `GET /sessions/104ceb65…/events?snapshot=1` → `200`，SSE | **PASS** |
| C2 | `snapshot` 为 `running` 且 `last_seq` 与子日志一致 | 首帧 `event: snapshot`：`status="running"`、`last_seq=6`；打开前子日志末条 `seq=6`（`tool/call`），相等 | **PASS** |
| C3 | snapshot 之后流无缺口 | 9 条 durable 帧，`id` 与 `data.seq` 均为 `7,8,…,15` 连续；无 `model/delta` / `reasoning/delta` / `assistant/chunk`；末帧 id `15` 等于子日志最终 `last_seq=15` | **PASS** |
| C4 | 收尾发 `stream/end{session_ended}`，随后同 id `/events` 404 | 流最后一帧 `stream/end`，`data.reason="session_ended"`；之后 `GET /sessions/104ceb65…/events` → `404 SESSION_NOT_FOUND`；同 id 详情 `status="ended"` | **PASS** |
| C5 | history 条数与子日志一致 | `GET /history/events?from=0` → `200`，16 条 durable 帧（`id=0…15`），子日志 16 行；末尾 `stream/end{reason:"history_complete"}` | **PASS** |
| C6 | `turns` 与 `turn/start` 数一致 | 运行中 `turns=1`、收尾后 `turns=1`；子日志 `turn/start` 计数 `1`（运行中与最终两次计数相同） | **PASS** |
| C7 | 查询前后子日志字节不变 | 运行中静默窗口：`7027 B / 4d55c29f…fd96c` 前后相同；收尾后（`GET /sessions/{id}` + `/events` 404 + `/history/events?from=0` 三条只读查询）：`12903 B / ebc17ef3…2bc701` 前后相同 | **PASS** |

### 3.1 会话条目（运行中 / 收尾后）

运行中（`GET /sessions/{id}`，`last_seq=6`）：

```json
{"session_id": "104ceb6583554f1bae1aeed26e48fa83", "title": "用 bash 工具运行命令 sleep 45（timeout_seconds 填 90），命令返回后只回答 done", "status": "running", "workspace": "/tmp/mh12-live/ws", "created_at": "2026-12-21T05:08:17.780216+00:00", "last_seq": 6, "turns": 1, "parent_session_id": "f365ff0df47f48aeab0f335826c24618", "depth": 1, "parent_tool_call_id": "chatcmpl-tool-b4b3482dd30a7dbf"}
```

收尾后（同一 `session_id`）：

```json
{"session_id": "104ceb6583554f1bae1aeed26e48fa83", "title": "用 bash 工具运行命令 sleep 45（timeout_seconds 填 90），命令返回后只回答 done", "status": "ended", "workspace": "/tmp/mh12-live/ws", "created_at": "2026-12-21T05:08:17.780216+00:00", "last_seq": 15, "turns": 1, "parent_session_id": "f365ff0df47f48aeab0f335826c24618", "depth": 1, "parent_tool_call_id": "chatcmpl-tool-b4b3482dd30a7dbf"}
```

`created_at` 在 running → ended 之间未变；`last_seq` 由 6 增至 15，增长只来自子会话自己的写入。

### 3.2 子会话直播帧（snapshot 之后）

```text
event: snapshot  data: {"session_id":"104ceb65…","status":"running","last_seq":6,"messages":[…4 条…]}
id: 7   event: tool/result
id: 8   event: step/end
id: 9   event: step/start
id: 10  event: context/assembled
id: 11  event: model/request
id: 12  event: model/response
id: 13  event: step/end
id: 14  event: turn/end
id: 15  event: session/end
event: stream/end  data: {"reason":"session_ended"}
```

`id == data.seq` 逐帧成立，`7…15` 无缺号；帧集合里没有 delta / chunk 类型，子日志中 `assistant/chunk` 计数为 `0`。

### 3.3 子日志尾部与父回执

子日志的 `session/start` 与两条 `model/request` 都记着同一端点：`provider="openrouter"`、`base_url="https://openrouter.ai/api/v1"`、`model="qwen/qwen4-35b-a3b"`；`model/response` 带 `usage.cost_usd=4.1595e-05`，不是 mock fixture。

子日志第 14 / 15 条：

```json
{"seq": 14, "type": "turn/end", "payload": {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 2, "tool_calls": 1}}
{"seq": 15, "type": "session/end", "payload": {"stop_reason": "MODEL_COMPLETED", "steps": 2}}
```

父会话 `turn/end` 为 `MODEL_COMPLETED`（`steps=2`、`tool_calls=1`），父 `tool/result` 带子会话回执：

```json
{"outcome": "OK", "content": "子会话 104ceb6583554f1bae1aeed26e48fa83 结束（MODEL_COMPLETED）\n子会话最后的文本：\ndone", "subagent": {"receipt": 1, "child_session_id": "104ceb6583554f1bae1aeed26e48fa83", "status": "ok", "stop_reason": "MODEL_COMPLETED", "turns": 1, "steps": 2, "duration_ms": 48719, "failure_code": null}}
```

`duration_ms=48719` 覆盖子会话 `sleep 45` + 收尾，说明这一轮确实在真实端点上等到了慢工具返回。

## 4. 未验证（不推定）

1. **`LOG_UNREADABLE` 收口路径**：`stream/end{reason:"error", code:"LOG_UNREADABLE"}` 本场未构造坏日志，**未验证**（沿用 `tasks.md` R5 的备查记录，只有单测覆盖）。
2. **运行中子会话的 `/history/events` 与 `/projections/*` 404 边界**：本场只在收尾后请求 `/history/events`；运行中两条 404 边界**未验证**（不在本次委派判据内）。
3. **`turns` 跨轮增长**：子会话只开了一轮，`turns` 恒 `1`；只验证了「等于 `turn/start` 条数」，**未验证**「开第二轮后单调增长」。
4. **无 snapshot 的裸 `/events`**：本场 `/events` 只走了 `?snapshot=1` 形态；不带 snapshot 的运行中直播**未单独跑**。
5. **壳 / 浏览器侧**：本记录只覆盖宿主 API；侧栏嵌套、画布渲染、只读 composer 等 UAT 场次不在本场，仍以 `subagent-live-visibility-uat.md` 为准。

## 5. 结论与证据

**PASS**：C1–C7 七条判据在真实 OpenRouter `qwen/qwen4-35b-a3b` 端点上全部成立；没有把 mock 结果、脚本退出码或单测结果冒充真实端点证据。未验证项已在 §4 明列，不推定通过。

证据文件（共享盘）：

- `/trae/shared/agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a/subagent-live-visibility-real-endpoint-20261221/evidence.json`
- 同目录：`child-104ceb65…-sse.jsonl`（直播帧）、`child-104ceb65…-history.jsonl`（回放帧）、`child-104ceb65….jsonl`（子日志副本）、`parent-f365ff0d….jsonl`（父日志副本）、`probe.py`、`probe.stdout.txt`、`host-1.log`、`host-1.err`、`SHA256SUMS`
- 本文件所在 docs 提交：见 `git log -1` 的 head；被测代码基线仍是 `6c8bd91`。
