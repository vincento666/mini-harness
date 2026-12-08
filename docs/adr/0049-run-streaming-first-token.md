---
Status: accepted
---

# ADR-0049：首 token 作为 durable 指标，不落 delta

`minihns run` 的流式首 token 时间要进 E1 报告，但 H2 的 `model/delta` 是 ephemeral、不落日志。选择在 `model/response.payload` 增加 `first_token_ms` / `streamed` 两个字段，由回合循环在收到第一个非空 delta 时记时；`run --stream` 是 opt-in，默认输出契约不变。

代价：`model/response` payload 多两个观测字段，所有读取方要容忍；首 token 包含 reasoning delta，不拆正文/思考。另一个方案是落 delta 或解析 stdout，前者违反 H2 的 ephemeral 约束，后者把评测绑到终端格式，均不采用。
