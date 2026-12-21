## MODIFIED Requirements

### Requirement: 计量、窗口预算与压缩呈现

壳 SHALL 在 composer 区域常驻本会话 token 计量（渲染为输入卡 / 接管条下方的 `usage-bar` 统计行），按内核 `usage` 同口径从 durable `model/response.payload.usage` 聚合：只认带 `step_id` 且有 usage 的响应，同一 `step_id` 后一条**替换**前一条，总量为四桶 `input_uncached` / `cache_read` / `cache_write` / `output` 逐项求和；字段只接受正整数，`input_tokens` 为整数时直接作未缓存输入，否则按 `max(prompt_tokens - cache_read, 0)` 计算；`output_tokens` 缺省或为 0 时取 `completion_tokens`。compaction 的 `model/response` SHALL 计入同一口径：它与所在步共用 `step_id`，按同键后写替换，通常被该步正式响应覆盖；若该步只有压缩响应，则按该步计入。壳内总量与 `minihns usage` 对同一日志的结果 MUST 逐桶相等（误差为 0），**该判据以未触发分页（`projection.foldedTurns == 0`）为前提**；`foldedTurns > 0` 时壳 SHALL 在统计行与账单同时标注「窗口合计 / 已折叠 N 轮」，MUST NOT 声称覆盖整会话，其合计只承诺等于同一已加载前缀按同一规则聚合的结果。无任何 usage 时统计行的计量数值位 SHALL 显示 `—`（`usage-empty`），MUST NOT 估算。

统计行 SHALL 位于输入卡（或接管条）下方、composer 区域最底部，使用 12px `--fg-muted`、`tabular-nums` 文本、`padding: 1px 8px`，按顺序拼接各段（缺失段连分隔符一起省略）：`{轮} 轮 {步} 步`（`usage-turns` / `usage-steps`；轮 = 已加载记录里的 `turn/start` 条数（去重键 `payload.turn_id`；缺该字段时按出现顺序编号，与 `core/metering.ts` 的 `turnUsage` 兜底一致），步 = `collectUsage(records).steps.length`（只计带 usage 的 `model/response`，流式中尚未响应的步不计））、速率组（`usage-group-metrics` 内的 `usage-tpot` / `usage-ttft`，口径见下）、`{四桶合计} tok`（`usage-total`）、`缓存 {命中率}%`（`usage-cache-hit`；命中率 = `cache_read / (input_uncached + cache_read + cache_write) × 100`，四舍五入保留 1 位小数；分母为 0 时显示 `0.0%`）、`◷{占用百分比}%`（`usage-occupancy-percent`，`round(ratio × 100)`；`windowOccupancy(records) == null` 时省略）。统计行主体 SHALL 包在 `usage-toggle` 按钮中，点击打开 `UsageBillPanel`；无 usage 时 MUST NOT 渲染 `usage-toggle`（只显示 `—`；流式中 `TPOT … · TTFT …` 仍可显示），MUST NOT 渲染 `usage-folded` 等分页注记。四桶分项数值（`usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output`，`reasoning > 0` 时 `usage-reasoning`）与窗口占用条（`usage-occupancy` + `reserve-line`）SHALL 在 `UsageBillPanel` 打开后于面板内渲染，锚点名不变；统计行 MUST NOT 渲染占用条或四桶分项。

窗口占用 SHALL 以**最后一条带 `window` 的 `model/request`** 的 `window` 为分母、以同一记录的 `reserve` 为保留线（没有这样的记录时回落 `session/start.payload.window` 与 `reserve`），以最近一次带 usage 的 `model/response` 的 `input_uncached + cache_read + cache_write + output` 为分子（cache 桶属于输入）。占用率 `>80%` 时统计行百分比 `usage-occupancy-percent` SHALL 带 `data-level="amber"` 并用琥珀色；`>95%` SHALL 带 `data-level="red"`、用红色并在其旁渲染 `occupancy-risk`「超窗风险」；`<=80%` 为 `data-level="normal"` 与 `--fg-muted`。缺 `window`、`window <= 0` 或无 usage（`windowOccupancy(records) == null`）时统计行 MUST NOT 渲染占用百分比段、`UsageBillPanel` MUST NOT 渲染占用条。占用百分比元素与 `UsageBillPanel` 内占用条（`usage-occupancy`）的 `title` 都 SHALL 同时给出 `已用 / window / reserve` 三个精确值，MUST NOT 只给前两项。

