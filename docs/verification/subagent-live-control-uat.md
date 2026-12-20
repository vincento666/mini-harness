# subagent-live-control UAT

**状态**：**未跑**。本文件在实现阶段落盘（tasks 4.2；ADR-0025 / ADR-0050）：场次与观察表在此，由**独立代理**执行并**独立判决**（执行者与判决者都不是实现者）。本 change 是宿主 HTTP 面 + 委派结果面，无 tty 交互、无屏幕观感，预计 **0 个人专场次**；若出现需要人判断的场次，先问人「继续代跑还是人来跑」。

**判据来源**：`openspec/changes/subagent-live-control/specs/host-api/spec.md`（「取消只结束当前轮」MODIFIED +「子会话取消句柄的登记时机」「取消子会话接受即返回」「取消子会话的响应与口径」ADDED）与 `specs/subagent-delegation/spec.md`（「子会话取消后的父结果不带回执」「子会话取消不取消父轮」）；基线 `exp/agent-team-0.1.5@4212ba8`。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/live-control-uat && mkdir -p /tmp/live-control-uat/sessions /tmp/live-control-uat/ws
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7811 \
  --provider mock --fixture <派发一个慢子会话的 fixture> \
  --session-dir /tmp/live-control-uat/sessions --workspace /tmp/live-control-uat/ws \
  --allow-auto-approval
```

`TOKEN` 即 `MINIHNS_HOST_TOKEN`；所有请求带 `Authorization: Bearer $TOKEN`。子会话 id 从 `GET /sessions` 里 `parent_session_id` 非空、`status == "running"` 的条目取。子会话日志在 `--session-dir` 下按 `<child_id>.jsonl` 命名。

## 场次

### U1 · 取消一个运行中的子会话

子会话还在跑时 `POST /sessions/{child_id}/cancel`。

看：`202` 且响应体**恰为** `{"cancelled": true}`（无新增字段）；202 到手时子日志**尚未**闭合（证明「接受即返回」）；随后子日志最后一条是 `session/end` 且 `stop_reason == "ABORTED"`，尾四类依次是 `error/abort` → `step/end` → `turn/end` → `session/end`；该子会话在 `GET /sessions` 里只剩一条 `ended`、没有 `running` 残留；`parent_session_id` 与 `depth == 1` 不变。

### U2 · 父轮不取消、父结果无回执

等父轮跑完，取 `GET /sessions/{parent}/history/events`。

看：父 `turn/end.stop_reason == "MODEL_COMPLETED"`；父日志没有 `error/abort`；那条 `subagent` 的 `tool/result` 里 `outcome == "OK"`、载荷**没有** `subagent` 键、`content` 摘要句含子会话 id 与 `（ABORTED）`；父会话还能再 `POST /messages` 跑一轮并正常收尾。

### U3 · 口径三态与「不写记录」

对空闲根会话、已收尾的子会话、一个从未出现过的 id 各发一次 cancel。

看：空闲根 `200 {"cancelled": false}`；已收尾子 `200 {"cancelled": false}` 且该子会话日志字节前后不变；未知 id `404 SESSION_NOT_FOUND`；三次都不改变相关会话的 `last_seq`。

### U4 · 重复取消与收尾赛跑

对同一个仍在跑的子会话连发两次 cancel。

看：第一次必为 `202 {"cancelled": true}`；第二个请求 `202`（仍命中活条目）或 `200 {"cancelled": false}`（已收尾）**都算合法**（design §4「幂等」；判据的可观察事实是记录数）；子日志里 `error/abort` 与 `session/end` **各恰一条**；子会话收尾后再取消仍是 `200 {"cancelled": false}`，日志不再增长。

### U5 · 冻结面与普通委派零回归

不碰取消，另建一个根会话跑一次正常的子会话委派，同时取 `GET /health`。

看：`protocol` 仍是 `1`、`features` 仍是 `["delta","chunks"]`、`capabilities` 仍五键；`GET /sessions` 条目仍是九键；成功委派的 `tool/result.subagent` 仍是八键回执（`receipt == 1`）、`child_session_id` 与列表里的子会话 id 一致；父 SSE 帧序列与基线逐帧一致。

### U6 · 取消只影响那一个子会话（并行两子）

一次委派派两个并行子会话（模型同批两个 `subagent` 调用），只取消其中一个。

看：被取消的那个 `ABORTED` 收尾，另一个照常跑完；父轮 `MODEL_COMPLETED`、父日志无 `error/abort`；两条子会话在列表里各一条 `ended`。

## 观察表（待填）

| 场次 | 观察项 | 期望 | 实测 | 判决 |
| --- | --- | --- | --- | --- |
| U1 | cancel 响应 | `202` + `{"cancelled": true}`，无新字段 | | |
| U1 | 接受即返回 | 202 时子日志未闭合 | | |
| U1 | 子日志尾 | `error/abort`→`step/end`→`turn/end`→`session/end`（`ABORTED`） | | |
| U1 | 列表收敛 | 一条 `ended`、`running` 为 0、`depth == 1` | | |
| U2 | 父 `turn/end` | `MODEL_COMPLETED`、无 `error/abort` | | |
| U2 | 父 `tool/result` | `OK`、无 `subagent` 键、摘要含 `（ABORTED）` | | |
| U2 | 父会话可继续 | 下一轮正常跑完 | | |
| U3 | 空闲根 | `200 {"cancelled": false}` | | |
| U3 | 已收尾子 | `200 {"cancelled": false}`、日志字节不变 | | |
| U3 | 未知 id | `404 SESSION_NOT_FOUND` | | |
| U3 | 不写记录 | 三次前后 `last_seq` 不变 | | |
| U4 | 首答 | `202 {"cancelled": true}` | | |
| U4 | 第二个请求 | `202` 或 `200 {"cancelled": false}`（两种都合法） | | |
| U4 | 记录数 | `error/abort`、`session/end` 各恰一条 | | |
| U5 | 冻结面 | `protocol=1`、`features` 两项、`capabilities` 五键、九键 | | |
| U5 | 回执形状 | 八键、`receipt == 1` | | |
| U6 | 只动一个 | 被取消子 `ABORTED`、另一子跑完、父 `MODEL_COMPLETED` | | |

## 判决

**未判决**。填完上表并由独立代理给出 PASS / ISSUES / BLOCKED 之前，本 change 不得归档、不得合入 `main`。
