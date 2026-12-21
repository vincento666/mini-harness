# agent-team-budget-and-limits（C-08）UAT 场次骨架

**状态**：**未跑**。骨架在 propose 时立（ADR-0025 / ADR-0050），apply 阶段落盘实测记录；独立代理执行与判决。本 change 无 tty 交互、无屏幕观感，**预计 0 个人专场次**。

**判据来源**：`openspec/changes/agent-team-budget-and-limits/specs/{turn-loop,subagent-delegation}/spec.md`；基线为 C-08 的 apply 分支。真实端点场次另见 `docs/verification/agent-team-budget-and-limits-real-endpoint.md`。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/team-budget-uat && mkdir -p /tmp/team-budget-uat/sessions /tmp/team-budget-uat/ws
# 配置里打开预算，三个维度分别置小值各跑一次
uv run --frozen minihns run --provider mock --fixture <多步 fixture> \
  --workspace /tmp/team-budget-uat/ws --max-steps 20
```

## 场次

### U1 · token 超限

`max_tokens` 设到刚好不够。

看：某步 `step/end.stop_reason == "TEAM_BUDGET_EXCEEDED"`，`turn/end` 与 `session/end` 同词；其后没有新的 `step/start`。

### U2 · 墙钟超限

`max_wall_seconds = 1`，fixture 每步 sleep 更长。

看：该步末同词收尾；换 `ts` 重写日志重跑判定不变（证明读的是单调时钟）。

### U3 · 步数优先

团队步数上限与 `--max-steps` 同时达到。

看：收尾词是 `TEAM_BUDGET_EXCEEDED`，不是 `MAX_STEPS`。

### U4 · 来源的父结果不是完成

成员被熔断，查父会话那条 `subagent` 的 `tool/result`。

看：`outcome != "OK"`、`meta.subagent.stop_reason == "TEAM_BUDGET_EXCEEDED"`、`status` 在既有 `SubagentStatus` 内；父轮继续跑完。

### U5 · 关闭时零回归

不配置 `[team.budget]` 重跑 U3 的同一条命令。

看：收尾词是 `MAX_STEPS`，`replay` 与基线逐点相等。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |
