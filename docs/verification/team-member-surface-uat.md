# team-member-surface（C-06）UAT 场次骨架

**状态**：**未跑**。骨架在 propose 时立（ADR-0025 / ADR-0050），apply 阶段落盘实测记录；由独立代理在独立会话执行并判决，执行者与判决者都不是实现者。本 change 是宿主数据面 + 委派面，**预计无 tty 交互、无屏幕观感**，即 0 个人专场次；若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

**判据来源**：`openspec/changes/team-member-surface/specs/subagent-delegation/spec.md`（四条 ADDED Requirement）；基线为 C-06 的 apply 分支。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/team-member-uat && mkdir -p /tmp/team-member-uat/sessions /tmp/team-member-uat/ws
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7813 \
  --provider mock --fixture <派发两个带名字成员的 fixture> \
  --session-dir /tmp/team-member-uat/sessions --workspace /tmp/team-member-uat/ws \
  --allow-auto-approval
```

`TOKEN` 即 `MINIHNS_HOST_TOKEN`；所有请求带 `Authorization: Bearer $TOKEN`。

## 场次

### U1 · 三态可观察

派发两个成员，分别在「刚派发」「子日志出现 `turn/end` 之后」「`session/end` 之后」查条目。

看：`running` → `idle`（派生函数级，端到端 `idle` 在 C-10 之前不可达，记录里必须写明这一点）→ `ended`（活条目消失、索引里一条）。

### U2 · 读面九键不变

查 `GET /sessions` 与 `GET /sessions/{id}`。

看：每项键集合与基线逐项相同；任何响应里没有成员名字段。

### U3 · 命名与查重

同根登记两个同名成员；跨根各登记一个同名成员。

看：同根第二个登记失败、第一个不受影响；跨根两个都成功；成员 `ended` 后同名可复用。

### U4 · 额度同源

并发派 8 个成员再派第 9 个；另跑一次「7 个普通 subagent + 2 个成员」。

看：`maxMembers == MAX_ACTIVE_SUBAGENTS == 8`；第 9 个返回 `ACTIVATION_LIMIT_REACHED`、无条目残留；两套入口共用同一额度。

### U5 · 零回归

不派成员，跑既有 `subagent` 三类路径。

看：`tool/result` 与文本逐字不变；`protocol=1`、`features` 两项、`capabilities` 五键。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |
