# C-10 真实端点验收（2026-12-21）

**端点**：DeepSeek（`--provider deepseek`，环境里的 `DEEPSEEK_API_KEY`）。
**出口**：环境里有 `HTTPS_PROXY`，本仓库按 ADR-0006 **不读环境代理**，因此显式传
`--proxy "$HTTPS_PROXY"`。
**入口**：`minihns host --http`（`team_spawn` 只在宿主装配 `with_team` 时存在；
`run` / `chat` 不接 Team 通道，见 C-07 的入口矩阵）。
**基线**：`change/agent-team-policy-and-roster`；**会话日志**：`/tmp/c10-real/sessions`（sandbox 内，未入库）。

## 配置

```toml
[team]
enabled = true

[subagent]
allowed_presets = ["explorer"]

[subagent.presets.explorer]
tools = ["read", "bash"]
```

```bash
uv run --frozen minihns host --http --host 127.0.0.1 --port <随机> \
  --provider deepseek --proxy "$HTTPS_PROXY" \
  --config /tmp/c10-real/mini.config.toml \
  --session-dir /tmp/c10-real/sessions --workspace /tmp/c10-real/ws \
  --allow-auto-approval
# MINIHNS_HOST_TOKEN=<随机>；请求带 Authorization: Bearer <token>
```

## R1 · 建成员 → `running` → `idle` → `team_stop` → `ended`（A2 / A5 / A6 的真实那一半）

第一次消息：

> 请严格按顺序做三件事，不要做别的：1) 调用 team_spawn，参数 `name="scout"`、`preset="explorer"`、
> `task="先用 bash 执行 sleep 5，然后只回答数字 2"`；2) 调用 wait_agent，参数 `to="scout"`、
> `timeout_seconds=90`；3) 只回复「父结束」。不要调用 team_stop。

`GET /sessions` 实测（Lead `2413dcf2fad447489e5888b59ec37ddc`，成员 `28045a4962bb4556a09ff2dfd2bef43d`）：

```
[1.1s] member status=running last_seq=4
[1.6s] member status=running last_seq=6
[6.8s] member status=idle    last_seq=14 turns=1
```

成员 `idle` 时的条目（十键、无 name / preset / roster_root）：

```json
{"session_id": "28045a4962bb4556a09ff2dfd2bef43d",
 "title": "先用 bash 执行 sleep 5，然后只回答数字 2",
 "status": "idle", "workspace": "/tmp/c10-real/ws",
 "created_at": "2026-12-21T00:45:38.967785+00:00", "last_seq": 14, "turns": 1,
 "parent_session_id": "2413dcf2fad447489e5888b59ec37ddc", "depth": 1,
 "parent_tool_call_id": "call_00_wcua3B5Nwc7NRJYG9jqP9986"}
```

第二次消息：`调用 team_stop，参数 name="scout"，然后只回复「已停」。` 之后同一 `session_id`：

```json
{"status": "ended", "last_seq": 15, "turns": 1, "depth": 1, ...}
```

Lead 的日志（`tool/call` 与 `tool/result`）：

```
('team_spawn', {'name': 'scout', 'task': '先用 bash 执行 sleep 5，然后只回答数字 2', 'preset': 'explorer'})
  → ('OK', '成员已创建：28045a4962bb4556a09ff2dfd2bef43d')
('wait_agent', {'to': 'scout', 'timeout_seconds': 90})
  → ('OK', 'scout 已经收尾')
('team_stop', {'name': 'scout'})
  → ('OK', '成员 scout 已经收尾')
```

成员日志首条与末条：

```
session/start {'entry': 'subagent', 'parent_session_id': '2413dcf2…', 'depth': 1,
               'preset': 'explorer', 'parent_tool_call_id': 'call_00_wcua3B5Nwc7NRJYG9jqP9986'}
tool/call     ['bash']
session/end   {'stop_reason': 'MODEL_COMPLETED', 'steps': 2}
```

判定：

- 成员建成后 `GET /sessions` 立刻可见，`depth=1`、父是 Lead、十键形状不变，**没有** `name` / `preset` 键；
- 轮收尾后条目仍在、状态是 `idle`（不是 `ended`），`turns=1`；`wait_agent` 对它立即返回；
- `team_stop` 返回时同一成员是 `ended`（`session/end` 已写），无 `running` 残留；
- `preset="explorer"` 确实落进子会话的 `session/start.preset`，且成员工具面只有 `read` / `bash`
  里的 `bash` 被用到（explorer 的白名单生效）。**PASS**。

## R2 · 冻结面（真实端点）

```json
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"],
 "capabilities": {"allow_danger_full_access": false, "allow_auto_approval": true,
                  "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}
```

判定：`protocol=1`、`features` 仍是两只、capabilities 无新增键。**PASS**。

## misses（没做到的事）

1. **重名与第 9 个没在真实端点跑**：这两条的判据是 mock（`tests/test_team_policy_roster.py` 的
   `::test_a_duplicate_member_name_is_refused_without_a_child_log`、
   `::test_the_ninth_member_is_refused_without_an_entry`）；真实端点只起 1 个成员。
2. **根收尾带走 idle 成员没在真实端点跑**：真实端点走的是 `team_stop`；`DELETE /sessions` /
   预算熔断 / `shutdown` 三条路径的回收是单元判据
   （`::test_the_root_close_reclaims_every_member`）。
3. **成员预算熔断没在真实端点跑**：需要另配一份 `[team.budget]`；判据是 mock
   （`::test_a_budget_cut_member_does_not_wait_for_more_messages`）。
4. **会话日志没随分支归档**：`.jsonl` 在 sandbox `/tmp/c10-real/`，回收即丢；本文件留了字段原文与命令。

## 状态与未覆盖

- R1、R2 **已跑**，证据如上。
- UAT 场次见 `docs/verification/agent-team-policy-and-roster-uat.md`；**尚未由独立代理判决**（本 change 未归档）。
