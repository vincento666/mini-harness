# agent-team-policy-and-roster（C-10）UAT 场次

**状态**：**待独立代理执行与判决**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**判据来源**：`openspec/changes/agent-team-policy-and-roster/specs/{subagent-delegation,config-layering,assistant-tools}/spec.md`。
**前置**：C-06 / C-07 / C-08 已在同一基线；`[team] enabled = true` 且 `[subagent]` 里有 `allowed_presets`（成员 preset 复用这份白名单，不建 `[team.presets]`）。
**承接**：C-06 的 U1（`idle`）、U3（命名与查重）、U4（额度）三场在 C-06 的端点上不可达，**在本 change 补齐**；C-06 不重复跑。

## 人专场次

预计 0 个——本 change 是宿主数据面 + 工具面，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/team-policy-uat && mkdir -p /tmp/team-policy-uat/sessions /tmp/team-policy-uat/ws
cat > /tmp/team-policy-uat/mini.config.toml <<'TOML'
[team]
enabled = true
[subagent]
allowed_presets = ["explorer", "implementer"]
[subagent.presets.explorer]
tools = ["read", "glob", "grep"]
[subagent.presets.implementer]
tools = ["read", "write", "edit", "bash"]
TOML
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7821 \
  --config /tmp/team-policy-uat/mini.config.toml \
  --provider mock --fixture <Lead 声明 team_spawn 的 fixture> \
  --session-dir /tmp/team-policy-uat/sessions --workspace /tmp/team-policy-uat/ws \
  --allow-auto-approval
```

所有请求带 `Authorization: Bearer $MINIHNS_HOST_TOKEN`。真实端点那一半（provider `deepseek` + `--proxy`）走 `tasks.md` 4.1，不在本表。

## 场次

### U1 · 建成员与可见性

Lead 调 `team_spawn(name="scout", task="读 AGENTS.md 首段并复述", preset="explorer")`。

看：`GET /sessions` 立刻出现一条 `status=running`、`depth=1`、`parent_session_id` 是 Lead；`list_agents` 能按名字列出它；`GET /sessions` 每项仍是十键（不含 `name` / `preset`）。

### U2 · 重名（C-06 的 U3 接续）

再调一次同名 `scout`。

看：结果是 `TEAM_NAME_TAKEN`；`sessions/` 目录没有新增子日志；列表里 `scout` 仍只有一条，状态与 `last_seq` 不变。

### U3 · idle 与唤醒（C-06 的 U1 接续）

等成员的第一轮收尾（不派新消息）。

看：`status` 变 `idle`（**不是 `ended`**），条目仍在，子日志末条 `turn/end`；再 `send_message(to="scout", …)` 之后它回到 `running`、`turns` +1。

### U4 · 额度（C-06 的 U4 接续）

一个 Lead 连派 8 个成员，再派第 9 个；另跑一次「7 个普通 subagent + 2 个成员」。

看：第 9 个返回 `ACTIVATION_LIMIT_REACHED`、无条目残留；两套入口共用同一份额度（第 8 个成功、第 9 个被拒）。

### U5 · 停止与回收

`team_stop("scout")`；再对一个不存在的名字调一次；然后让一个带 2 个 `idle` 成员的 Lead 收尾。

看：第一次返回时 `scout` 已 `ended`、无 `running` 残留；第二次是 `TEAM_TARGET_UNKNOWN`；Lead 收尾后它的两个成员都 `ended`。

### U6 · 边界

在 plan 模式下调 `team_spawn`；再让一个成员在自己的轮里调 `team_spawn`。

看：前者 `DENIED_BY_PLAN` 且以「计划模式：」开头、无子日志；后者 `DEPTH_EXCEEDED`；成员审批门仍是 `UNAVAILABLE`。

### U7 · 零回归

不写 `[team]` 段起一次会话，跑既有普通 `subagent` 三类路径。

看：`tool/result` 与文本逐字不变；`protocol=1`、`features` 两项、`capabilities` 键集不变；事件词表没有新增 durable 类型。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |
| 6 | U6 | | |
| 7 | U7 | | |
