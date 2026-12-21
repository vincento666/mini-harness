# subagent-live-visibility 真实端点验收（C1–C7 PASS；§6 补验 ISSUES）

**日期**：2026-12-21。**被测代码基线**：`exp/agent-team-0.1.5@6c8bd91`。**状态：PASS**——在真实 OpenRouter 端点（`qwen/qwen4-35b-a3b`）上跑通「父派子 → 运行中订阅子会话 `/events` → 收尾收敛」的七条判据；本记录只覆盖宿主 API 面，不替代 4.2 UAT，也不把 mock 结果算作真实端点。

**补验（2026-12-21，基线 `exp/agent-team-0.1.5@7df16aa`）**：§6 补了 `LOG_UNREADABLE` 与裸 `/events` 两项，结论 **ISSUES（2 项待裁）**，因此本文件整体不得再按单一 PASS 引用；§3 的 C1–C7 不受影响。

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

1. **`LOG_UNREADABLE` 收口路径**：§6.2 / §6.3 已补真实端点实测（裸 `/events` 收口 **PASS**；`?snapshot=1` 形态 **ISSUES**，见 §6.6-I1）。
2. **运行中子会话的 `/history/events` 与 `/projections/*` 404 边界**：§6.2 / §6.3 只复验了 `/history/events`（运行中 404，**PASS**）；`/projections/*` 仍**未验证**（不在本次委派判据内）。
3. **`turns` 跨轮增长**：子会话只开了一轮，`turns` 恒 `1`；只验证了「等于 `turn/start` 条数」，**未验证**「开第二轮后单调增长」。
4. **无 snapshot 的裸 `/events`**：§6.4 已补首帧、`last_seq` 口径与续流语义，**PASS**。
5. **壳 / 浏览器侧**：本记录只覆盖宿主 API；侧栏嵌套、画布渲染、只读 composer 等 UAT 场次不在本场，仍以 `subagent-live-visibility-uat.md` 为准。

## 5. 结论与证据

**PASS（仅 C1–C7）**：C1–C7 七条判据在真实 OpenRouter `qwen/qwen4-35b-a3b` 端点上全部成立；没有把 mock 结果、脚本退出码或单测结果冒充真实端点证据。未验证项已在 §4 明列，不推定通过。**§6 补验后本文件整体结论是 ISSUES，不再是单一 PASS。**

证据文件（共享盘）：

- `/trae/shared/agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a/subagent-live-visibility-real-endpoint-20261221/evidence.json`
- 同目录：`child-104ceb65…-sse.jsonl`（直播帧）、`child-104ceb65…-history.jsonl`（回放帧）、`child-104ceb65….jsonl`（子日志副本）、`parent-f365ff0d….jsonl`（父日志副本）、`probe.py`、`probe.stdout.txt`、`host-1.log`、`host-1.err`、`SHA256SUMS`
- 本文件所在 docs 提交：见 `git log -1` 的 head；§3 的被测代码基线仍是 `6c8bd91`，§6 是 `7df16aa`。

## 6. 补验（2026-12-21，基线 `exp/agent-team-0.1.5@7df16aa`）

§4 第 1、4 两项的补验。**结论：ISSUES（2 项待裁），本文件整体不得记 PASS**；§3 的 C1–C7 仍成立。只改 docs，未改 `src/`。

### 6.1 环境与命令

| 项 | 实际值 |
| --- | --- |
| 被测代码 | `exp/agent-team-0.1.5@7df16aa`（本轮分支 `qa/live-visibility-gaps`） |
| 端点 / 模型 | `openrouter` 预设 `https://openrouter.ai/api/v1`，`qwen/qwen4-35b-a3b` |
| 出口 | 显式 `--proxy http://127.0.0.1:18080`；与 §1 同一规则（不读 `HTTP(S)_PROXY`） |
| 宿主 token | `secrets.token_hex(24)`（48 字符；不打印、不进证据） |
| 围栏 | `--sandbox workspace-write --yes`、`--allow-auto-approval`、`--max-steps 8` |
| 工作区 / 会话目录 | `/tmp/mh12g/<场次>/ws`、`/tmp/mh12g/<场次>/sessions` |
| 探针 | `/tmp/mh12g/probe.py`（只在 `/tmp`，副本随证据导出到共享盘） |

