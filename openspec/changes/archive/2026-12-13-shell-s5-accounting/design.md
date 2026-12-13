# shell-s5-accounting：design

## 1. 形状（数据与接口）

### 1.1 `core/metering.ts` 新增

```ts
export interface RateView {
  /** 最近一个定稿步的总输出速率；不可算时为 null。 */
  output: number | null;
  /** 思考速率；usage.reasoning_tokens > 0 且思考/正文两类 delta 都有首末边界时才非 null。 */
  reasoning: number | null;
  /** 正文速率；与 reasoning 同时非 null 才表示「分列」。 */
  text: number | null;
  /** 仍有未定稿步：composer 显示 `…`。 */
  running: boolean;
  /** 该视图来自哪个 step；running 时为正在跑的那一步。 */
  step_id: string | null;
}

export function latestRate(records: readonly EventRecord[]): RateView | null;
```

```ts
export interface TurnUsage {
  turn_id: string;
  /** 1-based，按 `turn/start` 出现顺序。 */
  index: number;
  step_ids: string[];
  steps: StepUsage[];
  total: Usage;
  reasoning: number;
  /** 该轮每个 `step/start` 都有带 usage 的响应；压缩响应不参与完整度判断。 */
  complete: boolean;
}

export function turnUsage(records: readonly EventRecord[]): TurnUsage[];
```

```ts
export interface CsvInput {
  sessionId: string;
  report: UsageReport;
  turns: TurnUsage[];
}

/** 列固定：scope,id,index,input_uncached,cache_read,cache_write,output,reasoning。 */
export function usageCsv(input: CsvInput): string;
```

`Usage` / `StepUsage` / `UsageReport` / `stepSpeeds` / `collectUsage` / `windowOccupancy` 形状不变。

### 1.2 组件

- `UsageBar` 新增 props：`sessionId: string | null`、`foldedTurns: number`。新增 testid：`usage-rate`（`data-state=running|settled`）；账单入口沿用既有 `usage-toggle`（点它打开面板），不再新增第二个入口名。
- 新增 `UsageBillPanel`：props `{ records, sessionId, foldedTurns, onClose }`；testid `usage-bill`、`usage-bill-total`、`usage-bill-turn`、`usage-bill-step`、`usage-bill-incomplete`、`usage-bill-folded-note`、`usage-bill-csv`、`usage-bill-log`、`usage-log-error`、`usage-bill-close`。
- `Composer` 把 `currentSessionId` 与 `projection.foldedTurns` 传给 `UsageBar`。

## 2. 机制（谁在何时做什么）

### 2.1 速率

`latestRate` 单次遍历 durable 记录，按 `step_id` 收集：

| 边界 | 来源 |
|---|---|
| 正文首/末 | `assistant/chunk` 且 `payload.type == "text-delta"`、`payload.text != ""` |
| 思考首/末 | `assistant/chunk` 且 `payload.type == "reasoning-delta"`、`payload.text != ""` |
| 总首/末 | 任意 `assistant/chunk` 的首/末（与 `stepSpeeds`/轨迹页同口径，含 `block-start`/`block-end`） |
| 定稿 | 该步出现任意 `model/response`（**无论有没有 usage**）或 `step/end` |
| token | 该步最后一个非 `purpose=compaction` 的 `model/response.usage` |

- **排除粒度是单条记录**：只跳过 `payload.purpose == "compaction"` 的记录，MUST NOT 因压缩把整个 `step_id` 排除——内核里压缩请求/响应复用当前步的 `step_id`（`turn_loop.py` 先写 `step/start`，再压，再发本步请求），按步排除会连带丢掉该步自己的 delta 与正式响应。仅当某 `step_id` 的**全部**记录都是压缩（没有非压缩 request/chunk/response）时才不为它产出速率。
- `running=true` 的条件是「该步已见非压缩 `model/request` 或 delta，且既无 `model/response` 也无 `step/end`」，取 seq 最大的那一步；取消收尾写的 `model/response` 没有 usage，provider 失败/溢出只写 `step/end`，三种情况都必须让 `…` 收敛为「无速率」。
- 取 seq 最大的**已定稿**步：`output = usage.output`；总跨度 = 首末 chunk 差，**没有 chunk 时退化为 `model/request` → `model/response` 的 ts 差**（与 `stepSpeeds` 既有语义一致）；`tokensPerSecond = round(output / 秒)`，`output<=0` 或跨度 `<=0` 时为 null。定稿但无 usage（取消/失败）→ 无速率，不显示 `…` 也不显示 `0`。
- 分列条件：`reasoning_tokens > 0` 且思考首末、正文首末都存在。`R = round(reasoning_tokens / 思考跨度秒)`，`T = round(max(output - reasoning_tokens, 0) / 正文跨度秒)`；任一为 null 则 `reasoning=text=null`，退回单值。
- token 数只来自 provider usage，不从 chunk 字符数估算。

