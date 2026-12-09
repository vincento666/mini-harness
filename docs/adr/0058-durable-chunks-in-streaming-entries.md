---
status: accepted
---

# 流式入口的 chunk 是 durable 过程记录，非流式入口不落

`chat --stream` / `run --stream` / `serve --stream` / `host` 把每个 `StreamChunk` 写成一条 `assistant/chunk`（payload 与 P2 `model/chunk` 的 `data` 同形、带 `seq`、参与 `Last-Event-ID`）；非流式入口不装 sink，日志逐点不变。chunk 只作过程事实，`fold` / 预算 / `replay` 忽略，`model/response` 仍是模型上下文与定稿的唯一真相；原样保留、不脱敏、不截断，追加失败按 `LOG_WRITE_FAILED` 终止。溢出重试沿用 ADR-0032 的「重试只在首 delta 之前」，并加强为「本次 attempt 产生任何 chunk 之后不重试」，避免两次 attempt 的片段混块。本 ADR 取代 ADR-0032 的「逐字帧不落日志」。

Considered options：继续全部 ephemeral——否，重连与事后回放看不到过程，P3 的壳前置无法满足；所有会话无条件落——否，`chat --no-stream` / `run` 默认的日志形状与体积会被一起改掉；DSH 式存储打包——否，`seq` 与游标语义复杂化，留待体积成为真实问题时再议。

Consequences：流式日志体积随模型输出线性增长，相对当前 mini 的基线，一次长回复可多一到两个数量级（相对 DSH 的差别主要在连续工具参数未打包）；`assistant/chunk` 进入事件词表，旧版本二进制读新日志会因词表外类型失败（已知前向不兼容）；兼容 `model/delta` / `reasoning/delta` 帧保留为 live-only，是否删除留给 `host-protocol-freeze`；`?snapshot=1` 不补当前步骤的过程 chunk。
