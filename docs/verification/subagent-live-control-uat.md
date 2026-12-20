# subagent-live-control UAT

**状态**：**已跑（独立代理）**。2026-12-20 由测试工程师 Agent 在独立会话、独立上下文中执行并判决，对象 `change/subagent-live-control-impl@27e6054`；场次与观察表在此（ADR-0025 / ADR-0050）。本 change 是宿主 HTTP 面 + 委派结果面，无 tty 交互、无屏幕观感，实测 **0 个人专场次**。逐项实测见下方观察表，原始证据在 `docs/verification/subagent-live-control-uat-evidence/`。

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

> 实测版本（2026-12-20，独立代理）：fixture 没有走宿主级 `--fixture`，而是按 `POST /sessions` 的 `fixture` 字段逐会话给（与既有 CLI 黑盒判据同形）；`--workspace` 与 `--session-dir` 都给临时目录。两轮完整复跑、壳侧一场、真实端点一场的驱动与产物见 `docs/verification/subagent-live-control-uat-evidence/`。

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

## 观察表（已填：实测 / 判决）

执行方式：真实 `minihns host` 子进程 + HTTP 黑盒（自写 fixture：父派子会话、子跑 `bash sleep`），U1–U6 在两轮独立宿主上各跑一遍（`mock/run-a`、`mock/run-b`），两轮同结论。另加两场旁证：真实 `minihns web` + Chromium 观察同一取消路径（`web/`），真实端点 spot-check（`real/`，4.1）。

| 场次 | 观察项 | 期望 | 实测 | 判决 |
| --- | --- | --- | --- | --- |
| U1 | cancel 响应 | `202` + `{"cancelled": true}`，无新字段 | `202 {"cancelled": true}`，body 恰一键（两轮一致） | PASS |
| U1 | 接受即返回 | 202 时子日志未闭合 | 202 到手时子日志尾为 `… model/response → tool/call`（`bash sleep 30` 在跑），尚无 `session/end` | PASS |
| U1 | 子日志尾 | `error/abort`→`step/end`→`turn/end`→`session/end`（`ABORTED`） | 尾六类 `tool/result → tool/cancelled → error/abort → step/end → turn/end → session/end`，末条 `stop_reason=ABORTED` | PASS |
| U1 | 列表收敛 | 一条 `ended`、`running` 为 0、`depth == 1` | 该 `session_id` 恰 1 条 `status=ended`、`parent_session_id` 仍是父、`depth=1`、无 `running` 残留；条目仍九键、不含 `cancel` | PASS |
| U2 | 父 `turn/end` | `MODEL_COMPLETED`、无 `error/abort` | 父 `turn/end.stop_reason=MODEL_COMPLETED`，父日志 `error/abort` 计数 0 | PASS |
| U2 | 父 `tool/result` | `OK`、无 `subagent` 键、摘要含 `（ABORTED）` | `outcome=OK`，载荷键仅 `content/outcome/step_id/tool_call_id`，`content="子会话 <child_id> 结束（ABORTED）…"` | PASS |
| U2 | 父会话可继续 | 下一轮正常跑完 | 再 `POST /messages` → `202`，两次 `turn/end` 均为 `MODEL_COMPLETED` | PASS |
| U3 | 空闲根 | `200 {"cancelled": false}` | `200 {"cancelled": false}`，`last_seq 0→0` | PASS |
| U3 | 已收尾子 | `200 {"cancelled": false}`、日志字节不变 | `200 {"cancelled": false}`，子日志字节前后一致（`bytes_equal=True`） | PASS |
| U3 | 未知 id | `404 SESSION_NOT_FOUND` | `404 {"error":{"code":"SESSION_NOT_FOUND",…}}` | PASS |
| U3 | 不写记录 | 三次前后 `last_seq` 不变 | 子 `12→12→12→12`；根在未知 id 取消前后 `23→23` | PASS |
| U4 | 首答 | `202 {"cancelled": true}` | `202 {"cancelled": true}` | PASS |
| U4 | 第二个请求 | `202` 或 `200 {"cancelled": false}`（两种都合法） | `202 {"cancelled": true}`（仍命中活条目；200 分支由 U3 同路径覆盖） | PASS |
| U4 | 记录数 | `error/abort`、`session/end` 各恰一条 | `error/abort=1`、`session/end=1`（整份子日志计数） | PASS |
| U5 | 冻结面 | `protocol=1`、`features` 两项、`capabilities` 五键、九键 | `protocol=1`、`features=["delta","chunks"]`、`capabilities` = `allow_auto_approval/allow_danger_full_access/approval_timeout_seconds/max_sessions/queue_depth`，`GET /sessions` 每条恰九键 | PASS |
| U5 | 回执形状 | 八键、`receipt == 1` | 八键 `child_session_id/duration_ms/failure_code/receipt/status/steps/stop_reason/turns`，`receipt=1`，`child_session_id` 与列表子会话 id 一致（`status=ok`、`stop_reason=MODEL_COMPLETED`） | PASS |
| U5 | 父 SSE 帧 | 与基线逐帧一致 | 16 帧 vs 基线 `4212ba8` 同场景 16 帧：event 名与 `data` 键集合逐帧相等（值随 id/时间变化，不比字面） | PASS |
| U6 | 只动一个 | 被取消子 `ABORTED`、另一子跑完、父 `MODEL_COMPLETED` | 同批两个 `subagent` 调用各起一个 running 子；取消其一 → 被取消子 `ABORTED`、另一子 `MODEL_COMPLETED`、父 `turn/end=MODEL_COMPLETED` 且父 `error/abort=0`；两条子会话各一条 `ended` | PASS |