宿主启动命令（每场一份，端口随机、token 打码）：

```bash
MINIHNS_HOST_TOKEN=*** uv run --frozen minihns host \
  --http --host 127.0.0.1 --port <随机端口> \
  --provider openrouter --model qwen/qwen4-35b-a3b \
  --api-key-env OPENROUTER_API_KEY --proxy http://127.0.0.1:18080 \
  --allow-auto-approval --max-steps 8 \
  --session-dir /tmp/mh12g/<场次>/sessions --workspace /tmp/mh12g/<场次>/ws \
  --sandbox workspace-write --yes
```

父会话的委派任务与 §2 同形，只把 `sleep 45` 换成 `sleep 60`（timeout 180）。探针命令与退出码：

```bash
uv run --frozen python /tmp/mh12g/probe.py a    # 坏行；exit 0
uv run --frozen python /tmp/mh12g/probe.py a2   # chmod 000；exit 0
uv run --frozen python /tmp/mh12g/probe.py b    # 裸 /events；exit 0
```

### 6.2 场次 A：运行中子日志追加坏行

父 `f4158cc3…`、子 `b123215b…`（`depth=1`）。子日志写出 `tool/call`（`seq=6`，`sleep 60` 已开始）后追加一行：

```bash
printf '{ this line is not json\n' >> /tmp/mh12g/a/sessions/b123215bdb804ab4aa8f8b3098b8acc8.jsonl
```

宿主读面立即变成（用 `read_events` 读同一路径）：

```text
LOG_UNREADABLE  .../b123215bdb804ab4aa8f8b3098b8acc8.jsonl: Expecting property name enclosed in double quotes: line 1 column 3 (char 2)
```

| 请求 | 实测原始值 |
| --- | --- |
| `GET /sessions/{child}/events`（裸，无 snapshot、无游标） | `200`，`text/event-stream`，全程 **1 帧**、`elapsed_ms=2`：`{"id": null, "event": "stream/end", "data": {"reason": "error", "code": "LOG_UNREADABLE"}}` |
| `GET /sessions/{child}/events?snapshot=1` | `500`，JSON 不是 SSE：`{"error": {"code": "INTERNAL", "detail": ".../b123215b….jsonl: Expecting property name enclosed in double quotes: line 1 column 3 (char 2)"}}` |
| `GET /sessions`（坏行期间） | `200`；该条为十键、`status="running"`、`last_seq=6`、`turns=1`、`created_at` 与坏行前相同 |
| `GET /sessions/{child}`（同上） | `200`，与列表同值 |
| `GET /sessions/{child}/history/events?from=0`（运行中） | `404`，`{"error": {"code": "SESSION_NOT_FOUND", ...}}` |

子会话随后自己撞上坏行（内核失败；`src/mini_harness/loop/turn_loop.py:2067`「内核坏了：不再开轮，也不写 session/end」），日志停在 `step/start`（`seq=9`），没有 `turn/end` / `session/end`。收尾后：

| 请求 | 实测原始值 |
| --- | --- |
| `GET /sessions` | `200`，列表里**没有**该 `session_id` |
| `GET /sessions/{child}` | `404 SESSION_NOT_FOUND` |
| `GET /sessions/{child}/events` | `404 SESSION_NOT_FOUND` |
| `GET /sessions/{child}/history/events?from=0` | `404 SESSION_NOT_FOUND` |

### 6.3 场次 A2：运行中子日志改成不可读

父 `9295bcab…`、子 `45affbdb…`。同样在 `tool/call`（`seq=6`）后执行 `chmod 000 <child>.jsonl`（进程以 `trae`=uid 1000 运行，不是 root）。宿主读面：

