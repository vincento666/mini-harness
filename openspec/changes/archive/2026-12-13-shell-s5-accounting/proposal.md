# shell-s5-accounting：proposal

## Why

- S3 已把 F12 的 P0 主干做完：composer 常驻四桶计量、窗口占用条、压缩行、`error/context` 横幅；但 `shell-s3-finish/proposal.md` 的「明确不做」里留了三项：**按步/按轮账单、导出 CSV、历史会话累计（F12 P2）**。前两项不依赖任何新协议，是 S5「管账」场景的直接缺口。
- S3 还把流式速率简化成「只画在轨迹页的每步行」：composer 常驻区没有 PRD F12 P0 要求的 `N tok/s`，也没有「reasoning 与正文分列」。ADR-0063 已裁掉 3s 平滑与 tokenizer 近似，但没有禁止把**已定稿步**的真实速率接进 composer。
- 窗口占用条的 hover 只给 `已用 / window`，PRD F12 要求 `已用 / window / reserve` 三个精确值。
- 上述三项全部可由 durable 事件在壳内纯计算：`model/response.usage`、`assistant/chunk`（`text-delta` / `reasoning-delta`）、`turn/start` / `step/start` / `step/end`、`session/start.window/reserve`。**预期零 `src/` 改动、零协议新增、零新运行时依赖。**

## What Changes

- **composer 常驻速率（F12 P0 收口）**：composer 计量条 SHALL 显示最近一个定稿步的速率。流式中（该步既无 `model/response` 也无 `step/end`）显示 `…`；定稿后按 ADR-0063 用真实 `usage.output` 与实测 chunk 时间差计算。`usage.reasoning_tokens > 0` 且该步同时有 `reasoning-delta` 与 `text-delta` 的首末时间边界时，SHALL 分列「思考 R tok/s · 正文 T tok/s」（R = reasoning_tokens ÷ 思考 delta 首末差，T = output − reasoning_tokens ÷ 正文 delta 首末差）；否则 SHALL 只显示一个输出速率。定稿但无 usage（取消/失败/溢出）SHALL 收敛为无速率，MUST NOT 残留 `…` 或显示 `0`。压缩记录 MUST NOT 使整个 `step_id` 被排除。它只是观测值，MUST NOT 参与预算判断。
- **窗口占用 hover 补齐**：占用条 SHALL 在 `title` 中显示 `已用 / window / reserve` 三个精确值，不再只给前两项。
- **用量账单面板（F12 P2 前半）**：点 composer 计量条 SHALL 打开「用量账单」面板，含**已加载窗口**的总量、**按轮汇总**、**按步明细**。按轮汇总 SHALL 以 `turn/start` 分轮、按 `step_id` 归步并同键后写替换（与 `minihns usage` 同构；压缩响应与所在步共用 `step_id`，通常被正式响应覆盖）；轮内任一步缺 usage 时 SHALL 标注「不完整」，但 MUST NOT 隐藏已报告步骤的合计。`foldedTurns == 0` 时总量 MUST 与 `minihns usage` 逐桶相等；`foldedTurns > 0` 时计量条与账单一同标「窗口合计 / 已折叠 N 轮」，MUST NOT 声称整会话。回放中 SHALL 与 composer 同口径只统计游标前缀。
- **CSV 导出（F12 P2 后半）**：账单面板 SHALL 提供 CSV 下载，**客户端生成**（Blob + `URL.createObjectURL`），UTF-8 BOM，列固定为 `scope,id,index,input_uncached,cache_read,cache_write,output,reasoning`，含每步、每轮、总计行；MUST NOT 发网络请求、MUST NOT 导出原始事件或 `summary` 正文（聚合账单 ≠ 原始日志导出）。
- **原始事件日志导出（v0.14 人裁，ADR-0064）**：账单面板 SHALL 另提供「导出事件日志 JSONL」，由既有 `GET /sessions/{id}/history/events?from=0` 全量重建 durable 事件并按 seq 逐条写 JSONL 下载；不新增 host 端点、不读宿主文件、不打包附件、不提供「复制全文」。该导出不受壳内分页窗口限制；失败时面板显示明确错误，不留半截文件。
- **测试与门禁**：core 纯函数 vitest、组件 RTL、Playwright mock E2E；真实会话 fixture 与 `minihns usage` 逐桶对账。`scripts/shell-gates.sh` 继续作门禁。

## 明确不做

- 不做**历史会话累计**（F16 P2）：数据源是 `minihns usage` 离线口径，host 没有 usage 汇总端点（B 账 `usage API` 未裁）；本 change 只承诺壳内当前会话。
- 不做 3s 指数平滑与流中实时 tok/s：ADR-0063 仍然有效；chunk 没有 token 数，没有 tokenizer 就无法给出真实流中速率。
- 不做成本/价格估算：mini 无 pricing 配置，PRD 也未要求；预算仍以四桶与 `window`/`reserve` 为准。
- 不做按模型/按 provider 分组、日期范围、缓存命中率、TTFT 与 model/tool 墙钟时间、导入 JSON（DSH 实验统计页有这些；本 change 只做总量/按轮/按步三段）。
- 不做 host 侧日志导出端点、ZIP 附件打包、宿主文件路径写盘与「复制全文」按钮；原始事件日志只走壳内 JSONL 导出（ADR-0064，`/history/events?from=0` 重建）。
- 不改轨迹页的展示形态与 `minihns usage` CLI；但轨迹页的步速率与 composer 共用同一计算，顺带修掉「压缩发生在该步时整步被排除」的缺陷（显示形状不变，数值恢复正确）。
- 不做通知、移动审批（OQ17）、多用户、usage API（B 账）。

