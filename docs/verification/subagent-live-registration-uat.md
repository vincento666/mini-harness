# subagent-live-registration UAT（已跑）

**状态**：**已跑，判决 PASS**（2026-12-18，独立代理执行并判决，见文末「判决」与「证据」）。本文件在 propose 时立骨架（ADR-0025 / ADR-0050）：场次与观察表在此，实现落地后由**独立代理**执行并**独立判决**（执行者与判决者都不是实现者）。本 change 是纯宿主读面，无 tty 交互、无屏幕观感，**0 个人专场次**，全部由代理代跑。

**判据来源**：`openspec/changes/subagent-live-registration/specs/host-api/spec.md`（「会话列表与状态」+「运行中子会话的活登记」三条）；基线 `change/turn-viewport-and-rate@c3cf1ce`（0.1.5 线）。

## 跑前准备

```bash
# 独立工作区，避免污染仓库；mock fixture 里放一个会派发慢子会话的脚本
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/live-reg-uat && mkdir -p /tmp/live-reg-uat/sessions /tmp/live-reg-uat/ws
MINIHNS_HOST_TOKEN=<>=32 字符的固定串> uv run --frozen minihns host --http --host 127.0.0.1 --port 7801 \
  --provider mock --fixture <派发子会话的 fixture> \
  --session-dir /tmp/live-reg-uat/sessions --workspace /tmp/live-reg-uat/ws --allow-auto-approval
```

`TOKEN` 由启动者给定（`MINIHNS_HOST_TOKEN`，≥32 字符；宿主不打印 token），所有请求带 `Authorization: Bearer $TOKEN`。本环境 `uv` 必须带 `--frozen`。
父会话 `approval: "auto"` 需要宿主带 `--allow-auto-approval`；子会话的 `bash` 才会自动放行（子会话的审批门是 UNAVAILABLE，见 design D4）。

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

## 观察表（已填，实测值）

环境：`change/subagent-live-registration` 工作树（`src/` 最后一次改动 09:34，实测 09:36–09:37，跑的就是这一份）。宿主命令：

```bash
MINIHNS_HOST_TOKEN=<32 字符以上的固定串> \
uv run --frozen minihns host --http --host 127.0.0.1 --port 7801 \
  --provider mock --fixture /tmp/live-reg-uat/slow.json \
  --session-dir /tmp/live-reg-uat/sessions --workspace /tmp/live-reg-uat/ws --allow-auto-approval
```

所有请求带 `Authorization: Bearer <同一个 token>`。fixture 四条按调用顺序共享给父子：
父 `subagent{task:"慢任务"}` → 子 `bash{sleep 3, timeout_seconds:8}` → 子 `stop("子完成")` → 父 `stop("父结束")`。

| 场次 | 观察项 | 期望 | 实测 | 判决 |
| --- | --- | --- | --- | --- |
| S1 | 运行中子会话在 `GET /sessions` 里 | `status=running`、`depth=1`、`parent_session_id`=父 | 父轮进行中（父 `status=running`、`last_seq=7`）时列表已有子条目：`session_id=0db88ef3da0e437e9a1370e331fbe5ba`、`status=running`、`depth=1`、`parent_session_id=455d3d4e283e4329b05423606539806c`（=父）、`last_seq=-1`、`turns=0`、`workspace=/tmp/live-reg-uat/ws` | PASS |
| S1 | `title` 来源 | 委派任务正文折叠截断 | `title="慢任务"`（= `subagent.task` 原文），不是 `session_id` 前 8 位（`0db88ef3`） | PASS |
| S1 | `parent_tool_call_id` | = 父会话那次 `tool/call` 的 id | `parent_tool_call_id="call-parent-subagent"`，与 fixture 里父的 `tool_calls[0].id` 逐字相同 | PASS |
| S1 | 同一 id 的详情 | 200，`status=running`，标题同列表 | `GET /sessions/0db88ef3…` → **200**，`status=running`、`title=慢任务`、`depth=1`、`last_seq=6`（查询本身没写日志：与列表取到的 `-1` 之差来自子会话自己此后写出的记录） | PASS |
| S2 | 收尾后条目 | 一条、`status=ended` | 父轮回到 `idle` 后列表里该 `session_id` **1 条**、`status=ended`、`turns=1`、`last_seq=15` | PASS |
| S2 | 列表与详情一致 | 九字段逐项相同 | 九个字段逐项相等，按 `session_id / title / status / workspace / created_at / last_seq / turns / parent_session_id / depth` 的顺序取值是 `0db88ef3… / 慢任务 / ended / /tmp/live-reg-uat/ws / 2026-12-18T01:36:41.062018+00:00 / 15 / 1 / 455d3d4e… / 1`；两处的键集合都是这九个（列表条目收尾后不再带 `parent_tool_call_id`） | PASS |
| S2 | `last_seq` 不再增长 | 收尾后稳定 | 收尾后两次取样（间隔 1.5s）都是 `15` | PASS |
| S3 | 列表条数 | > 4 | **8** = 4 个 `running` 根（`depth=0`、`parent_session_id=null`）+ 4 个 `running` 子（`depth=1`、各挂自己父会话、`title=慢任务`、`parent_tool_call_id=call-parent-subagent`）；八个条目 `status` 全为 `running` | PASS |
| S3 | 第五个根会话 | `429 TOO_MANY_SESSIONS` | `POST /sessions` → **429**，body `{"error": {"code": "TOO_MANY_SESSIONS", "detail": "同时在跑的会话上限是 4"}}` | PASS |
| S3 | `/health` | `max_sessions=4`、`protocol=1`、`features` 两项 | `{"protocol": 1, "sessions": 4, "features": ["delta","chunks"], "capabilities": {"allow_danger_full_access": false, "allow_auto_approval": true, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}`——`capabilities` 恰为原有五键，无新增键 | PASS |
| S4 | 子日志尾部 | `session/end`（ABORTED） | `POST /sessions/cc92ee5c…/cancel` → 202 `{"cancelled": true}`；父回到 `idle`（`last_seq=12`）后子日志 `af2ba02d….jsonl` 共 13 行，末三行：`step/end{stop_reason:"ABORTED"}`(seq 10) → `turn/end{turn_id:"s1", stop_reason:"ABORTED", steps:1, tool_calls:0}`(seq 11) → **`session/end{stop_reason:"ABORTED", steps:1}`(seq 12)** | PASS |
| S4 | 残留 `running` | 0 条 | 取消后 `GET /sessions` 里该 `session_id` 的 `running` 条目 **0 条**；`ended` 条目在且只有一条（`last_seq=12`、`turns=1`、`parent_session_id=cc92ee5c…`、`depth=1`） | PASS |

