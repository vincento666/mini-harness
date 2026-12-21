# agent-team-restart-semantics：UAT（独立代理跑与判决）

**日期**：2026-12-21（propose 时立骨架；ADR-0025 / ADR-0050）。

执行者与判决者都不是实现者；只有 tty 交互、屏幕观感等真正需要人的场次才升级问人。本 change 全部场次都可由独立代理用 HTTP / pytest 代跑，不需要人专场。

## 环境

- 分支 `change/agent-team-restart-semantics`（基线 `exp/agent-team-0.1.5@7cf9069`）。
- 跑法：`uv run --frozen pytest tests/test_team_restart_semantics.py -q`；需要独立复核时按场次手搓 `HostServer` + `TestClient`。
- 观察表只填实际观察到的值，不填期望值。

## 场次与观察表

| 场 | 场景 | 操作 | 观察值（执行者填） | 判决 |
|---|---|---|---|---|
| U1 | 重启后成员条目形状 | 建根 + 1 成员跑完 → 新 `HostState` → `GET /sessions` | 成员 `status` / `parent_session_id` / `depth` / `parent_tool_call_id` / 键集合 | 待跑 |
| U2 | 重启后 roster 与寻址 | 同上 → `GET /sessions/{root}` / `list_agents` / `send_message(to=旧名)` | roster 条数 / `max_members` / 结果词 | 待跑 |
| U3 | 取消面 | 同上 → `POST /sessions/{member}/cancel` | 状态码 / 正文 | 待跑 |
| U4 | 恢复面 | 同上 → `POST /sessions/{member}/resume` → `POST /messages` | resume 状态码 / 视图三键 / messages 状态码 | 待跑 |
| U5 | 硬杀 | 截掉成员日志末条 `session/end` → 新 `HostState` → 列表 / `GET` / `cancel` | 是否出现 / 两个 404 的 code | 待跑 |
| U6 | 不回归 | 四道门禁与 `openspec validate … --strict` | 各命令退出码与 `TOTAL` | 待跑 |

## 判词

（执行者填：每场 PASS / FAIL / PWF，FAIL 与 PWF 必须给证据与复现路径；判决者签名与日期。）

## 不验什么

- 不验 UI / 壳（无改动）。
- 不验已收尾根会话的取消面（已知不一致，design §6）。
- 不验冷恢复与跨重启 roster 恢复（非目标）。
