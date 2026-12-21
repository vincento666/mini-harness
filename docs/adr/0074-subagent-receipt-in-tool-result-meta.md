---
status: accepted（2026-12-19，Phase 1.3 `subagent-structured-receipt` 按此实施）
---

# 子会话结构化回执落在 `tool/result` 的 `meta`，并带版本位

`subagent` 调用的父结果除了 `outcome` 与 `content`，还要带 id、停止原因、轮数/步数与耗时；这些字段写进**同一条 `tool/result` 载荷**的 `subagent` 键（`ToolResult.meta` 的既有通道），不新增事件类型、不进 `content`、不进上下文折叠。回执带整数版本位 `receipt`（本版 `1`），只在**加字段**时递增，已有字段的语义不得改变。

**Considered Options**：① 新增 `subagent/receipt` 事件 —— 否，要动事件词表、折叠、投影与回放四处，而信息本就在这次工具调用的因果里；② 把 JSON 塞进 `content` —— 否，模型可见文本会被机器字段污染，且剪枝/预算把它当正文计费；③ 放在工具进程内的 `SubagentOutcome` 上（现状）—— 否，`tool/result` 写盘后即丢失，回放与壳都读不到；④ `ToolResult.meta`（已用于 M14b 剪枝审计，`turn_loop` 已把它合进 `tool/result`）—— 是，零新面。

**Consequences**：回执一旦写入日志就是 durable 形状，此后只能加字段、不能改语义，所以必须有版本位；读取方对缺失该键的旧日志按「未知」处理，不做默认值填充；回执 MUST NOT 含工具入参、文件内容、环境变量或凭据（照 DSH `SubagentResult.diagnostic` 的约束）；结果词（`OK` / `NETWORK_ERROR` / 既有失败词）不因回执改变（不变量 B）。代价是每个 `subagent` 调用多约 120 字节日志，收益是父日志里能直接对上子会话、看到停止原因与轮数步数。