`compaction/summary` SHALL 渲染为画布中按 `seq` 位置的单条折叠行：`shadowed_range` 是 `{start, end}` 的 seq 闭区间，头行显示区间内 durable 记录条数与 `tokens_before → tokens_after`，展开显示 `summary` 正文；`start`/`end` 非整数或 `start > end` 时 SHALL 显示「已压缩」并禁止展开。该行 MUST NOT 替换其上方的 transcript，也 MUST NOT 随 `turn/end` 的过程区折叠而消失。`error/context`（含 `CONTEXT_WINDOW_EXCEEDED`）SHALL 渲染为红色可解释横幅，显示 `code` 与 `detail`，MUST NOT 再重复渲染为通用错误行。速率 SHALL 只以 TTFT 与 TPOT 两项呈现，MUST NOT 再分列思考与正文速率，也 MUST NOT 渲染 `usage-rate` 锚点。`usage-tpot` SHALL 显示「TPOT {N} tok/s」，N = 会话内**已定稿步**的 `output` 之和 ÷ 各步生成秒数之和（生成秒数 = 该步首个 `assistant/chunk` → 末个 chunk 的墙钟差；无 chunk 时用 `model/request` → `model/response` 的 ts 差），四舍五入为整数；`usage-ttft` SHALL 显示「TTFT {值}」，值为**已完成步**「`model/request` → 该步首个 `assistant/chunk`」墙钟差的算术平均，千位内 `N ms`、过千 `N.N s`。两项 SHALL 合成同一组（`usage-group-metrics`：一个 timer 图标、两项之间一个 `·`），组内 MUST NOT 出现「思考」「正文」字样。「定稿」指该步已出现任意 `model/response`（无论有无 usage）或 `step/end`，「流式中」指两者都未出现；流式中两项 SHALL 都显示 `…`（`data-state="running"`），MUST NOT 沿用上一步数字。定稿但无 usage 的步（取消、provider 失败、上下文溢出）SHALL 不进 TPOT 的分子与分母；缺 `model/request` 时刻、缺首个 chunk、或首个 chunk 早于请求（时钟回拨）的步 SHALL 从 TTFT 样本中剔除，MUST NOT 把不可用的步算成 0。压缩记录 MUST NOT 使整个 `step_id` 被排除：只跳过 `purpose == "compaction"` 的记录本身，仅当该 `step_id` 的全部记录都是压缩时才不产出。轨迹页的步级速率 SHALL 只显示该步总数（`step-speed` 的 `N tok/s`），MUST NOT 分列思考/正文。TTFT 与 TPOT 都是观测值，MUST NOT 参与预算判断。

#### Scenario: 同一步后写替换

- **WHEN** 同一 `step_id` 先后有 usage `output=10` 与 `output=12` 的两条 `model/response`
- **THEN** 该步只计 12，总量不重复累加 10

#### Scenario: 与 CLI 零误差

- **WHEN** 会话未触发分页（`foldedTurns == 0`），对同一份真实日志分别运行 `minihns usage` 与壳内计量
- **THEN** 四桶总量逐项相等，steps 的 `step_id` 集合相同

#### Scenario: 分页后的窗口合计

- **WHEN** 业务事件超过分页阈值、`foldedTurns > 0`
- **THEN** 统计行与账单一同标注「窗口合计 / 已折叠 N 轮」，不出现「本会话全量」措辞；合计等于当前已加载记录的聚合

#### Scenario: 缺 usage 不猜

- **WHEN** 会话尚无带 usage 的 `model/response`
- **THEN** 统计行计量数值位显示 `—`（`usage-empty`）；不渲染 `usage-turns` / `usage-steps` / `usage-total` / `usage-cache-hit` / `usage-occupancy-percent` 与 `usage-toggle`，也不渲染 `usage-occupancy`

#### Scenario: 窗口阈值

