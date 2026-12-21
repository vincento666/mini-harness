# shell-agent-team-mvp（C-11）UAT 场次

**状态**：**待独立代理执行与判决**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**判据来源**：`openspec/changes/shell-agent-team-mvp/specs/{host-api,web-shell}/spec.md`。
**前置**：C-04 + C-10 已合入；宿主开了 Team（`[team] enabled = true` + 两个 preset）。

## 人专场次

**本 change 有 1 个人专场次**（U6 的面板观感与交互密度）。执行前先问人：「继续代跑，还是人来跑？」——人不答就按代跑处理并在观察表里标「代跑」。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/shell-team-uat && mkdir -p /tmp/shell-team-uat/sessions /tmp/shell-team-uat/ws
cat > /tmp/shell-team-uat/mini.config.toml <<'TOML'
[team]
enabled = true
[team.presets.explorer]
tools = ["read", "glob", "grep"]
TOML
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7841 \
  --config /tmp/shell-team-uat/mini.config.toml \
  --provider mock --fixture <Lead 声明 team_spawn 的 fixture> \
  --session-dir /tmp/shell-team-uat/sessions --workspace /tmp/shell-team-uat/ws \
  --allow-auto-approval
# 壳：npm run dev（指向该宿主），浏览器打开
```

## 场次

### U1 · 能力协商

看 `GET /health`。

看：`capabilities.agent_team === true`、`protocol === 1`、`features` 仍是 `["delta","chunks"]`、既有五键都在。

### U2 · 端点形状

`GET /sessions/{root}/team`。

看：顶层 `max_members == 8`；每行是十键 + `member`（六键名与 C-06 投影一致）；`GET /sessions` 仍是十键；用成员 id 查询返回空 `members`。

### U3 · 面板与轻任务板

壳上打开一个带两个成员的根会话。

看：面板两行，名字 / preset / 状态 / 最近活动与端点响应逐项相等；任务板两卡；没有「新建任务 / 认领 / 重开」入口。

### U4 · 三态与失败态

让一个成员跑完一轮（`idle`）、一个被预算熔断（把 `[team.budget] max_tokens` 调小）。

看：前者卡片「空闲」仍可被消息唤醒；后者卡片显示「团队预算超限」，**不显示「已完成」**。

### U5 · 打开与停止

点开 `running` 成员，再点停止。

看：打开走 `/events?snapshot=1`、composer 只读、没有 `POST /messages` / `/resume`；停止只发一次 `POST /sessions/{member}/cancel`，行随后变「已结束」，无 `running` 残留。

### U6 · 观感与回退（人专场次）

（a）开 Team 的根会话；（b）不开 Team 的宿主。

看：（a）面板与既有会话头/侧栏的视觉层级不打架、两行不挤、名字可读（人眼判决）；（b）界面与既有无 Team 形态逐像素同构，无空面板、无报错。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |
| 6 | U6（人专） | | |