**S3 的一处前置偏差（已按正确前置重跑，不计为缺陷）**：第一次在跑完 S1/S2 的同一个宿主进程上做 S3，第四个 `POST /sessions` 就拿到 429——
S1/S2 留下的那个根会话仍占一个根槽（`active_session_count` 数的是本进程持有的根会话，含已 idle 的）。
这是规格要的行为（上限只数根会话），不是被测功能出错；随后用**新起的宿主 + 空 `--session-dir`** 重跑 S3/S4，
得到上表那组干净读数（8 条 = 4 根 + 4 活子），S4 也在这次重跑里做。S1/S2 的读数取自第一次启动的宿主。

## 证据

临时现场都在 `/tmp/live-reg-uat`（宿主已 SIGTERM 收尾，端口已释放、无残留进程）：

- `/tmp/live-reg-uat/slow.json` —— 四条 mock fixture（父 `subagent` → 子 `bash{sleep 3, timeout_seconds:8}` → 子 `stop` → 父 `stop`）。
- `/tmp/live-reg-uat/s1s2.json` —— S1/S2 的原始响应体（含父轮中子条目 `last_seq=-1`、详情 `last_seq=6`、收尾后九字段比较结果全 `same:true`、`last_seq` 两次取样都是 15）。
- `/tmp/live-reg-uat/s3s4-clean.json` —— S3/S4 在干净宿主上的原始响应体（8 条列表、429 信封、`/health`、取消前后对比、子日志末三行）。
- `/tmp/live-reg-uat/sessions/<child_id>.jsonl`、`/tmp/live-reg-uat/sessions3/<child_id>.jsonl` —— S1/S2 与 S3/S4 两轮的子日志原文。

关键原文（逐字）：

```text
// S1，父轮仍在跑时的列表条目
{"session_id": "0db88ef3da0e437e9a1370e331fbe5ba", "title": "慢任务", "status": "running",
 "workspace": "/tmp/live-reg-uat/ws", "created_at": "2026-12-18T01:36:41.056010+00:00",
 "last_seq": -1, "turns": 0, "parent_session_id": "455d3d4e283e4329b05423606539806c",
 "depth": 1, "parent_tool_call_id": "call-parent-subagent"}

// S3，第五个根会话
{"error": {"code": "TOO_MANY_SESSIONS", "detail": "同时在跑的会话上限是 4"}}

// S4，子日志末行
{"schema_version": 2, "type": "session/end", "session_id": "af2ba02d9f404900b45373d5320e43a2",
 "seq": 12, "ts": "2026-12-18T01:37:47.300925+00:00", "payload": {"stop_reason": "ABORTED", "steps": 1}}
```

## 判决

**PASS**。2026-12-18 由独立代理（执行者与判决者都不是本 change 的实现者）在 `change/subagent-live-registration`
工作树上跑完 S1–S4，**12 项观察全部与期望相符**，无一项 ISSUES、无一项 BLOCKED。

要点：① 活登记在父轮进行中即可见，`depth=1`、`parent_session_id` 与 `parent_tool_call_id` 都指回父会话那次
`tool/call`，`title` 是委派任务正文而非 id 前缀；② 收尾后同一条只出现一次、变 `ended`，列表与详情九字段逐项相同、
`last_seq` 不再增长；③ 四个根各带一个活子会话时列表 8 条而第五个 `POST /sessions` 仍 429，`/health` 的
`protocol` / `features` / `capabilities` 五键一字未动（冻结面不动）；④ 父轮取消后子会话按 `ABORTED` 收尾、
列表无 `running` 残留、只有一条 `ended`。

**没有需要人专场的场次**（纯宿主读面，无 tty、无屏幕观感），故本 change 的第五道门禁（UAT）记为通过。
