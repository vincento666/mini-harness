# subagent-live-control UAT（骨架）

**状态**：**未跑**。本文件在 propose 时立骨架（ADR-0025 / ADR-0050）：场次与观察表在此，实现落地后由**独立代理**执行并**独立判决**（执行者与判决者都不是实现者）。本 change 是宿主 HTTP 面 + 委派结果面，无 tty 交互、无屏幕观感，预计 **0 个人专场次**；若出现需要人判断的场次，先问人「继续代跑还是人来跑」。

**判据来源**：`openspec/changes/subagent-live-control/specs/host-api/spec.md`（「取消只结束当前轮」MODIFIED + 「子会话取消句柄的登记时机」「取消子会话接受即返回」「取消子会话的响应与口径」ADDED）与 `specs/subagent-delegation/spec.md`（「子会话取消后的父结果不带回执」「子会话取消不取消父轮」）；基线 `exp/agent-team-0.1.5@edba530`。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/live-control-uat && mkdir -p /tmp/live-control-uat/sessions /tmp/live-control-uat/ws
uv run minihns host --http --host 127.0.0.1 --port 7811 \
  --provider mock --fixture <派发一个慢子会话的 fixture> \
  --session-dir /tmp/live-control-uat/sessions --workspace /tmp/live-control-uat/ws
```

`TOKEN` 取自宿主启动输出；所有请求带 `Authorization: Bearer $TOKEN`。子会话 id 从 `GET /sessions` 里 `parent_session_id` 非空、`status == "running"` 的条目取。

## 场次

### S1 · 取消一个运行中的子会话

子会话还在跑时 `POST /sessions/{child_id}/cancel`。

看：`202` 且响应体恰为 `{"cancelled": true}`（无新增字段）；子日志最后一条是 `session/end` 且 `stop_reason == "ABORTED"`；该子会话在 `GET /sessions` 里只剩一条 `ended`、没有 `running` 残留；`parent_session_id` 与 `depth == 1` 不变。

### S2 · 父轮不取消、父结果无回执

等父轮跑完，取父会话的 `GET /sessions/{parent}/history/events`。

看：父 `turn/end.stop_reason == "MODEL_COMPLETED"`；父日志没有 `error/abort`；那条 `subagent` 的 `tool/result` 里 `outcome == "OK"`、载荷**没有** `subagent` 键、`content` 摘要句含 `（ABORTED）`；父会话还能再 `POST /messages` 跑一轮。

### S3 · 口径三态

对空闲根会话、已收尾的子会话、一个从未出现过的 id 各发一次 cancel。

看：空闲根 `200 {"cancelled": false}`；已收尾子 `200 {"cancelled": false}`；未知 id `404 SESSION_NOT_FOUND`；三次都**不写任何记录**（相关日志的前后 `last_seq` 不变）。

### S4 · 普通 subagent 零回归

不碰取消，跑一次正常的子会话委派。

看：`tool/result.subagent` 仍是八键、`receipt == 1`、`child_session_id` 与列表里的子会话 id 一致；`GET /health` 的 `protocol` 仍是 `1`、`features` 仍是 `["delta","chunks"]`、`capabilities` 仍五键；`GET /sessions` 条目仍是九键。

## 观察表（待填）

| 场次 | 观察项 | 期望 | 实测 | 判决 |
| --- | --- | --- | --- | --- |
| S1 | cancel 响应 | `202` + `{"cancelled": true}`，无新字段 | | |
| S1 | 子日志尾 | `session/end`（`ABORTED`） | | |
| S1 | 列表收敛 | 一条 `ended`、`running` 为 0 | | |
| S2 | 父 `turn/end` | `MODEL_COMPLETED`、无 `error/abort` | | |
| S2 | 父 `tool/result` | `OK`、无 `subagent` 键、摘要含 `（ABORTED）` | | |
| S2 | 父会话可继续 | 下一轮正常跑完 | | |
| S3 | 空闲根 | `200 {"cancelled": false}` | | |
| S3 | 已收尾子 | `200 {"cancelled": false}` | | |
| S3 | 未知 id | `404 SESSION_NOT_FOUND` | | |
| S3 | 不写记录 | 三次前后 `last_seq` 不变 | | |
| S4 | 回执形状 | 八键、`receipt == 1` | | |
| S4 | 冻结面 | `protocol=1`、`features` 两项、`capabilities` 五键、九键 | | |

## 判决

**未判决**。填完上表并由独立代理给出 PASS / ISSUES / BLOCKED 之前，本 change 不得归档、不得合入 `main`。
