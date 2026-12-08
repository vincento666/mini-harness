---
status: accepted
---

# 工具参数增量只在 chat 终端原样呈现，本件不落盘

`chat --stream` 把 provider 流里的 `tool_calls[].function.arguments` 片段按 `index` 分行、原样写 stderr（`[tool] <name> <片段>`），由 `tool_call_id` 在 `tool/call` 落盘时认领并收行；`run`、`host` 与 `--no-stream` 不装这个 sink，日志、payload 与 SSE 帧集合都不变。片段因此是纯终端投影：不拼进正文、不算「流过增量」、也不进别名或过滤链。

代价：参数在屏幕上可见但不进日志，`replay` 无法重现半截 JSON；`serve`/host 的客户端要等 P2 的统一 `session-stream` 与 P3 的 durable chunk 才看得到同等增量。chunk 信封、持久化与跨入口复用另立 ADR；P3 落地时复审并取代 ADR-0032 的「逐字帧只属于宿主」口径。
