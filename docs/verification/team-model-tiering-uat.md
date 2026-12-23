# team-model-tiering（Phase 3）UAT 场次

**状态**：**待独立代理执行与判决**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**判据来源**：`openspec/changes/team-model-tiering/specs/config-layering/spec.md`（REMOVED 1 条 + ADDED 4 条）、`specs/subagent-delegation/spec.md`（ADDED 3 条）。
**前置**：C-10 已合入（有 `team_spawn`）、C-08 已合入（预算词在 `stop_reason` 词表里）、D4 已拍板（2026-12-21 三条：preset 表即白名单 / mock 下写 `model` 直接失败 / 非法模型在装配期拒绝）。
**形状**：模型位在**成员表** `[team.presets.<name>]` 上，**没有** `[team] allowed_models`；普通 `subagent` 仍用 `[subagent].presets`，那里写 `model` 是迁移提示（`CONFIG_INVALID_VALUE`）。

## 人专场次

预计 0 个——本 change 是配置面 + 派发面，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/tiering-uat && mkdir -p /tmp/tiering-uat/sessions /tmp/tiering-uat/ws
cat > /tmp/tiering-uat/mini.config.toml <<'TOML'
[team]
enabled = true

[team.presets.explorer]
tools = ["read", "glob", "grep"]
model = "deepseek-chat"

[team.presets.implementer]
tools = ["read", "write", "edit", "bash"]
model = "deepseek-reasoner"

[team.presets.reviewer]
tools = ["read"]
TOML
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7831 \
  --config /tmp/tiering-uat/mini.config.toml \
  --provider deepseek --model deepseek-reasoner --proxy "$HTTPS_PROXY" \
  --session-dir /tmp/tiering-uat/sessions --workspace /tmp/tiering-uat/ws \
  --allow-auto-approval
```

所有请求带 `Authorization: Bearer $MINIHNS_HOST_TOKEN`。

## 场次

### U1 · 绑定生效

父会话用 `deepseek-reasoner` 起跑，让它用 `team_spawn(name="scout", preset="explorer", task="读 AGENTS.md 首段并复述")` 建一个成员。

看：成员日志每条 `model/request.model` 都是 `deepseek-chat`；父会话是 `deepseek-reasoner`；两边 `provider` / `base_url` / `api_key_env` 逐字相同。

### U2 · 未绑定即继承

用配置里的 `reviewer`（不写 `model`）建一个成员：`team_spawn(name="scout", preset="reviewer", task="读 AGENTS.md 首段并复述")`。

看：该成员每条 `model/request.model` 等于父会话的模型。

### U3 · 旧键上的模型位是硬失败

把配置改成只写 `[subagent.presets.explorer] model = "deepseek-chat"`（`[team.presets.explorer]` 去掉 `model`）后启动。

看：退出码 2、stderr 含 `CONFIG_INVALID_VALUE`、`detail` 指向 `[team.presets.explorer]`、`/tmp/tiering-uat/sessions` 里没有新日志。

### U4 · 工具面没有模型

`GET /sessions` / 会话日志里看 `session/start.tools`，并读工具定义。

看：`subagent` / `team_spawn` 的入参里没有 `model` / `tier` / `auto`；成员的工具表与其 preset 声明一致，与模型无关。

### U5 · 熔断不换模型

把 `[team.budget] max_tokens` 设成很小的值（如 50）重启，起一个成员让它被熔断。

看：成员最后一条 `turn/end.stop_reason == "TEAM_BUDGET_EXCEEDED"`、父 `tool/result` 不是完成；成员日志里 `model/request.model` 只有一个取值，没有换模型重试的第二次调用。

### U6 · 零回归

不写 `[team.presets.*].model`（只开 Team）跑一次既有普通 `subagent`。

看：`tool/result` 与文本逐字不变；`protocol=1`、`features` 两项、`capabilities` 键集不变；事件词表里没有 `model/selected`。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |
| 6 | U6 | | |