### 2.2 按轮汇总

`turnUsage` 单次遍历：

1. `turn/start` 开一轮（`turn_id` 非空字符串，否则 `#<index>`）。
2. `step/start` 把 `step_id` 记入当前轮；当前轮缺失时丢弃该步（畸形日志不崩溃）。
3. `model/response` 带 usage：
   - 一律按 `step_id` 归入该步所在轮，同 `step_id` 后写替换（与内核 `collect_usage` 完全同构）。
   - 压缩响应复用当前步的 `step_id`：它先写、本步正式响应后写，因此通常被覆盖，**不单独进轮/总计**；若该步只有压缩响应（压缩后请求失败），它作为该步 usage 计入，与 `minihns usage` 一致。
   - `step_id` 没有对应 `step/start` 的响应（畸形日志）跳过，不崩溃。
4. 只输出 `step_ids.length > 0` 的轮；`complete = 该轮每个 step_id 都有响应`。压缩没有独立的 `step/start`，不参与 `complete`。
5. 尚无 usage 的步计入 `step_ids` 但不计入 `steps`；轮合计只加已报告步骤，UI 标「不完整」。

### 2.3 CSV

- 行序：先每步（`scope=step`，`index` 为**全局步序** 1..n，与 `collectUsage().steps` 顺序一致），再每轮（`scope=turn`，`index` 为轮序号），最后总计（`scope=total`，`id=sessionId`，`index` 为空）。
- 总计行取**全部步行之和**（即 `collectUsage().total`），不是轮行之和：畸形日志里 `step_id` 没有 `step/start` 的孤步只出现在步行与总计，不强行归轮；良构日志两者相等。
- 每行八列，数值用 `String(int)`；`id`/`sessionId` 含逗号、引号、换行时按 RFC 4180 加引号并把 `"` 转 `""`。
- `usageCsv` 不写 BOM；组件写文件时前置 `\ufeff`，保证 Excel 正确识别中文。
- 文件名 `usage-<sessionId 前 8 位>-<yyyymmdd>.csv`；`sessionId` 为 null 时用 `session`。

### 2.4 面板与下载

- 点 `usage-toggle`（原「四桶摘要」按钮）从「行内展开按步列表」改为打开 `UsageBillPanel`；行内 `usage-steps` 退役，按步明细移进面板。
- 面板是一个 `role="dialog" aria-modal="true"` 的覆盖层：Esc、关闭按钮、点遮罩关闭。
- 下载用 `Blob` + `URL.createObjectURL` + 临时 `<a download>`，`revokeObjectURL` 在点击后立即调用；CSV **零 `fetch`**。
- `foldedTurns > 0` 时面板顶部显示「已折叠 N 轮（更早记录不在当前窗口），合计只覆盖已加载窗口」。
- 回放中 `records` 已由 Composer 按游标前缀过滤，面板与 composer 同口径。

### 2.5 原始事件日志导出（ADR-0064）

- 面板另有 `usage-bill-log` 按钮：调用 `runtime/controller.ts` 新增的 `fetchHistoryRecords(sessionId, signal)`，走既有 `GET /sessions/{id}/history/events?from=0`，收集所有 durable 帧直到 `stream/end(history_complete)`，返回按 seq 排序的 `EventRecord[]`。
- 该请求 MUST NOT 复用壳内 `projection.records`（它可能被分页截头），也 MUST NOT 影响当前活流、游标或回放状态。
- 序列化：每条记录 `JSON.stringify(record) + "\n"`（字段顺序与 `EventRecord` 声明一致），UTF-8 无 BOM，扩展名 `.jsonl`，文件名 `events-<sessionId 前 8 位>-<yyyymmdd>.jsonl`。
- 允许且仅允许这一个按钮发网络请求；等待期间按钮禁用并显示「导出中…」，失败（HTTP 非 2xx、流中断、无 `stream/end`）显示 `usage-log-error` 文案与重试入口，MUST NOT 下载半截文件。
- 导出内容含完整事件 payload（含 `summary` 与模型输入输出），这是与账单 CSV 的关键区别；面板在按钮旁标注「含完整事件内容」。

## 3. 语义（默认值、边界、错误）

