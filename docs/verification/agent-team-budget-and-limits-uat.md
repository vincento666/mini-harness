# agent-team-budget-and-limits（C-08）UAT 场次

**状态**：场次已全部跑完并填了观察值（2026-12-21，基线 `deb0e67`）；**独立验收已判 PASS**（判决不在本文件）。
骨架在 propose 时立（ADR-0025 / ADR-0050）；apply 阶段补了可达性与可复制的命令，第 2 版按壳侧映射落地后刷新。
**执行者与判决者都不是实现者**：本文件只放可观察值与命令，判决由独立代理下。本 change 无 tty 交互、无屏幕观感，**0 个人专场次**。

**判据来源**：`openspec/changes/agent-team-budget-and-limits/specs/{turn-loop,subagent-delegation}/spec.md`；基线为 C-08 的 apply 分支 `change/team-budget-and-limits`（HEAD `deb0e67`）。真实端点场次另见 `docs/verification/agent-team-budget-and-limits-real-endpoint.md`。

**可达性（2026-12-21 实测，基线 `deb0e67`）**：U1–U5 五项全部可达；U4 的「壳里显示」这一半也已可达（`shell/src/core/groups.ts` 的 `STOP_LABEL` 与 `shell/src/core/notify.ts` 的 `STOP_REASON_TEXT` 各有一条「团队预算超限」，判据 `shell/tests/groups.test.ts::熔断轮显示失败态，不是已完成`，删掉映射那行即红）。**本文件不含未被实测的项**；三条没做到的事见文末「misses」。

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

`max_wall_seconds = 1`；mock 的 fixture 是毫秒级，**跑不出墙钟超限**，所以这一场用真实端点跑（一次 provider 调用 ~2.9s）：

```bash
uv run --frozen minihns run -p "说一句你好" --provider openrouter --max-steps 2 --yes \
  --proxy "$HTTP_PROXY" --config /tmp/team-budget-uat/wall.toml \
  --workspace /tmp/team-budget-uat/ws --session-dir /tmp/team-budget-uat/sessions
```

看：该步末收尾词是 `TEAM_BUDGET_EXCEEDED`、`turn/end` 与 `session/end` 同词、退出码 **6**；墙钟读数来自
`time.monotonic()`（`src/mini_harness/loop/turn_loop.py` 的 `BudgetRuntime`），不是日志 `ts` 的差——**这条是推断**
（读实现）+ 单元判据 `::test_going_over_the_wall_clock_limit_cuts_the_step_with_the_budget_word`，不是本轮独立实测。

### U3 · 步数优先

`max_steps = 2` 与命令行的 `--max-steps 2` 同时达到（两条命令都要带上 `--max-steps 2`）。

看：第二步收尾词是 `TEAM_BUDGET_EXCEEDED`，**不是** `MAX_STEPS`。

### U4 · 来源的父结果不是完成

成员被熔断，查父会话那条 `subagent` 的 `tool/result`。

看：`outcome == "TOOL_IO_FAILED"`、`subagent.stop_reason == "TEAM_BUDGET_EXCEEDED"`、`subagent.status == "io_failed"`（在既有 `SubagentStatus` 内）；父轮照常跑下一步，父日志没有 `error/abort`。

### U5 · 关闭时零回归

用 `off.toml` 重跑 U3 的同一条命令。

看：收尾词是 `MAX_STEPS`、退出码 0；`replay` 与基线逐点相等。

## 观察表（2026-12-21 实测，基线 `deb0e67`）

| # | 场次 | 原始证据（命令回读，不是转述） | 判决 |
| --- | --- | --- | --- |
| 1 | U1 token 超限 | `TEAM_BUDGET_EXCEEDED: token 60 超过上限 30`；`step/end` = `TOOL_CALLS` → `TEAM_BUDGET_EXCEEDED`，`turn/end` / `session/end` 同词；退出码 6；会话 `621d33e5` | PASS |
| 2 | U2 墙钟超限（真实端点） | `TEAM_BUDGET_EXCEEDED: 墙钟 2.9s 超过上限 1s`；三处同词（seq 6/7/8）；退出码 6；整条命令 3.672s；会话 `370fc400` | PASS |
| 3 | U3 步数优先 | `--max-steps 2` + `[team.budget] max_steps = 2`：`TEAM_BUDGET_EXCEEDED: 步数 2 达到上限 2`，第二步是预算词**不是** `MAX_STEPS`；退出码 6；会话 `5d3d49d8` | PASS |
| 4 | U4 父结果不是完成 | 真实端点 R2：父 `tool/result.outcome == TOOL_IO_FAILED`、`subagent.stop_reason == TEAM_BUDGET_EXCEEDED`、`status == io_failed`，父轮接着跑第二步；会话 `20dc741f` / 子 `c46bc634`。壳侧：`endLabelOf == 团队预算超限`（`shell/tests/groups.test.ts`） | PASS |
| 5 | U5 关闭时零回归 | 同一条 U3 命令 + `off.toml`：三处收尾词 `MAX_STEPS`、退出码 0；会话 `d8562b67` | PASS |

判决栏只记独立代理的结论（2026-12-21 PASS）；本文件的作者是实现者，不给自己判分。
本轮实跑用的是同一套配置与 fixture，目录写作 `/tmp/ub`（下表命令模板里是 `/tmp/team-budget-uat`，结构相同、可原样重跑）。

## misses（三条没做到的事，显式记账）

1. **R1–R3 的会话日志没随分支归档**：真实端点的 `.jsonl` 落在沙箱 `/tmp/c08-real/` 与 `/tmp/ub/`，回收即丢；分支里只有本文件与 `-real-endpoint.md` 里抄回的字段原文。要补只能重跑（命令与配置都在两份文档里）。
2. **`chat` 入口没有真实端点**：只有 `::test_a_real_chat_process_ends_the_session_on_the_budget_word` 这条子进程判据（mock provider 走真 CLI 进程），没在 OpenRouter 上跑过 `minihns chat`。
3. **成员数上限 8 没跑过真实 9 并发**：`maxMembers` 仍是 8，判据是 `::test_the_member_cap_is_still_eight_even_with_a_budget`（mock）；真实端点 R2 只起了 1 个成员，没验第 9 个被拒。

## 已知缺口（保留）

1. **团队合计总账**：成员各自记账（design §7 第 3 条），根 + 成员的合计上限是 deferred（用户 2026-12-21 裁定「不再动」）。
2. **NDJSON 里没有预算读数事件**：审计靠 `usage` 与步数复算（design §7 第 4 条），不新增计数事件。
3. **单次 provider 调用中途不打断**：墙钟只在步末生效（design §7 第 2 条 / F4）。
