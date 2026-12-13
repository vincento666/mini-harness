## MODIFIED Requirements

### Requirement: 计量、窗口预算与压缩呈现

壳 SHALL 在 composer 区域常驻本会话 token 计量，按内核 `usage` 同口径从 durable `model/response.payload.usage` 聚合：只认带 `step_id` 且有 usage 的响应，同一 `step_id` 后一条**替换**前一条，总量为四桶 `input_uncached` / `cache_read` / `cache_write` / `output` 逐项求和；字段只接受正整数，`input_tokens` 为整数时直接作未缓存输入，否则按 `max(prompt_tokens - cache_read, 0)` 计算；`output_tokens` 缺省或为 0 时取 `completion_tokens`。compaction 的 `model/response` SHALL 计入同一口径：它与所在步共用 `step_id`，按同键后写替换，通常被该步正式响应覆盖；若该步只有压缩响应，则按该步计入。壳内总量与 `minihns usage` 对同一日志的结果 MUST 逐桶相等（误差为 0），**该判据以未触发分页（`projection.foldedTurns == 0`）为前提**；`foldedTurns > 0` 时壳 SHALL 在计量条与账单同时标注「窗口合计 / 已折叠 N 轮」，MUST NOT 声称覆盖整会话，其合计只承诺等于同一已加载前缀按同一规则聚合的结果。无任何 usage 时计量 SHALL 显示 `—`，MUST NOT 估算。

窗口占用 SHALL 以 `session/start.payload.window` 为分母、`reserve` 为保留线，以最近一次带 usage 的 `model/response` 的 `input_uncached + cache_read + cache_write + output` 为分子（cache 桶属于输入）；占用率 `>80%` SHALL 转琥珀、`>95%` SHALL 转红并附超窗风险提示。缺 `window` 或无 usage 时 MUST NOT 渲染占用条；`window <= 0` 时 MUST NOT 渲染占用条。占用条的 `title` SHALL 同时给出 `已用 / window / reserve` 三个精确值，MUST NOT 只给前两项。

`compaction/summary` SHALL 渲染为画布中按 `seq` 位置的单条折叠行：`shadowed_range` 是 `{start, end}` 的 seq 闭区间，头行显示区间内 durable 记录条数与 `tokens_before → tokens_after`，展开显示 `summary` 正文；`start`/`end` 非整数或 `start > end` 时 SHALL 显示「已压缩」并禁止展开。该行 MUST NOT 替换其上方的 transcript，也 MUST NOT 随 `turn/end` 的过程区折叠而消失。`error/context`（含 `CONTEXT_WINDOW_EXCEEDED`）SHALL 渲染为红色可解释横幅，显示 `code` 与 `detail`，MUST NOT 再重复渲染为通用错误行。

流式速率 SHALL 按 ADR-0063 只在步定稿后用真实 usage 与实测时间差显示；「定稿」指该步已出现任意 `model/response`（无论有无 usage）或 `step/end`，「流式中」指两者都未出现，流式中显示 `…`；composer 常驻区 SHALL 显示**最近一个定稿步**的速率，MUST NOT 显示 `0` 或从字符数估算的值。定稿但无 usage 的步（取消、provider 失败、上下文溢出）SHALL 视为无速率，MUST NOT 让 `…` 残留。当该步 `usage.reasoning_tokens > 0` 且同时存在非空 `reasoning-delta` 与 `text-delta` 的首末时间边界时，SHALL 分列「思考 R tok/s · 正文 T tok/s」：`R = reasoning_tokens ÷ 思考 delta 首末秒差`，`T = max(output - reasoning_tokens, 0) ÷ 正文 delta 首末秒差`；任一条件不满足时 SHALL 只显示单一输出速率 `output ÷ 首末 chunk 秒差`，没有 chunk 时用 `model/request` → `model/response` 的 ts 差（与轨迹页同分母），MUST NOT 用比例拆分伪造正文/思考 token 数。压缩记录 MUST NOT 使整个 `step_id` 被排除在速率之外（内核里压缩与正式响应共用 `step_id`）：只跳过 `purpose == "compaction"` 的记录本身；仅当该 `step_id` 的全部记录都是压缩时才不产出速率。速率是观测值，MUST NOT 参与预算判断。

#### Scenario: 同一步后写替换

- **WHEN** 同一 `step_id` 先后有 usage `output=10` 与 `output=12` 的两条 `model/response`
- **THEN** 该步只计 12，总量不重复累加 10

#### Scenario: 与 CLI 零误差

