# host-history-access 真实端点检查

**日期**：2026-12-09。`--provider openrouter --model qwen/qwen4-35b-a3b`，loopback host 两进程
（建会话 → 杀掉重启 → 回放 / resume）。工作目录与 session 目录都在 `/tmp`。

## 观察

| 检查 | 实测 |
|---|---|
| 日志规模 | 23 行（`session/start` … `session/end`） |
| 重启后 `GET /history/events?from=0` | 24 个 SSE 帧 = 23 条 durable + `stream/end{history_complete}`；末帧无 `id` |
| 回放前 / 回放后日志 sha256 | `1deace5a…` / `1deace5a…`（不变，零写入） |
| 重启后 `POST /resume` | 200；`status=idle`、title/workspace 来自日志、`last_seq=22` |
| resume 后日志 sha256 | `1deace5a…`（重装配零写盘） |
| resume 后续一轮 | 日志 23 → 50 行，续写同一日志、seq 续号 |

## 结论

**通过**：真实模型端点下会话跑完并结束后，跨重启的回放逐帧等于日志且以
`history_complete` 收尾；回放与重装配都不改日志字节；resume 后围栏根仍是日志里的工作区，
新轮续写同一份日志。