- **WHEN** 最近一次 usage 的分子占 `window` 的 81% 与 96%
- **THEN** 前者 `usage-occupancy-percent` 为 `data-level="amber"` 且用琥珀色；后者为 `data-level="red"`、用红色并显示 `occupancy-risk`「超窗风险」；打开账单后 `usage-occupancy` 的 `data-level` 对应、`reserve-line` 位置为 `reserve/window`，占用条与百分比的 `title` 都含 `已用 / window / reserve` 三个值

#### Scenario: 速率分列

- **WHEN** 两个已完成步的 TTFT 分别为 300ms 与 500ms，两个定稿步的 `output` 之和为 100、生成秒数之和为 10s
- **THEN** composer 统计行的同一组内显示 `TPOT 10 tok/s` 与 `TTFT 400 ms` 两项，TPOT 在左、TTFT 在右，组内只有一个 timer 图标与一个 `·`，不出现「思考」「正文」字样

#### Scenario: 速率缺边界不分列

- **WHEN** 某定稿步 `usage.output=10`、`reasoning_tokens=4`，且同时存在非空的 reasoning delta 与 text delta
- **THEN** 统计行仍只显示会话级 `TPOT` 与 `TTFT`，不出现「思考 R tok/s」「正文 T tok/s」两个分列速率，总量仍只按 `output=10` 计一次

#### Scenario: 流式中显示省略号

- **WHEN** 新一步已见 `model/request` 或 delta，但既无 `model/response` 也无 `step/end`
- **THEN** 组内显示 `TPOT … · TTFT …`（`data-state="running"`），不沿用上一步的数字，也不显示 `0 tok/s`

#### Scenario: 取消后省略号收敛

- **WHEN** 一步在流式中被取消，收尾写出无 usage 的 `model/response`，或 provider 失败只写 `step/end`，且会话再无其它可用样本
- **THEN** 两项都不再显示 `…`、也不显示 `0`，而是无该指标（不渲染）

#### Scenario: 压缩发生的步仍可算速率

- **WHEN** 某步装配时先发生压缩（同 `step_id` 的 `purpose=compaction` 请求/响应），随后该步正常流式并定稿 `output=20`
- **THEN** 该步的 20 个输出 token 与生成秒数正常进 TPOT 的分子与分母；压缩记录不使整个 `step_id` 被排除

#### Scenario: 压缩行不替换 transcript

- **WHEN** 收到 `compaction/summary {shadowed_range: {start: 10, end: 19}, tokens_before: 1000, tokens_after: 220, summary: "…"}`
- **THEN** 画布在该 seq 位置出现一条折叠行，头行显示区间内 10 条 durable 记录与 `1000 → 220 token`；展开显示摘要；`seq < 10` 的消息仍全部可见，轮末折叠后该行仍在

#### Scenario: 压缩区间非法

- **WHEN** `shadowed_range` 不是 `{start:int,end:int}` 或 `start > end`
- **THEN** 显示「已压缩」且禁止展开，画布不崩溃

#### Scenario: 上下文超窗横幅

- **WHEN** 收到 `error/context` 且 `code` 为 `CONTEXT_WINDOW_EXCEEDED`
- **THEN** 显示红色横幅「上下文超出窗口预算」与 `detail`，通用 `error-row` 数量为 0

#### Scenario: 切换模型后占用条换分母

- **WHEN** 会话从 `window=128000` 的模型切到 `window=32000` 的模型并跑完一轮
- **THEN** 账单内 `usage-occupancy` 的分母是 32000、`reserve-line` 取新 `reserve`；统计行 `usage-occupancy-percent` 与两处 `title` 的「已用 / window / reserve」三项都按新窗口，不出现旧窗口的占用率

#### Scenario: 统计行形态与四桶迁移

- **WHEN** 打开一个有 usage 与 window 的会话
- **THEN** 统计行位于输入卡下方且含 `{轮} 轮 {步} 步`、`{四桶合计} tok`、`缓存 {x.x}%`、`◷{占用}%` 文本，统计行内不存在 `usage-occupancy` 与 `usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output`；点击 `usage-toggle` 打开 `usage-bill` 后出现四桶锚点（值等于 `collectUsage(records)` 的四桶合计）与 `usage-occupancy`（含 `data-level` / `data-ratio` / `title` 三元组）、`reserve-line`
