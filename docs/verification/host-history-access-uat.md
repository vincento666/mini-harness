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
| 1 | independent-agent | PASS | `/tmp/a4-uat-20261209/case-main/field1.json`、`field1-history.txt` | 重启后 `from=0` 回放 10 条 durable，帧 11（含终止帧）；逐条 `id=seq`、`data` 与日志记录逐字段相等，无 snapshot/ephemeral 帧；末帧 `stream/end`、`reason=history_complete`、无 `id`。 |
| 2 | independent-agent | PASS | `/tmp/a4-uat-20261209/case-main/field2.json` | 连续两次全量回放：日志 sha256 `679ff5…` 与 mtime_ns 完全不变；`GET /sessions` 该条 status=ended、last_seq=9 不变，索引条数 2→2。 |
| 3 | independent-agent | PASS | `/tmp/a4-uat-20261209/case-main/field3.json`、`field3-badline.txt`、`field3-unknown-valid.json` | `Last-Event-ID: 5` 只送 seq>5（首帧 6，4 帧）；`from=-1`/`from=abc`→400 INVALID_ARGUMENT；合法但未知 id（32 个 0）history/resume 均 404；无 Authorization→401；坏行日志→`stream/end(error, LOG_UNREADABLE)`。畸形 id `deadbeef` 被 32 位 hex 校验拒为 400（与 404 的「未知」不同）。 |
| 4 | independent-agent | PASS | `/tmp/a4-uat-20261209/case-main/field4.json` | 重启后 resume 200 且重装配零写盘（前后 sha256/mtime 相同）；续轮首条 seq=10=last(9)+1，写同一日志；围栏根仍是日志工作区；越界 write 得 `error/fence.code=OUTSIDE_WORKSPACE`、`tool/result=DENIED_BY_FENCE`，目标文件未创建。 |
| 5 | independent-agent | PASS | `/tmp/a4-uat-20261209/case-ws/field5-1.json`、`case-remote/field5-2.json` | ① 移走工作区后 resume→409 `WORKSPACE_MISSING`，日志零写入，索引仍 ended、无活句柄。② `--trusted-host app.example --os-write-deny --workspace wsA` 启动成功（探针可用）：日志 workspace=wsB 的 resume→400 `INVALID_ARGUMENT` 且零写入；create 带 wsB 同样 400，带 wsA 201 且视图 workspace=wsA（固定根未被改）。 |
| 6 | independent-agent | PASS | `/tmp/a4-uat-20261209/case-kill/field6.json` | 删掉日志末行 `session/end` 后重启：POST resume→404 `SESSION_NOT_FOUND`，日志字节不变。CLI `chat --resume` 退出 0，既有字节前缀不变，仅追加一条 `session/end` 补闭合（符合「补闭合或报告缺口、不改既有记录」）。 |
| 7 | independent-agent | PWF | `/tmp/a4-uat-20261209/case-main/field1.json`、`field1-history.txt` | 帧本身已验证：`event: stream/end`、`data.reason=history_complete`、无 `id`，且连接随即结束。仓库无 web 壳客户端，「F14 视同业务终止、不发起第二次请求」无法端到端观察，故记 PWF 而非 PASS。 |
| 8 | independent-agent | PASS | `/tmp/a4-uat-20261209/case-live/field8.json`、`field8-history.txt` | 会话 running、已落盘至 seq=7 时请求回放：0.001s 返回 9 帧（末 durable id=7）+ `history_complete`；回放前后 status=running、last_seq=7 不变，日志 sha256 不变；之后会话续跑到 seq=15 未推给该连接。 |
| 9 | independent-agent | PASS | `/tmp/a4-uat-20261209/case-main/field9.json` | `?path=/etc/passwd`、`?log=/etc/passwd`、GET 带体 `{"path":...}` 均 200 且只回放本会话帧；响应不含 `root:` 或 passwd 前几行内容，无按路径读文件入口。 |

**总结论**：场 1–6、8、9 全部 PASS；场 7 在协议层（终止帧形状与连接结束）通过，因仓库无 web 壳客户端、重连行为不可端到端观察而记 PWF。本 UAT 未发现 FAIL；观察表已填完。