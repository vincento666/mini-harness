# 验证契约

**日期**：2026-12-09（第一轮 GAPS 修正后）。这是人审的那一页；通过后进入 apply。

## 目标

host 重启后，已结束会话仍能只读逐条回放事件时间线、并能 resume 续聊；只读回放对日志零写入。

## 可观察行为

1. 重启后 `GET /sessions/{id}/history/events` 按 seq 逐条回放已结束会话的全部 durable 记录，收尾发 `stream/end(history_complete)`（seam ⑥）
2. 只读回放零写入：日志字节与 mtime 不变、索引不新增记录、会话 status 不变（seam ④/⑥）
3. 重启后 `POST /sessions/{id}/resume` 重装配索引中的已结束会话，续轮 seq 续号、loopback-only 模式下围栏根仍是日志里的工作区（seam ⑥/①）
4. 坏游标 400、未知 id 404、无 token 401、日志读不动发 `stream/end(error, LOG_UNREADABLE)`（seam ⑥）
5. 工作区失败语义：loopback 模式目录不存在 `409 WORKSPACE_MISSING`（进错误表）；远程可达模式日志 workspace ≠ 启动固定根 `400 INVALID_ARGUMENT`，不静默改根（seam ⑥）
6. 活会话可只读回放：只送请求时刻已落盘 durable 记录后 `history_complete`，不注册句柄、不接管后续追加、status/last_seq 不变（seam ⑥）
7. 无按路径读入口：`?path=`/`?log=`/请求体路径均不读任意文件（seam ⑥）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：subprocess 起 host → 建会话跑一轮 → 杀 host 重启 → history/events 帧序列与日志逐字段相等（id=seq），末帧 history_complete；证据等级：跑到 |
| 2 | seam ④/⑥：回放前后日志 sha256 与 mtime 相等、`GET /sessions` 的 last_seq 不变；证据等级：跑到 |
| 3 | seam ⑥：重启后 resume 返回 200 且续轮写入同日志 seq=last+1；新轮 write 工具越界仍被围栏拒；证据等级：跑到 |
| 4 | seam ⑥：from=-1/abc → 400；未知 id → 404；无 Authorization → 401；坏行日志 → stream/end(error)；证据等级：跑到 |
| 5 | seam ⑥：loopback 起 host、索引会话工作区目录被移走 → resume 409 且 `error.code == WORKSPACE_MISSING`、不登记活句柄、日志零写入；远程可达（--trusted-host + --workspace /A）起 host、索引日志 workspace=/B → resume 400 INVALID_ARGUMENT、围栏根不被改成 /B；证据等级：跑到 |
| 6 | seam ⑥：对 `running` 会话请求 history/events → 只收请求时刻已落盘 durable 帧 + `history_complete`；随后会话继续跑新轮，该连接不再收到帧；`GET /sessions` 的 status/last_seq 不变；证据等级：跑到 |
| 7 | seam ⑥：`?path=/etc/passwd`、`?log=<任意路径>`、请求体带 `{"path": ...}` → 响应不含该文件内容（参数被忽略或 400）；证据等级：跑到 |

## 坏法清单（变异种子）

1. history handler 内部偷调 `resume_session`（只读变活、日志被写）
2. 重装配丢掉日志里的 workspace/围栏设置（续轮写到工作区外）
3. history 帧漏 `id`/seq（壳去重失效、重连重复）
4. 漏发终止帧（壳 F14 重连风暴）
5. 重装配接受无 `session/end` 的硬杀日志并静默续写（越过索引边界）
6. 远程固定根冲突时静默改根或落当前目录（越过 host-api 固定工作区不变量）
7. `WORKSPACE_MISSING` 误映射 404/500（错误表与 CLI 语义漂移）
8. 接受 `?path=`/`?log=`/请求体路径并按它读文件（绕过「不提供原始日志下载」）
9. 活会话回放顺带接管活句柄或推送后续追加（只读变订阅）

## 不验什么

- 偏移索引/组提交的性能（deferred）
- 子会话运行中登记与父 SSE 多路复用（OQ13①②）
- fork、history 端点 snapshot、日志批量导出（非目标）

## 待裁决

- 无：proposal「人裁项」1–6 已于 2026-12-09 经用户全按建议裁决（见 proposal 裁决行）。剩余门禁为独立复核第二轮闭合。