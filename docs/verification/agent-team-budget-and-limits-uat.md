# agent-team-budget-and-limits（C-08）UAT 场次

**状态**：**未跑（本分支不含判决）**。骨架在 propose 时立（ADR-0025 / ADR-0050）；apply 阶段补了可达性与可复制的命令。**执行者与判决者都不是实现者**：由独立代理按下面的场次跑、按观察表判 PASS/ISSUES/BLOCKED。本 change 无 tty 交互、无屏幕观感，**预计 0 个人专场次**。

**判据来源**：`openspec/changes/agent-team-budget-and-limits/specs/{turn-loop,subagent-delegation}/spec.md`；基线为 C-08 的 apply 分支 `change/team-budget-and-limits`（HEAD 见分支）。真实端点场次另见 `docs/verification/agent-team-budget-and-limits-real-endpoint.md`。

**可达性（apply 期实测）**：U1 / U2 / U3 / U5 全部在本分支上可达（对应 `tests/test_team_budget.py` 的同名判据）；U4 的「父结果不是完成」可达（mock 判据 + 真实端点 R2），**壳里的显示**这一半不可达——壳的 `STOP_LABEL`（`shell/src/core/groups.ts`）与 `STOP_REASON_TEXT`（`shell/src/core/notify.ts`）没有这个新词，未知词回落成「已完成」；壳不在本 change 的白名单内，见文末「已知缺口」。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/team-budget-uat && mkdir -p /tmp/team-budget-uat/{sessions,ws}
# 三条上限各跑一次：把对应的 max_* 换成非 0，其余留 0（0 = 该维度关）
cat > /tmp/team-budget-uat/token.toml <<'EOF'
[team.budget]
max_tokens = 30
EOF
cat > /tmp/team-budget-uat/wall.toml <<'EOF'
[team.budget]
max_wall_seconds = 1
EOF
cat > /tmp/team-budget-uat/steps.toml <<'EOF'
[team.budget]
max_steps = 2
EOF
cat > /tmp/team-budget-uat/off.toml <<'EOF'
# 空的：不配置 [team.budget]
EOF
# 一个「每步都要求调工具」的 fixture：两个 read 调用 + 一次收尾
cat > /tmp/team-budget-uat/multi.json <<'EOF'
[
  {"content": "读第一遍", "finish_reason": "tool_calls",
   "tool_calls": [{"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}],
   "usage": {"input_tokens": 20, "output_tokens": 10}},
  {"content": "读第二遍", "finish_reason": "tool_calls",
   "tool_calls": [{"id": "c2", "name": "read", "arguments": {"file_path": "a.md"}}],
   "usage": {"input_tokens": 20, "output_tokens": 10}},
  {"content": "算完", "finish_reason": "stop"}
]
EOF
echo 内容 > /tmp/team-budget-uat/ws/a.md
```

命令模板（U1–U3 各换 `--config`）：

```bash
uv run --frozen minihns run -p "跑完" --provider mock \
  --fixture /tmp/team-budget-uat/multi.json \
  --config /tmp/team-budget-uat/token.toml \
  --workspace /tmp/team-budget-uat/ws --session-dir /tmp/team-budget-uat/sessions
echo "exit=$?"
```

## 场次

### U1 · token 超限

`max_tokens = 30`（一步 20+10 = 30、两步 60）。

看：`step/end` 的 `stop_reason` 依次是 `TOOL_CALLS`、`TEAM_BUDGET_EXCEEDED`；`turn/end` 与 `session/end` 同词；其后没有新的 `step/start`；退出码 **6**。

### U2 · 墙钟超限

`max_wall_seconds = 1`，fixture 里加一步慢工具（或在 `read` 前 sleep）让某步跨越 1 秒。

看：该步末收尾词是 `TEAM_BUDGET_EXCEEDED`；把日志首条 `ts` 改成两年前再重跑同一条命令**不**触发熔断（读的是单调时钟，不是 `ts` 差）。

### U3 · 步数优先

`max_steps = 2` 与命令行的 `--max-steps 2` 同时达到。

看：第二步收尾词是 `TEAM_BUDGET_EXCEEDED`，**不是** `MAX_STEPS`。

### U4 · 来源的父结果不是完成

成员被熔断，查父会话那条 `subagent` 的 `tool/result`。

看：`outcome == "TOOL_IO_FAILED"`、`subagent.stop_reason == "TEAM_BUDGET_EXCEEDED"`、`subagent.status == "io_failed"`（在既有 `SubagentStatus` 内）；父轮照常跑下一步，父日志没有 `error/abort`。

### U5 · 关闭时零回归

用 `off.toml` 重跑 U3 的同一条命令。

看：收尾词是 `MAX_STEPS`、退出码 0；`replay` 与基线逐点相等。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |

## 已知缺口（要人裁）

1. **壳显示**：熔断轮的收尾在壳里会被读成「已完成」（`stopLabelOf` 对未知词回落）。本 change 的 proposal 明写「不改壳」，白名单也没有 `shell/src`；把 `TEAM_BUDGET_EXCEEDED: "团队预算超限"` 两行加进 `groups.ts` / `notify.ts` 是一次独立的小 change，需人裁是否并入。
2. **团队合计总账**：成员各自记账（design §7 第 3 条），根 + 成员的合计上限是 deferred。
