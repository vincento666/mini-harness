# 验证契约

**日期**：2026-12-09（第一轮复核 GAPS 修正后）。这是人审的那一页；通过后进入 apply。

## 目标

宿主操作员能用一个启动开关选择审批等待多久：缺省与今天一致（300 秒后 fail-closed），`0` 改成无限等待；长空闲的事件流不会被传输层静默掐断。

## 可观察行为

1. `minihns host` 接受 `--approval-timeout SECONDS`（int `>= 0`，缺省 300）；负数在 bind 前退出 2 且 `INVALID_ARGUMENT`，非整数由解析器退出 2；两者不建日志；`run` / `chat` / `serve` 拒绝该参数（seam ⑥）
2. `> 0` 时审批超时按该秒数塌成三件套：`approval/response(UNAVAILABLE)`、`tool/result(DENIED_BY_APPROVAL)`、`error/fence(APPROVAL_UNAVAILABLE)`，不自动批准；缺省 300 行为与改动前逐点一致（seam ⑥）
3. `0` 时门拿到的 timeout 是 `None`（不是 300 或其它固定值）；HTTP 应答仍能完成该次审批（in-process 配置值 + seam ⑥ 黑盒）
4. `GET /health.capabilities.approval_timeout_seconds` 是启动 flag 的整数（缺省 300、`0` 表无限），`protocol` 仍为 `1`（seam ⑥）
5. 空闲 `/events` 每隔固定间隔收到 SSE 注释心跳；心跳无 `id` / `event` / `data`、不落日志、不参与游标、不影响其后 durable 帧的 `seq`；`/history/events` 不发（in-process + seam ⑥）
6. 问答门使用同一启动配置：`0` 时门拿到的 timeout 是 `None`、配置 `5` 时是 `5.0`；门本身在 `None` 下不自动放弃、短超时返回 `None`（in-process）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：`host --help` 含 `--approval-timeout`；`host --approval-timeout -1` → 退出 2、`INVALID_ARGUMENT`、不绑定端口、session 目录无新文件；`host --approval-timeout abc` → 退出 2、无日志；`run --approval-timeout 0 -p x` / `chat` / `serve` → 退出 2 未知参数；证据等级：跑到 |
| 2 | seam ⑥：以 `--approval-timeout 5` 起 host，mock fixture 触发 `write`，等待约 5 s → 日志含 `approval/response(decision: UNAVAILABLE)`，`tool/result` 为 `DENIED_BY_APPROVAL`，`error/fence.code` 为 `APPROVAL_UNAVAILABLE`，无 `APPROVED`；另跑缺省 300 的既有审批用例保持绿；证据等级：跑到 |
| 3 | in-process：`HostState(approval_timeout_seconds=0)` + `create_session` → `handle.env.approval_gate._timeout is None`；缺省为 `300.0`。seam ⑥：以 `--approval-timeout 0` 起 host，先轮询日志直到出现 `approval/request`，再等 0.2 s 后 POST `approve` → 200、`approval/response(APPROVED)`、`tool/result(OK)`；证据等级：跑到 |
| 4 | seam ⑥：以 `--approval-timeout 120` 与 `0` 各起一次 host → `capabilities.approval_timeout_seconds` 分别为 int `120` / `0`（`type is int`），`protocol` 为 `1`；证据等级：跑到 |
| 5 | in-process：`monkeypatch HEARTBEAT_SECONDS=0.05`，订阅空闲 `/events` → 读到一个以 `:` 开头的行；断言该帧无 `id` / `event` / `data`、日志行数不变；心跳之后追加一条 durable 记录，客户端仍按正确 `seq` 收到；`/history/events` 响应无 `:` 行；另断言 `HEARTBEAT_SECONDS == 15.0`。seam ⑥：真实 15 s 间隔下 20 s 内读到 `: keepalive`；证据等级：跑到 |
| 6 | in-process：`HostState(approval_timeout_seconds=0)` + `create_session` → `handle.env.question_gate._timeout is None`；配置 `5` → `5.0`。单元：`HostQuestionGate(timeout=None)` 在 0.2 s 后仍 pending，应答后返回答案；`HostQuestionGate(timeout=0.05)` 约 50 ms 返回 `None`；证据等级：跑到 |

## 坏法清单（变异种子）

1. 把 `0` 直接传给 `asyncio.timeout` → 立即超时（行为 3 的黑盒判据可杀）
2. 把 `0` 映射成 `300.0` 或任意固定长超时 → 行为 3 的 `_timeout is None` 判据可杀
3. flag 只写进 `/health` 而不传给门 → `5 s` 用例仍等 300 s（行为 2 可杀）
4. 负数被夹到 0、非整数被静默接受 → 行为 1 可杀
5. 把 flag 也注册到 `run` / `chat` / `serve` → 未知参数用例可杀（行为 1）
6. capabilities 读会话状态或请求参数而非启动值 → 两次启动值不同（行为 4 可杀）
7. 只给审批门传 timeout、问答门仍用常量 → 行为 6 可杀
8. 心跳带 `id: -1` 或写进日志 → 帧字段/日志断言可杀（行为 5）
9. 心跳推进 `after` 游标 → 心跳后的 durable 记录缺帧或 seq 错（行为 5 可杀）
10. 心跳跑到 `/history/events` → 历史帧断言可杀（行为 5）
11. 心跳间隔从 15 s 漂到 5 s / 19 s → 常量断言可杀（行为 5）

## 不验什么

- 运行中修改超时（flag 是启动快照，改值须重启）
- 配置键 / per-session 请求体覆盖
- 通知与移动审批（OQ17，P1.5）
- `serve` 或 `/history/events` 的心跳（非目标）
- 协议版本升级（注释心跳是加法帧）
- 无人值守入口拒绝 `0`：当前没有该入口，只作为规格里的前瞻禁令，无运行判据

## 待裁决

- 无：proposal「人裁项」1–4 已于 2026-12-09 按推荐执行（见 proposal 裁决行），剩余门禁为独立复核第二轮闭合。
