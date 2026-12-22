# team-model-tiering（D4）UAT 场次

**状态**：**待独立代理执行与判决**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**判据来源**：`openspec/changes/team-model-tiering/specs/config-layering/spec.md`（MODIFIED + 两条 ADDED Requirement）、`specs/subagent-delegation/spec.md`（三条 ADDED Requirement）。
**前置**：`change/team-preset-hot-reload-impl@b080fbc` 已在本基线（`[team.presets.*]`、整表校验器、派生快照、热重载）；D4 已拍板（2026-12-21 三条）。

## 人专场次

预计 0 个——本 change 是配置面 + 派发面，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 形状提醒（2026-12-21 人裁）

模型位在**成员表** `[team.presets.<name>]` 上；**没有** `[team] allowed_models`。普通 `subagent` 仍用 `[subagent].presets`，那里写 `model` 是迁移提示（`CONFIG_INVALID_VALUE`，`detail` 指向 `[team.presets]`）。preset 表就是白名单。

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

**线路也要看，不能只信日志**：让成员把「实际服务方」写回正文（例：任务写成「复述首段并附上你自己这一轮请求体里的 model」），或从端点侧读请求体。服务方回的是 `deepseek-reasoner` 就是没生效——日志与线路两处必须同源（2026-12-21 的首轮就漏在这里：日志写绑定值、请求体是父的模型）。

### U2 · 未绑定即继承

再用 `preset="reviewer"` 建一个成员（该档不写 `model`）。

看：该成员每条 `model/request.model` 都等于父会话的模型（`deepseek-reasoner`）。

### U3 · 装配期是闸（三条）

3a：把 `--provider` 换成 `mock`（带一个 `--fixture`）并在配置里保留 `explorer.model` 启动。
看：退出码 2、stderr 含 `INVALID_ARGUMENT`（配置层码 `CONFIG_INVALID_VALUE` 见 `detail`）、`/tmp/tiering-uat/sessions` 里没有新日志——MUST NOT 静默忽略该键让会话跑起来。

3b：把 `explorer.model` 改成 `""` 后启动。
看：退出码 2、`detail` 点名 `explorer`，无新日志。

3c：把 `model` 写到 `[subagent.presets.explorer]` 后启动。
看：退出码 2、`detail` 指向 `[team.presets.explorer]`（迁移提示），无新日志。

### U4 · 工具面没有模型

`GET /sessions` / 会话日志里看 `session/start.tools`，并读工具定义。

看：`subagent` / `team_spawn` 的入参里没有 `model` / `tier` / `auto`；成员的工具表与其 preset 声明一致，与模型无关（把 `explorer.model` 换成另一个值，工具表逐字不变）。

### U5 · 熔断不换模型

把 `[team.budget] max_tokens` 设成很小的值（如 50）重启，起一个 `explorer` 成员让它被熔断。

看：成员最后一条 `turn/end.stop_reason == "TEAM_BUDGET_EXCEEDED"`、父 `tool/result` 不是完成；成员日志里 `model/request.model` 只有一个取值，没有换模型重试的第二次调用。

### U6 · 改表只影响下一次派生

保持 Lead 运行，把 `/tmp/tiering-uat/mini.config.toml` 里 `explorer.model` 换成另一个可用模型，再 `team_spawn` 一个 `explorer` 成员。

看：新成员每条 `model/request.model` 是新值；改表前已派生的成员日志与 `session/start.components` 逐字不变；进程 stderr 有一行 `team.presets.reload`（`applied`）。

### U7 · 零回归

不写任何 preset 的 `model`（只开 Team）跑一次既有普通 `subagent`。

看：`tool/result` 与文本逐字不变；`protocol=1`、`features` 两项、`capabilities` 键集不变；事件词表里没有 `model/selected`；子 `model/request.model` 等于父。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3a | | |
| 4 | U3b | | |
| 5 | U3c | | |
| 6 | U4 | | |
| 7 | U5 | | |
| 8 | U6 | | |
| 9 | U7 | | |