## DSH 对齐（一手 npm 包文档，2026-12-13 抓取）

- `@deepseek-ai/dsh-session-stats` 0.0.1-rc.5，<https://www.npmjs.com/package/@deepseek-ai/dsh-session-stats>：注册 `sessionStats` 投影，**whole-log** 折出 turn/step 计数与 LLM/tool/首 token/decode 墙钟时间；`steps` 数 `step/end`；`turns` 数「至少有一个已闭合 step 的不同轮」；`decodeMs`/`decodeTokens` 取「首个 token → assembled message」与 provider 回报的输出 token，只在两个边界都有的步上累计；「counts are log-scoped, not surface-scoped」，分页与压缩不能改变整会话数字。
- `@deepseek-ai/dsh-client-ui-chat` 0.1.2-alpha.2，<https://www.npmjs.com/package/@deepseek-ai/dsh-client-ui-chat>：**Turn token usage**——已完成的 Turn 显示可展开用法行，条件为「已加载窗口含 `turn/start` 且每个已开始的模型尝试都回报安全、精确的 usage」；缺失的可选桶省略；不完整或自相矛盾的记账**隐藏整条披露**而不是给部分合计。
- `@deepseek-ai/dsh-client-ui-conversation` 0.0.1-rc.1，<https://www.npmjs.com/package/@deepseek-ai/dsh-client-ui-conversation>：常驻骨架的滚动区承载 **sticky composer stack（stats dock + input docks + bar）**——会话统计坞与输入框同粘；Think 行暴露 live reasoning throughput。
- `@deepseek-ai/dsh-client-ui-trajectory` 0.0.1-rc.1，<https://www.npmjs.com/package/@deepseek-ai/dsh-client-ui-trajectory>：选中记录打开本地 inspector，显示 token usage、duration、Input、Output、Timing。
- `@deepseek-ai/dsh-experimental-client-ui-stats` 0.2.2-alpha.2，<https://www.npmjs.com/package/@deepseek-ai/dsh-experimental-client-ui-stats>：Chat/Trajectory 旁的 Statistics tab，Turn 行展开为 Step，含 context/output token、cache hit、TTFT、model/tool time、output speed；有 host 的 `sessionStats` + `tokenUsage` 投影时合计覆盖整会话，否则退回已加载窗口并标 **`Window total`**；压缩是「log-only transaction, not a step」，其行明确排除在 turn 与 totals 的步求和外。
- `@deepseek-ai/dsh-session-log-export` 0.0.1-rc.5，<https://www.npmjs.com/package/@deepseek-ai/dsh-session-log-export>：官方原始日志 ZIP 下载（host `/export` + 头部按钮，含附件与后压包）；mini 采其「原始日志可导出」的产品判断，但落成壳内经 `/history/events?from=0` 重建的 JSONL（无 host 端点、无附件打包），记 `simplified`（ADR-0064）。

结论只用 `aligned / simplified / deferred / unverified`：

- **aligned**：用量按「轮 / 步」结构化而不是只算模型可见表层；按轮以 `turn/start` 为边界、累计真实 provider usage；速率用真实输出 token 与实测跨度的比值，缺边界或 usage 的步不进入速率；`Window total` 的披露措辞与 DSH 无投影时的退回一致。
- **simplified**：DSH 由 host 的 `sessionStats` + `tokenUsage` 投影折整份日志，mini 由壳从已加载 durable 事件纯函数折（无新投影端点）；DSH 整轮记账不完整时隐藏合计，mini 显示已报告步骤之和并标「不完整」（PRD 要求与 `minihns usage` 零误差，隐藏会让合计不可对账）；DSH 的完整度能看到每次重试尝试，mini 的 `model/retry` 无 usage，只能退到「每步有响应」；DSH 统计坞是整会话平均 decode 速率、分母到 assembled message，mini composer 是最近定稿步、分母到末个 chunk，故 mini 速率略偏高（与轨迹页同口径）；DSH 实验统计页把压缩排除在轮/总计步求和外，mini 必须复刻 `minihns usage` 的「同 `step_id` 后写替换」口径才能零误差；原始日志导出由 host ZIP 降为壳内 JSONL（无附件、无 host 端点）；聚合账单 CSV 无官方对照（官方只有原始日志 ZIP 与 copy 控件），mini 按 PRD P2 自己实现。
- **deferred**：历史会话累计（需 host 的 `tokenUsage`/usage 汇总端点，B 账）；按模型/provider/日期分组；成本估算；缓存命中率、TTFT、model/tool 墙钟时间与 Statistics tab 的完整体（本 change 只要速率与三段账单）。
- **unverified**：composer 四桶分列与流中实时 tok/s 无官方一手文本（官方只有 sticky stats dock 与 Think 行的 live reasoning throughput；第三方 `dsh-token-usage` / `dsh-tokmeter` 只作佐证）；聚合账单 CSV 的官方形态不存在。实现按 PRD 与 mini 既有 spec 走，一手资料补齐后可升级。

## 人裁（2026-12-13）

- S5（管账）按「壳内收口 F12」推进：速率接入 composer、hover 补 reserve、按步/按轮账单 + CSV；历史会话累计留 B 账，等 usage API 立项。
- 认可把「与 `minihns usage` 零误差」限定在 `foldedTurns == 0`，分页时强制披露「窗口合计 / 已折叠 N 轮」。
- 允许原始事件日志下载：走壳内 JSONL（ADR-0064），不开 host 导出端点、不打包附件、不做「复制全文」。