| 情形 | 行为 |
|---|---|
| 无 usage 或速率不可算 | 计量显示 `—`；速率不渲染（不是 `0 tok/s`） |
| 有未定稿步 | 速率显示 `…`，即使上一步有值 |
| 步定稿但无 usage（取消/失败/溢出） | 速率不渲染；MUST NOT 停留在 `…` 或显示 `0` |
| `reasoning_tokens == 0` 或缺某类 delta 边界 | 只显示输出总速率 |
| 步只有 reasoning（无正文） | 总速率仍可算；`text=null` → 不分列，只显示总值 |
| `output < reasoning_tokens` | 正文 token 取 `max(..., 0)` |
| 轮内缺 usage | 轮合计 = 已报告步之和 + 「不完整」标记 |
| 轮无 `step/start` | 不进行账单（拒绝/空轮不记账） |
| 压缩响应 | 复用当前步 `step_id`，同键后写替换；通常被本步正式响应覆盖，不单独计；该步只有压缩响应时按步计入（与 `minihns usage` 一致）；不增加步数、不影响完整度 |
| 压缩发生在某步 | 只跳过压缩记录本身；该步的 delta 与正式响应照常参与速率（MUST NOT 整步排除）；只有压缩记录的 `step_id` 不产出速率 |
| 畸形 payload | 缺 `step_id`/usage/时间戳的记录跳过；不崩溃 |
| `foldedTurns > 0` | 计量条与账单都标注「窗口合计」/「已折叠 N 轮」；不做整会话承诺 |
| CSV 含逗号/引号/换行 | RFC 4180 转义 |
| 回放 | 只统计 `seq <= replay.cursor` 的记录 |
| 日志导出成功 | 逐行 JSONL、行数等于 `history/events` 的 durable 帧数、按 seq 升序；文件名 `events-*.jsonl` |
| 日志导出失败 | 面板显示错误与重试；不生成下载、不写半截文件；当前活流与游标不受影响 |
| 无 sessionId | 账单仍可看；CSV 文件名用 `session`；「导出事件日志」按钮禁用 |

## 4. 与 DSH 的差异（详见 proposal「DSH 对齐」）

- DSH 用 host 的 `sessionStats` + `tokenUsage` 投影折整份日志（无投影时统计页退回已加载窗口并标 `Window total`）；mini 两个投影都没有，只能壳内折**已加载窗口**。分页阈值 2000 条业务事件、按整轮截头，因此 `foldedTurns > 0` 时必须沿用 DSH 的「Window total」措辞，不声称整会话。此差异记 `simplified`；触发条件（真实长会话需要精确整会话账单）到了再裁 usage API。
- DSH 的 Turn 用量在不完整时隐藏合计；mini 显示已报告步骤之和并标「不完整」，以保持与 `minihns usage` 可对账。DSH 的完整度还能看到重试尝试，mini 的 `model/retry` 无 usage，只能退到「每步有响应」。
- DSH 实验统计页把压缩当「log-only transaction」，明确排除在轮/总计的步求和之外；mini 的 `minihns usage` 按 `step_id` 后写替换，压缩响应通常被覆盖，若只有压缩响应则计为那一步——账单必须复刻 CLI 口径才能零误差，故此项记 `simplified（与 CLI 对齐优先）`。
- DSH 官方统计坞给整会话平均 decode 速率；mini composer 给最近定稿步速率（ADR-0063），且分母用首末 chunk（与轨迹页相同），DSH 的分母到 assembled message 为止，故 mini 速率略偏高。
- DSH 原始日志导出是 host `/export` 的 ZIP（含附件），mini 是壳内经 `/history/events?from=0` 重建的 JSONL（无附件、无 host 端点），记 `simplified`；两者都不属于聚合账单。

## 5. 落点

| 文件 | 改动 |
|---|---|
| `shell/src/core/metering.ts` | 新增 `latestRate` / `turnUsage` / `usageCsv`；`stepSpeeds` 复用同一遍历器但公开形状不变 |
| `shell/src/components/UsageBar.tsx` | 速率、hover 三元组、打开账单、接收 `sessionId`/`foldedTurns` |
| `shell/src/components/UsageBillPanel.tsx` | 新增面板、CSV 下载与事件日志导出 |
| `shell/src/runtime/controller.ts` | 新增 `fetchHistoryRecords`（复用 request/readSse/parseFrame，读完 `stream/end` 即止） |
| `shell/src/components/Composer.tsx` | 传入 `sessionId` 与 `projection.foldedTurns` |
| `shell/tests/core/metering.test.ts` | 速率/轮账单/CSV 断言 |
| `shell/tests/components/UsageBar.test.tsx`、`UsageBillPanel.test.tsx` | 组件断言 |
| `shell/e2e/s5-accounting.spec.ts` | mock fixture 全链路 |

`src/`、宿主协议、`shell/src/stores` 均不改；`shell/src/runtime/controller.ts` 只增一个只读取数函数。