```text
LOG_UNREADABLE  .../45affbdbeddb432f9c760f260712c251.jsonl: [Errno 13] Permission denied: '...'
```

| 请求 | 实测原始值 |
| --- | --- |
| `GET /sessions/{child}/events`（裸） | `200`，1 帧、`elapsed_ms=1`：`{"id": null, "event": "stream/end", "data": {"reason": "error", "code": "LOG_UNREADABLE"}}` |
| `GET /sessions/{child}/events?snapshot=1` | `500 INTERNAL`，detail 同上（`Permission denied`），无 SSE 帧 |
| `GET /sessions` | `200`，`status="running"`、`last_seq=6`、`turns=1`、`created_at` 不漂 |
| `GET /sessions/{child}` | `200`，同上 |
| `GET /sessions/{child}/history/events?from=0` | `404 SESSION_NOT_FOUND` |

子会话下一次写盘即失败（`chmod` 之后没有任何记录落盘，日志停在 7 条），收尾后 `/sessions` 无该条、详情 / `/events` / `/history/events` 均 `404`；恢复 `chmod 644` 后日志仍是 7 条、无 `session/end`。

### 6.4 场次 B：裸 `/events`（无 snapshot）

父 `0263de0b…`、子 `4333b62b…`。开流前子日志 5 条、`last_seq=4`（`session/start`、`turn/start`、`step/start`、`context/assembled`、`model/request`），`GET /sessions/{child}` 的 `last_seq=4`。

| 请求 | 实测原始值 |
| --- | --- |
| `GET /sessions/{child}/events`（无 snapshot / 无游标） | `200`；**首帧 `id: 0`、`event: session/start`**；帧 `id` 为 `0,1,2,3,4`；无 `snapshot` 帧；流上不携带 `last_seq` |
| `GET /sessions/{child}/events` + `Last-Event-ID: 4` | `200`；首帧 `id: 5`（`model/response`），随后 `6`（`tool/call`）；无重号、无缺号 |
| `GET /sessions/{child}/events?from=4` | `200`；首帧 `id: 5`（`?from=N` 是半开：只送 `>N`） |
| 续流到收尾（`Last-Event-ID: 6`） | `200`；10 帧，首帧 `id: 7`，末 durable `id: 15`；最后一帧 `stream/end{"reason":"session_ended"}`；无 `snapshot`、无 `model/delta` / `reasoning/delta` / `assistant/chunk`；`elapsed_ms=63761`（跨过 `sleep 60`） |
| 收尾后 `GET /sessions/{child}` | `200`，`status="ended"`、`last_seq=15` |
| 收尾后 `GET /sessions/{child}/events` | `404 SESSION_NOT_FOUND` |

子日志最终 16 条、`last_seq=15`；末帧 `id=15` 与日志末条相等。

### 6.5 判据与三态

| # | 判据 | 实测 | 结论 |
| --- | --- | --- | --- |
| G1 | 坏行下裸 `/events` 以 `stream/end(error, LOG_UNREADABLE)` 收口 | 200 + 单帧，见 6.2 | **PASS** |
| G2 | 不可读（chmod 000）下裸 `/events` 同上 | 200 + 单帧，见 6.3 | **PASS** |
| G3 | 同一状态用 `?snapshot=1` 打开 | `500 INTERNAL` JSON，无 `stream/end` 帧 | **ISSUES**（见 6.6-I1） |
| G4 | 坏/不可读期间 `/sessions` 与 `/sessions/{id}` 仍可读、十键不变 | 200，`running`；`last_seq` / `turns` 取进程内值，`created_at` 不漂 | **PASS**（读面不塌；规格未定义坏日志口径，实际值照录） |
| G5 | 运行中子会话 `/history/events` 仍是 404 | 404 `SESSION_NOT_FOUND` | **PASS**（与 1.2 规格「运行中仍 404」一致） |
| G6 | 子会话失败收尾后仍能查到 `ended` 的一条 | 列表无该条；详情 / `/events` / `/history/events` 全 404 | **ISSUES**（见 6.6-I2） |
| G7 | 裸 `/events` 首帧不是 snapshot | 首帧 `id:0 session/start`，全程无 snapshot 帧 | **PASS** |
| G8 | 裸 `/events` 的 `last_seq` 口径 | 开流前 `last_seq=4`，流仍从 0 全量重放；流上不携带 `last_seq` | **PASS**（记录实际值） |
| G9 | `Last-Event-ID: k` 只送 `>k` | `k=4` → 首帧 5，`[5,6]` 无重无缺 | **PASS** |
| G10 | `?from=k` 半开 | `k=4` → 首帧 5 | **PASS** |
| G11 | 裸流收口 `session_ended` 且末帧 `id` == 日志 `last_seq` | 末 durable 15 == 日志 15；随后同 id `/events` 404、详情 `ended` | **PASS** |