## 旁证（不计入 U1–U6 行，但同一条产品路径）

| 场次 | 观察 | 实测 | 判决 |
| --- | --- | --- | --- |
| 壳侧（真实 host + web + Chromium） | 取消在真实 UI 里的收敛 | 侧栏子会话行 `data-status=running` → 经 web 控制面 `POST /api/sessions/{child}/cancel` 得 `202 {"cancelled":true}` → 4.8 s 内该行 `data-status=ended`、列表 `status=ended`、子日志 `session/end(ABORTED)`、父 `MODEL_COMPLETED` 且父日志零 `error/abort`、父 `tool/result` 无 `subagent` 键 | PASS |
| 4.1 真实端点 spot-check（OpenRouter `qwen/qwen3.8-27b`，显式代理） | 真实模型下同一路径 | `202` 在子日志闭合前返回（当时止于 `model/request`）；子日志 `… tool/result(ABORTED_BEFORE_DISPATCH) → error/abort → step/end → turn/end → session/end(ABORTED)`；父 `turn/end=MODEL_COMPLETED(steps=2,tool_calls=1)`、父零 `error/abort`；父 `tool/result` = `OK` + 无回执 + `（ABORTED）`；父可再来一轮（两条 `MODEL_COMPLETED`）；`/health` 冻结面同 U5 | PASS |

## 判决

**PASS**（2026-12-20，独立代理）。U1–U6 的 17 个观察项全部成立，两轮独立宿主复跑同结论；壳侧与真实端点两场旁证同向，未发现 `ISSUES`。证据：`docs/verification/subagent-live-control-uat-evidence/`（`mock/run-a`、`mock/run-b`、`mock/baseline`、`web/`、`real/`、`scripts/`，清单与复跑方式见该目录 `README.md`）。

**证据标注**：上表所有「实测」均为 measured（命令输出 / durable 日志 / HTTP 响应 / DOM `data-status` / 截图）。两处 inferred 不参与判决：①壳侧工具卡默认折叠，`（ABORTED）` 摘要句需展开步骤才可见（壳既有折叠行为，非本 change 面）；②U4 的 200 分支本轮未在赛跑中抽到，由 U3 已收尾子同路径覆盖。

**未触碰**：`src/**`、`tests/**`、`main`、合并动作。