- **WHEN** 会话未触发分页（`foldedTurns == 0`），对同一份真实日志分别运行 `minihns usage` 与壳内计量
- **THEN** 四桶总量逐项相等，steps 的 `step_id` 集合相同

#### Scenario: 分页后的窗口合计

- **WHEN** 业务事件超过分页阈值、`foldedTurns > 0`
- **THEN** 计量条与账单一同标注「窗口合计 / 已折叠 N 轮」，不出现「本会话全量」措辞；合计等于当前已加载记录的聚合

#### Scenario: 缺 usage 不猜

- **WHEN** 会话尚无带 usage 的 `model/response`
- **THEN** 计量显示 `—`，窗口占用条不渲染

#### Scenario: 窗口阈值

- **WHEN** 最近一次 usage 的分子占 `window` 的 81% 与 96%
- **THEN** 前者显示琥珀态，后者显示红色态与超窗风险提示；reserve 线位置为 `reserve/window`；占用条 `title` 含 `已用 / window / reserve` 三个值

#### Scenario: 速率分列

- **WHEN** 某定稿步 `usage.output=10`、`reasoning_tokens=4`，思考 delta 跨 1s、正文 delta 跨 2s
- **THEN** composer 显示「思考 4 tok/s · 正文 3 tok/s」；总量仍只按 `output=10` 计一次

#### Scenario: 速率缺边界不分列

- **WHEN** 该步没有 `reasoning_tokens`，或只有正文 delta 没有思考 delta
- **THEN** composer 只显示一个输出速率，不出现「思考」字样

#### Scenario: 流式中显示省略号

- **WHEN** 新一步已见 `model/request` 或 delta，但既无 `model/response` 也无 `step/end`
- **THEN** 速率位显示 `…`，不沿用上一步的数字，也不显示 `0 tok/s`

#### Scenario: 取消后省略号收敛

- **WHEN** 一步在流式中被取消，收尾写出无 usage 的 `model/response`，或 provider 失败只写 `step/end`
- **THEN** 速率位不再显示 `…`，也不显示 `0 tok/s`，而是无速率（不渲染）

#### Scenario: 压缩发生的步仍可算速率

- **WHEN** 某步装配时先发生压缩（同 `step_id` 的 `purpose=compaction` 请求/响应），随后该步正常流式并定稿 `output=20`
- **THEN** 该步速率按 `output=20` 正常显示；压缩记录不使整个 `step_id` 被排除

#### Scenario: 压缩行不替换 transcript

- **WHEN** 收到 `compaction/summary {shadowed_range: {start: 10, end: 19}, tokens_before: 1000, tokens_after: 220, summary: "…"}`
- **THEN** 画布在该 seq 位置出现一条折叠行，头行显示区间内 10 条 durable 记录与 `1000 → 220 token`；展开显示摘要；`seq < 10` 的消息仍全部可见，轮末折叠后该行仍在

#### Scenario: 压缩区间非法

- **WHEN** `shadowed_range` 不是 `{start:int,end:int}` 或 `start > end`
- **THEN** 显示「已压缩」且禁止展开，画布不崩溃

#### Scenario: 上下文超窗横幅

- **WHEN** 收到 `error/context` 且 `code` 为 `CONTEXT_WINDOW_EXCEEDED`
- **THEN** 显示红色横幅「上下文超出窗口预算」与 `detail`，通用 `error-row` 数量为 0

## ADDED Requirements

### Requirement: 用量账单与 CSV 导出

壳 SHALL 从 composer 计量条提供「用量账单」面板，显示**已加载窗口**的总量、按轮汇总与按步明细；数据源只能是 durable `model/response.payload.usage`，MUST NOT 发起网络请求、MUST NOT 读取磁盘。

按轮汇总 SHALL 以 `turn/start` 为轮边界，把该轮 seq 区间内全部带 usage 的 `model/response` 按 `step_id` 归入该步所在轮，同 `step_id` 后一条替换前一条（与内核 `collect_usage` 同构）。压缩响应与所在步共用 `step_id`，因此通常被该步正式响应覆盖；若该步只有压缩响应，则按该步计入一次。轮合计 SHALL 等于其已报告步骤之和；轮内任一 `step/start` 缺 usage 时 SHALL 标注「不完整」，但 MUST NOT 为凑完整而隐藏已报告步骤或改总数。没有 `step/start` 的轮 MUST NOT 进入账单；`step_id` 没有对应 `step/start` 的响应 SHALL 跳过。