**整体：ISSUES**（G3、G6 两项待裁）；其余 PASS。不写整体 PASS。

### 6.6 问题单（ISSUES）

**I1 · `?snapshot=1` 遇日志读不出时返回 500 JSON，而不是 `stream/end(error, LOG_UNREADABLE)`**（严重度：中）

- 规格：1.2 delta「子日志读不出时 SHALL 发 `stream/end{reason:"error", code:"LOG_UNREADABLE"}`」，无 snapshot 例外。
- 实测：`500 INTERNAL`（6.2 / 6.3 两场一致）；客户端拿不到 SSE 终止帧，也拿不到 `LOG_UNREADABLE` 这个码。
- 影响面：壳打开运行中子会话的常规入口就是 `GET /events?snapshot=1`（UAT U1 的 `u1_requests_on_open`），坏日志在 UI 上会显示成「500 / INTERNAL」，而不是既定的「日志不可读」终态（`docs/prd-web-shell.md:647`）。
- 代码走查（未实测）：根会话 `?snapshot=1` 走同一条 `read_events` 失败分支返回 500（`src/mini_harness/cli/host.py:1075-1077`），属既有行为；现有测试只钉了裸 `/events`（`tests/test_cli_subagent.py:330`、`tests/test_cli_host.py:625`），没有钉 snapshot 形态。
- 待裁：补规格例外（snapshot 前置失败回 500），还是实现改成先 `prepare` 再发 `stream/end`。QA 不建议自行定案。

**I2 · 子会话因日志坏 / 不可写收尾后从列表消失（404），不是 `ended`**（严重度：中）

- 规格：「收尾（正常 / 失败 / 父轮取消）之后同一条 SHALL 变为 `status == "ended"`」「`GET /sessions/{id}` SHALL 能查到运行中与已收尾的子会话」。
- 实测（6.2 / 6.3）：收尾后 `/sessions` 无该条，`/sessions/{id}`、`/events`、`/history/events` 全部 404；子日志仍在磁盘上，但 API 不可达（重启也扫不进索引：`_scan_session_index` 要求末条是 `session/end`）。
- 成因：`register_child_session` 读不出日志就提前返回（`src/mini_harness/session/host.py:574-576`；docstring 明说「读不出日志就登记不了」）；`run_session_env` 在内核失败时不再写 `session/end`（`src/mini_harness/loop/turn_loop.py:2066-2068`）。
- 待裁：给坏日志一个 `ended` 兜底条目（标题 / `last_seq` 退化），还是把规格补一句「日志不可读时收尾不登记」。

### 6.7 证据（共享盘）

- `/trae/shared/agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a/qa-live-visibility-gaps-20261221/`
- 同目录：`a/result.json`、`a2/result.json`、`b/result.json`（每场完整读数，含逐帧 `id` / `event` / `data`）、`probe.py`、`a/child-b123215b….jsonl`（含坏行原件）、`a2/child-45affbdb…-before-chmod.jsonl`、`b/child-4333b62b….jsonl`、各场 `host.err`、`SHA256SUMS`
- 本文件所在 docs 提交见 `git log -1`；被测代码基线 `7df16aa`，本轮分支 `qa/live-visibility-gaps`（未推送）。
