# host-approval-timeout：UAT 场次与观察表（骨架）

**性质**：ADR-0025 / ADR-0050 的第三半验收。执行者与判决者都 MUST 不是实现者；本文件在 propose 时立骨架，apply 后由独立代理填观察表。**观察表没填完不得归档、不得合入 main。**

**环境**：本机 loopback；mock provider；临时目录；不需要真实端点。审批用 `approval=ask`（请求体不给 `approval`）与一个先 `write` 再收尾的 fixture。

## 场 0：夹具与启动

```bash
work=$(mktemp -d)
mkdir -p "$work/ws" "$work/sessions"
cat > "$work/write.json" <<'JSON'
[
  {"content":"写一个文件","finish_reason":"tool_calls",
   "tool_calls":[{"id":"call-1","name":"write",
                  "arguments":{"file_path":"notes.md","content":"hello\n"}}]},
  {"content":"写完了","finish_reason":"stop"}
]
JSON
export MINIHNS_HOST_TOKEN="uat-approval-token-$(printf 'x%.0s' {1..32})"
PORT=19593
start_host() {  # $@ = 额外 flag
  uv run python -m mini_harness.cli.main host --http --port $PORT \
    --provider mock --fixture "$work/write.json" \
    --workspace "$work/ws" --session-dir "$work/sessions" "$@" &
  echo $! > "$work/host.pid"
  for _ in $(seq 1 100); do curl -sf "http://127.0.0.1:$PORT/health" >/dev/null && break; sleep 0.1; done
}
stop_host() { kill "$(cat "$work/host.pid")" 2>/dev/null; wait "$(cat "$work/host.pid")" 2>/dev/null; }
AH="Authorization: Bearer $MINIHNS_HOST_TOKEN"   # 除 /health 外所有 curl 都要带
```

每场一个干净的 `$work/sessions` 与 `$work/ws`（或每场换 `PORT`），避免上场的日志污染。

## 场 1：缺省不回归

`start_host`（不加 flag）→ `GET /health`。
**期望**：`capabilities.approval_timeout_seconds` 为 int `300`；创建会话、发一条消息、在 5 s 内 `POST /approvals/call-1 {"decision":"approve"}` → 200、`approval/response(APPROVED)`、`notes.md` 存在。

## 场 2：有界 flag 生效

`start_host --approval-timeout 5` → 触发审批后不回答。
**期望**：约 5 s 后日志写 `approval/response(decision: UNAVAILABLE)`，`tool/result` 为 `DENIED_BY_APPROVAL`，`error/fence.code` 为 `APPROVAL_UNAVAILABLE`；`notes.md` 未创建；没有 `APPROVED`。

## 场 3：零不是立即超时

`start_host --approval-timeout 0` → 触发审批，**先轮询日志等到 `approval/request`**，再等 0.2 s，然后 `POST /approvals/call-1 {"decision":"approve"}`。
**期望**：等待期间没有 `UNAVAILABLE`；批准返回 200、`approval/response(APPROVED)`、工具结果为 `OK`、`notes.md` 存在。

## 场 3b：零的长等待（关键场，≥310 秒）

`start_host --approval-timeout 0` → 触发审批后不回答，保持 > 310 s。
**期望**：全程没有 `approval/response(UNAVAILABLE)`；期间**第一条**额外消息返回 `202` 且 `queued: true`，**第二条**额外消息返回 429 `SESSION_BUSY`；`POST /cancel` 后等待塌成 `UNAVAILABLE`，已排队的消息随后开新轮。执行者可用 `sleep 310` 取证；若机器休眠导致时间不足，改用可观测的时间戳证明「超过 300 s 仍未塌」。

## 场 4：capabilities 跟随 flag

分别以 `--approval-timeout 120` 与 `--approval-timeout 0` 启动 → `GET /health`。
**期望**：`approval_timeout_seconds` 分别为 int `120` / `0`（`type is int`）；`protocol` 仍为 `1`；`features` 仍为 `["delta","chunks"]`。

## 场 5：空闲心跳

`start_host` 后创建会话（不触发轮），用 `curl -N -H "$AH" --max-time 20` 订阅 `/events`。
**期望**：20 s 内至少出现一行 `: keepalive`；该行没有 `id:` / `event:` / `data:`；会话日志行数不变。再请求 `/sessions/$SID/history/events?from=0`，响应里没有任何 `:` 注释行。

## 场 6：入口边界

**期望**：`minihns host --http --approval-timeout -1` 退出 2、stderr 含 `INVALID_ARGUMENT`、端口未监听、session 目录无新日志；`minihns host --http --approval-timeout abc` 退出 2 且无日志；`minihns run --approval-timeout 0 -p x`、`minihns chat --approval-timeout 0`、`minihns serve --approval-timeout 0` 均退出 2（未知参数）。

## 场 7：问答门同配置（依赖人裁项 3）

用第二个 fixture（question_id 取 `tool_calls[].id`，固定为 `q-1`）：

```bash
cat > "$work/ask.json" <<'JSON'
[
  {"content":"问一下","finish_reason":"tool_calls",
   "tool_calls":[{"id":"q-1","name":"ask_user",
                  "arguments":{"question":"选一个","options":["a","b"]}}]},
  {"content":"收到","finish_reason":"stop"}
]
JSON
# 启动时把 --fixture 换成 "$work/ask.json"
```

分别观察：

- `--approval-timeout 5`：不回答 `POST /sessions/$SID/questions/q-1`，约 5 s 后问题以未决收尾（`tool/result` 说明问题不可用），没有无限挂起；
- `--approval-timeout 0`：等日志出现 `question/asked` 后，等 0.2 s 再 `POST /sessions/$SID/questions/q-1 {"answer":"a"}`（带 `$AH`）→ 200，轮继续。

**期望**：两场分别证明问答门跟随同一配置；若人裁「只管审批门」，本场删除并在规格中删去问答门句。

## 需人场次

无（全部可代跑）。场 3b 需要 ≥310 s 的等待，执行者可用 `sleep` 取证。

## 观察表（待填）

| 场次 | 执行者 | 判决 | 证据 | 备注 |
|---|---|---|---|---|
| 1 |  |  |  |  |
| 2 |  |  |  |  |
| 3 |  |  |  |  |
| 3b |  |  |  |  |
| 4 |  |  |  |  |
| 5 |  |  |  |  |
| 6 |  |  |  |  |
| 7 |  |  |  |  |

**总结论**：（待填）
