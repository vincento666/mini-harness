# subagent-live-control 真实端点验收

**日期**：2026-12-20。**真实端点 OpenRouter**，模型 `qwen/qwen3.8-27b`，`--proxy http://127.0.0.1:18080`（本沙箱直连 OpenRouter 超时，显式代理可达；harness 不读 `HTTPS_PROXY`，必须写 flag）。基线 `exp/agent-team-0.1.5@4212ba8`，分支 `change/subagent-live-control`。

**为什么这条必须真实跑**：mock fixture 的「慢」是 `bash sleep` 的确定性假象，而本 change 的关键语义是「取消只发信号、子会话在自己的边界收尾、父轮照常跑完」——真实模型会不会在取消后还写别的记录、父轮会不会被带成 `ABORTED`，只有真端点上能看见。

## 怎么跑

```bash
export UV_LINK_MODE=copy
MINIHNS_HOST_TOKEN=<token> uv run --frozen minihns host --http \
  --host 127.0.0.1 --port 7817 \
  --provider openrouter --model qwen/qwen3.8-27b \
  --api-key-env OPENROUTER_API_KEY --proxy http://127.0.0.1:18080 \
  --allow-auto-approval --max-steps 8 \
  --session-dir /tmp/c02-real/sessions --workspace /tmp/c02-real/ws
```

会话创建（`POST /sessions`）：`{"workspace": "/tmp/c02-real/ws", "approval": "auto"}`；父任务：

> 请用 subagent 工具派一个子会话，task 参数原文照抄这一句：用 bash 工具运行命令 sleep 60（timeout_seconds 填 90），命令返回后只回答 done。等子会话返回后，只回答：父结束。

子会话一出现在 `GET /sessions`（`status == "running"`）就发 `POST /sessions/{child}/cancel`。父 `2f71ff79ab1d4d35919f4f63db63ce5c`，子 `dcad928e6f9d414981dac9bf07120e17`。

## 观察（原始事实）

| 观察 | 事实 |
| --- | --- |
| `GET /health` | `protocol = 1`、`features = ["delta","chunks"]`、`capabilities` 五键（`allow_auto_approval` / `allow_danger_full_access` / `approval_timeout_seconds` / `max_sessions` / `queue_depth`） |
| 子会话条目键 | 九键（`created_at` / `depth` / `last_seq` / `parent_session_id` / `session_id` / `status` / `title` / `turns` / `workspace`），无 `cancel` |
| cancel 响应 | `202` + `{"cancelled": true}`，无新增字段 |
| 202 到手时的子日志 | `session/start`、`turn/start`、`step/start`、`context/assembled`、`model/request` —— **尚未闭合**（接受即返回） |
| 子日志尾 | `tool/call`（`bash sleep 60`，`timeout_seconds: 90`）→ `tool/result`（`ABORTED_BEFORE_DISPATCH`）→ `error/abort` → `step/end(ABORTED)` → `turn/end(ABORTED)` → `session/end{stop_reason: "ABORTED", steps: 1}` |
| 列表收敛 | 该 `session_id` 只一条、`status = ended`、`parent_session_id` 仍是父、`depth = 1` |
| 父轮 | `turn/end = {MODEL_COMPLETED, steps: 2, tool_calls: 1}`；父日志 `error/abort` 计数 **0** |
| 父 `tool/result` | `outcome = OK`；载荷键只有 `content` / `outcome` / `step_id` / `tool_call_id`，**没有** `subagent`；`content` = `子会话 dcad928e… 结束（ABORTED）\n它没有留下收尾文本。` |
| 父会话可继续 | 再 `POST /messages`（「只回答一个词：ok」）→ 第二条 `turn/end` 也是 `MODEL_COMPLETED`；两次合计 `["MODEL_COMPLETED", "MODEL_COMPLETED"]` |
| 空闲根 cancel | `200 {"cancelled": false}` |
| 已收尾子 cancel | `200 {"cancelled": false}`，该子会话日志字节前后一致 |
| 未知 id cancel | `404` + `{"error": {"code": "SESSION_NOT_FOUND", …}}` |

证据文件：`/tmp/c02-real/evidence.json`（本次会话的完整快照）与 `/tmp/c02-real/sessions/*.jsonl`（父、子两份日志；本机临时目录，未入库）。

## 结论

**通过**。四条硬判据都在真实端点上成立：①`202` 在子日志闭合之前返回；②子会话按既有取消路径收尾（`ABORTED_BEFORE_DISPATCH` 是这次取消到达的边界：模型已返回、工具还没派发）；③父轮继续跑完 `MODEL_COMPLETED` 且父日志零 `error/abort`；④父 `tool/result` 仍是 `OK`、无 `subagent` 回执，读者只能从 `content` 的 `（ABORTED）` 与子日志看出取消。

**与 mock 的差异（如实记）**：mock 里子会话的取消总落在 `bash` 执行中（`TOOL_CANCELLED`），真实端点这次落在了派发之前（`ABORTED_BEFORE_DISPATCH`）——两条都是既有取消边界，语义相同；判据没有钉具体落在哪个边界。
