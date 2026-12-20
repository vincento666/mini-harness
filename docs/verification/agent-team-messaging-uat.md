# agent-team-messaging（C-07）UAT 场次骨架

**状态**：**未跑**。骨架在 propose 时立（ADR-0025 / ADR-0050），apply 阶段落盘实测记录；独立代理执行与判决。本 change 无 tty 交互、无屏幕观感，**预计 0 个人专场次**；消息气泡的渲染属 C-11，不在本场次。

**判据来源**：`openspec/changes/agent-team-messaging/specs/{subagent-delegation,goal,memory}/spec.md`；基线为 C-07 的 apply 分支。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/team-msg-uat && mkdir -p /tmp/team-msg-uat/sessions /tmp/team-msg-uat/ws
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7814 \
  --provider mock --fixture <Lead + 1 成员互发消息的 fixture> \
  --session-dir /tmp/team-msg-uat/sessions --workspace /tmp/team-msg-uat/ws \
  --allow-auto-approval
```

## 场次

### U1 · 消息在接收方下一边界可见

Lead 给成员发一条消息。

看：成员日志该 `user/message` 的 `source.kind == "agent"`、`from_session_id` 是 Lead；它落在成员自己的 `turn/start` 之后；`replay` 逐点相等。

### U2 · 轮内到达的消息不打断

成员正在跑一轮时 Lead 再发一条。

看：成员本轮内不新增该 `user/message`；本轮收尾后它才成为下一轮开启输入。

### U3 · 权威与证据

由成员消息开启 Lead 的一轮，调 `create_goal`；再试图用该消息原文做 `memory` 证据。

看：`GOAL_AUTHORITY_REQUIRED` 且无 `goal/updated`；证据校验失败、`MEMORY.md` 不变。

### U4 · 队列与人优先

成员跑一轮期间连发 64 条以上；另插一条人的消息。

看：人的消息仍按 `QUEUE_DEPTH=1` 放行且不丢；第 65 条 `send_message` 返回 `TEAM_QUEUE_FULL`；已有消息不被覆盖。

### U5 · 单写者与冻结面

看：接收方 `seq` 连续、无跳号重复；发送方日志只有自己的 `tool/call` + `tool/result`；`protocol=1`、九键、无新事件类型。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | | |
| 2 | U2 | | |
| 3 | U3 | | |
| 4 | U4 | | |
| 5 | U5 | | |
