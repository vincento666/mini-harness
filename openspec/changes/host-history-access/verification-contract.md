# 验证契约

**日期**：2026-12-09。这是人审的那一页；通过后进入 apply。

## 目标

host 重启后，已结束会话仍能只读逐条回放事件时间线、并能 resume 续聊；只读回放对日志零写入。

## 可观察行为

1. 重启后 `GET /sessions/{id}/history/events` 按 seq 逐条回放已结束会话的全部 durable 记录，收尾发 `stream/end(history_complete)`（seam ⑥）
2. 只读回放零写入：日志字节与 mtime 不变、索引不新增记录、会话 status 不变（seam ④/⑥）
3. 重启后 `POST /sessions/{id}/resume` 重装配索引中的已结束会话，续轮 seq 续号、围栏根仍是日志里的工作区（seam ⑥/①）
4. 坏游标 400、未知 id 404、无 token 401、日志读不动发 `stream/end(error, LOG_UNREADABLE)`（seam ⑥）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：subprocess 起 host → 建会话跑一轮 → 杀 host 重启 → history/events 帧序列与日志逐字段相等（id=seq），末帧 history_complete；证据等级：跑到 |
| 2 | seam ④/⑥：回放前后日志 sha256 与 mtime 相等、`GET /sessions` 的 last_seq 不变；证据等级：跑到 |
| 3 | seam ⑥：重启后 resume 返回 200 且续轮写入同日志 seq=last+1；新轮 write 工具越界仍被围栏拒；证据等级：跑到 |
| 4 | seam ⑥：from=-1/abc → 400；未知 id → 404；无 Authorization → 401；坏行日志 → stream/end(error)；证据等级：跑到 |

## 坏法清单（变异种子）

1. history handler 内部偷调 `resume_session`（只读变活、日志被写）
2. 重装配丢掉日志里的 workspace/围栏设置（续轮写到工作区外）
3. history 帧漏 `id`/seq（壳去重失效、重连重复）
4. 漏发终止帧（壳 F14 重连风暴）
5. 重装配接受无 `session/end` 的硬杀日志并静默续写（越过索引边界）

## 不验什么

- 偏移索引/组提交的性能（deferred）
- 子会话运行中登记与父 SSE 多路复用（OQ13①②）
- fork、history 端点 snapshot、日志批量导出（非目标）

## 待裁决

- proposal「人裁项」1–4（契约划界、history_complete、零写盘、活会话是否开读面）。