# host-history-access：UAT 场次与观察表（骨架）

**性质**：ADR-0025 / ADR-0050 的第三半验收。执行者与判决者都 MUST 不是实现者；本文件在 propose 时立骨架，apply 后由独立代理填观察表。**观察表没填完不得归档、不得合入 main。**

**环境**：本机 loopback 一组 + 远程可达一组（`--trusted-host` + 固定 `--workspace`）；mock provider，不需要真实模型端点；所有文件写临时目录，不写仓库。

## 场 0：夹具与启动

```bash
work=$(mktemp -d)
mkdir -p "$work/ws" "$work/sessions"
printf '[{"content":"收到","finish_reason":"stop"}]' > "$work/fixture.json"
export MINIHNS_HOST_TOKEN="uat-hist-token-$(printf 'x%.0s' {1..32})"
AUTH="Authorization: Bearer $MINIHNS_HOST_TOKEN"
PORT=19591
uv run python -m mini_harness.cli.main host --http --port $PORT \
  --provider mock --fixture "$work/fixture.json" \
  --workspace "$work/ws" --session-dir "$work/sessions" &
```

建会话、跑一轮、正常结束，记 `SID`、日志路径、回放前 `sha256` 与 `mtime`。

## 场 1：重启后只读回放

杀 host 重启 → `GET /sessions/$SID/history/events?from=0`。
**期望**：帧序列与日志 durable 记录逐字段相等（`id`=seq），末帧 `stream/end(history_complete)`；无 ephemeral/snapshot 帧。

## 场 2：只读零写入

连续两次全量回放。
**期望**：日志 sha256 与 mtime 不变；`GET /sessions` 的 status/last_seq 不变；索引不新增记录。

## 场 3：游标与错误面

`Last-Event-ID: N` 续读；`from=-1`、`from=abc`；未知 id；无 Authorization；坏行日志。
**期望**：续读只送 seq>N；坏游标 400；未知 id 404；无 token 401；坏行 → `stream/end(error, LOG_UNREADABLE)` 后关。

## 场 4：跨重启 resume 续聊

重启后 `POST /sessions/$SID/resume` 再发一条消息（loopback-only 组）。
**期望**：resume 200；重装配本身零写盘；续轮写同日志 seq=last+1；**loopback-only 模式下**围栏根仍是日志里的工作区（越界 write 仍被拒）；远程组按场 5② 的固定根规则判。

## 场 5：工作区失败语义

① loopback：移走索引会话的工作区目录后 resume；② 远程可达组：`--workspace /A` 启动、索引日志 workspace=/B 后 resume。
**期望**：① 409 `WORKSPACE_MISSING`、不登记活句柄、零写入；② 400 `INVALID_ARGUMENT`、围栏根不被改成 /B。

## 场 6：硬杀日志边界

构造无 `session/end` 的硬杀日志所在目录启动 host，对其 id POST resume。
**期望**：404（不在索引）；CLI `--resume` 仍按缺口条款处理（补闭合或报告缺口，不改既有记录）。

## 场 7：终止帧不触发重连

客户端收 `stream/end(history_complete)` 后观察是否发起第二次请求。
**期望**：不重连（F14 视同业务终止）；对照：物理断线（杀 host）应重连。

## 场 8：活会话只读回放

会话处于 `running`（用长 fixture 或审批挂起制造活态）时请求 `GET /sessions/$SID/history/events?from=0`，随后让会话继续跑。
**期望**：只收请求时刻已落盘 durable 帧 + `history_complete`；后续追加不推给该连接；status/last_seq 不变。

## 场 9：无按路径读入口

`?path=/etc/passwd`、`?log=<abs>`、请求体 `{"path": ...}`。
**期望**：不返回该文件内容（参数被忽略或 400）；与「不提供原始日志下载」一致。

## 需人场次

无（全部可代跑）。若出现屏幕观感/tty 交互类观察需求，先问人「继续代跑还是人来跑」。

## 观察表（待填）

| 场 | 执行者 | 判决（PASS / PWF / FAIL / SKIP） | 证据路径 | 备注 |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |
| 7 | | | | |
| 8 | | | | |
| 9 | | | | |
| 6 | | | | |
| 7 | | | | |