CSV 导出 SHALL 在客户端生成（`Blob` + `URL.createObjectURL`）并下载，带 UTF-8 BOM，列固定为 `scope,id,index,input_uncached,cache_read,cache_write,output,reasoning`；行序为每步、每轮、总计，步行的 `index` 为全局步序 1..n、轮行为轮序号、总计行为空；总计行 SHALL 取全部步行之和（与 `minihns usage` 同源），畸形日志中无 `step/start` 的孤步只出现在步行与总计、MUST NOT 强行归轮。`id` 含逗号、引号或换行时 SHALL 按 RFC 4180 转义。导出 MUST NOT 包含原始事件、`summary` 正文或任何日志下载能力；MUST NOT 发起网络请求。

原始事件日志导出 SHALL 由账单面板的独立按钮触发，经既有 `GET /sessions/{id}/history/events?from=0` 全量重建 durable 事件，按 seq 升序逐条序列化为 JSONL（UTF-8 无 BOM，行 = `JSON.stringify(record)`），文件名 `events-<sessionId 前 8 位>-<yyyymmdd>.jsonl`。该导出 SHALL 使用全量历史端点而不是壳内已加载窗口，MUST NOT 新增 host 端点、MUST NOT 读宿主文件、MUST NOT 打包附件、MUST NOT 提供「复制全文」按钮；失败时 SHALL 显示错误与重试且 MUST NOT 下载半截文件，MUST NOT 影响当前活流、游标或回放状态。面板 SHALL 在按钮旁标注导出内容含完整事件 payload。

统计口径 SHALL 是**当前已加载窗口**。当 `projection.foldedTurns > 0` 时，面板与计量条 SHALL 标注「窗口合计 / 已折叠 N 轮」，MUST NOT 声称覆盖整会话；`foldedTurns == 0` 时总量 SHALL 与 `minihns usage` 逐桶相等。回放中 SHALL 只统计游标前缀，与 composer 计量同口径。

#### Scenario: 按轮汇总等于成员步之和

- **WHEN** 会话未触发分页，有 2 轮：第 1 轮 2 步 usage 各为 `input_uncached=10/20, output=3/4`，第 2 轮 1 步 `input_uncached=5, output=6`
- **THEN** 第 1 轮显示 `input_uncached=30, output=7`，第 2 轮显示 `5 / 6`，总计 `35 / 13`，与 `minihns usage` 同日志逐桶相等

#### Scenario: 不完整轮

- **WHEN** 某轮有 2 个 `step/start`，只有 1 个 `model/response` 带 usage
- **THEN** 该轮显示已报告那一步的合计并带「不完整」标记，不显示 0 或伪造缺失步

#### Scenario: 压缩响应归属

- **WHEN** 某步先写 `purpose="compaction"` 的响应，随后同一 `step_id` 写出正式响应
- **THEN** 该步只按正式响应计一次，压缩那笔不额外加进轮合计或总计；该轮步数不变

#### Scenario: 只有压缩响应的步

- **WHEN** 压缩后本步请求失败，该 `step_id` 只有压缩响应
- **THEN** 这笔 usage 按该步计入轮合计与总计一次，与 `minihns usage` 相等

#### Scenario: CSV 内容与零网络

- **WHEN** 对 2 轮 3 步的会话点「导出 CSV」
- **THEN** 下载内容以 BOM 开头，首行是固定八列表头，数据行数为 3（步）+ 2（轮）+ 1（总计）；`fetch`/`XMLHttpRequest` 调用数为 0；内容不含 `session/start` 等原始事件 JSON

#### Scenario: 折叠轮次披露

- **WHEN** `foldedTurns > 0`
- **THEN** 计量条显示「窗口合计」、面板显示「已折叠 N 轮」，合计只覆盖当前记录；不出现「本会话全量」措辞

#### Scenario: 原始事件日志导出

- **WHEN** 在账单面板点「导出事件日志」
- **THEN** 壳请求 `/sessions/{id}/history/events?from=0`，下载的 JSONL 行数等于该会话全部 durable 事件数、按 seq 升序、行内容含完整 `payload`；分页阈值不影响行数

#### Scenario: 日志导出失败

- **WHEN** 历史端点返回非 2xx 或流在 `stream/end` 前中断
- **THEN** 面板显示错误与重试入口，不生成下载文件；当前会话的活流、游标与回放状态不变

#### Scenario: 回放口径一致

- **WHEN** 回放游标停在某一 seq
- **THEN** 面板合计与 composer 计量都只统计 `seq <= 游标` 的 `model/response`
