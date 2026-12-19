# subagent-live-registration UAT（骨架）

**状态**：**未跑**。本文件在 propose 时立骨架（ADR-0025 / ADR-0050）：场次与观察表在此，实现落地后由**独立代理**执行并**独立判决**（执行者与判决者都不是实现者）。本 change 是纯宿主读面，无 tty 交互、无屏幕观感，预计 **0 个人专场次**；若出现需要人判断的场次，先问人「继续代跑还是人来跑」。

**判据来源**：`openspec/changes/subagent-live-registration/specs/host-api/spec.md`（「会话列表与状态」+「运行中子会话的活登记」三条）；基线 `change/turn-viewport-and-rate@c3cf1ce`（0.1.5 线）。

## 跑前准备

```bash
# 独立工作区，避免污染仓库；mock fixture 里放一个会派发慢子会话的脚本
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/live-reg-uat && mkdir -p /tmp/live-reg-uat/sessions /tmp/live-reg-uat/ws
uv run minihns host --http --host 127.0.0.1 --port 7801 \
  --provider mock --fixture <派发子会话的 fixture> \
  --session-dir /tmp/live-reg-uat/sessions --workspace /tmp/live-reg-uat/ws
```

`TOKEN` 取自宿主的环境变量 `MINIHNS_HOST_TOKEN`（至少 32 字符）；所有请求带 `Authorization: Bearer $TOKEN`。

## 场次

### S1 · 运行中就能查到子会话

发一条会派发子会话的消息，**在父轮结束前**轮询 `GET /sessions`。

看：出现 `status == "running"` 且 `parent_session_id` 等于父会话 id 的条目；`depth == 1`；`title` 是委派任务正文（不是 id 前 8 位）。

### S2 · 收尾后收敛且不重复

父轮结束后再取一次 `GET /sessions` 与 `GET /sessions/{child_id}`。

看：同一 `session_id` 只出现一条、`status == "ended"`；列表与详情的九个字段逐项相同；`last_seq` 不再增长。

### S3 · 子会话不占根配额

四个根会话各派一个仍活着的子会话，然后尝试 `POST /sessions` 第五个。

看：`GET /sessions` 条数 > 4；第五个仍是 `429 TOO_MANY_SESSIONS`；`GET /health` 的 `capabilities.max_sessions` 仍是 4、`protocol` 仍是 1、`features` 仍是 `["delta","chunks"]`。

### S4 · 父取消不留 running

子会话运行中 `POST /sessions/{parent}/cancel`。

看：子日志尾部是 `session/end`（`ABORTED`）；列表里没有该 `session_id` 的 `running` 条目，`ended` 条目在。

## 观察表（待填）

| 场次 | 观察项 | 期望 | 实测 | 判决 |
| --- | --- | --- | --- | --- |
| S1 | 运行中子会话在 `GET /sessions` 里 | `status=running`、`depth=1`、`parent_session_id`=父 | | |
| S1 | `title` 来源 | 委派任务正文折叠截断 | | |
| S2 | 收尾后条目 | 一条、`status=ended` | | |
| S2 | 列表与详情一致 | 九字段逐项相同 | | |
| S3 | 列表条数 | > 4 | | |
| S3 | 第五个根会话 | `429 TOO_MANY_SESSIONS` | | |
| S3 | `/health` | `max_sessions=4`、`protocol=1`、`features` 两项 | | |
| S4 | 子日志尾部 | `session/end`（ABORTED） | | |
| S4 | 残留 `running` | 0 条 | | |

## 判决

**未判决**。填完上表并由独立代理给出 PASS / ISSUES / BLOCKED 之前，本 change 不得归档、不得合入 `main`。
