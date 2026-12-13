# shell-s5-accounting：契约与对齐复核（apply 之前·第一道）

## 复核对象与基准

- 基准：`main` @ `30b525b3afbf0e534f4328e64d5f8b8f6c2bf9ea`（工作区另有未跟踪的本 change 目录与 `docs/verification/shell-s5-accounting-uat.md`）。
- 复核对象（只读，未改动）：
  - `openspec/changes/shell-s5-accounting/proposal.md`
  - `openspec/changes/shell-s5-accounting/design.md`
  - `openspec/changes/shell-s5-accounting/tasks.md`
  - `openspec/changes/shell-s5-accounting/verification-contract.md`
  - `openspec/changes/shell-s5-accounting/specs/web-shell/spec.md`
- 需求基准：`docs/prd-web-shell.md` §2.2（S5，第 78 行）、F11/F12/F16（第 614–660 行）、§9（第 727–734 行）、§10 B 账（第 745 行）。
- 既有主规格：`openspec/specs/web-shell/spec.md`「计量、窗口预算与压缩呈现」（第 703–744 行）、「轨迹导航与回放」（第 746–780 行）。
- 实现事实：`shell/src/core/{metering,compaction,reduce,paging}.ts`、`shell/src/components/{UsageBar,Composer,TrajectoryView}.tsx`、`shell/tests/core/metering.test.ts`；内核 `src/mini_harness/metering.py`、`loop/turn_loop.py`、`session/stream.py`、`cli/main.py`。
- 对齐镜头：`docs/reference/dsh-alignment-checklist.md`；流程：`docs/process/devops-loop.md` §0.4；ADR：`docs/adr/0063-shell-stream-rate-at-step-end.md`。
- DSH 一手资料（2026-12-13 实抓）：`dsh-session-stats@0.0.1-rc.5`、`dsh-client-ui-chat@0.1.2-alpha.2`、`dsh-client-ui-conversation@0.0.1-rc.1`、`dsh-client-ui-trajectory@0.0.1-rc.1`；**复核新增两份 proposal 未引用的官方包**：`dsh-experimental-client-ui-stats@0.2.2-alpha.2`、`dsh-session-log-export@0.0.1-rc.5`（npm 官方 scope 用 usage/meter/stat/token/export/cost/billing 关键词扫过）。
- 规格结构：`npx --yes openspec validate shell-s5-accounting --strict` → `Change 'shell-s5-accounting' is valid`（exit 0）。

---

## 一、六项结论

| # | 检查 | 结论 | 证据 / 缺口 |
|---|---|---|---|
| ① | 可追溯 | **PASS** | 五条目标（proposal 12–15）各有 Scenario（spec 33–46、75–103）与 task（tasks 7–9、15–17、23–25、31–33、39–40）；「零 `src/` 改动」有 task 5.3 的 `git diff --stat` 判据。仅「速率 MUST NOT 参与预算判断」（spec 11）没有对应判据（见 N6）。 |
| ② | 可证伪 | **PASS** | 判据钉值：`output=20`、3 delta 跨 2s → `10 tok/s`（contract 9）；`output=10/reasoning=4`、思考 1s、正文 2s → `4 / 3`（contract 10、spec 36）；`window=128000,reserve=8192,used=9600`（contract 20）；CSV 首行字面量、6 条数据行（contract 38）。无同义反复。 |
| ③ | 坏法覆盖 | **GAPS** | contract 每节 5–7 条坏法，但**全部漏掉内核真实形状导致的三种「做完但不对」**：① 压缩步与真实步共用 `step_id`，按整步排除会让真实步速率永久 `…`（B4）；② 取消/provider 失败只写 `step/end`，`running` 永不收敛（B3）；③ 把压缩 usage 加进轮合计会与 `minihns usage` 不等（B1）。三者都是本 change 的主交付面。 |
| ④ | 范围 | **PASS** | 「明确不做」六条（proposal 18–25）与 PRD B 账一致；无实现细节混入 Requirement（CSV 列名/BOM/客户端生成是 PRD 自带的契约边界，不是内部实现）。 |
| ⑤ | 可读 | **PASS** | 目标句可被非实现者读懂；术语（步/轮/定稿/不完整）与主规格一致。 |
| ⑥ | 对齐 | **GAPS** | 三处结论站不住：decode 边界口径不同却记 `aligned`（N1）；压缩归因记 `aligned` 但 DSH `ui-stats` 明确把压缩排除在轮/总计的步求和之外（B1）；proposal 的「CSV 官方形态不存在 / 导入导出 JSON 只是第三方」与官方 `dsh-session-log-export`、`dsh-experimental-client-ui-stats`、`tokenUsage` 投影不符（N3）。 |

---

## 二、规格 ↔ 实现事实明细

| 事实 | 规格 / 设计怎么写 | 内核实况 | 判定 |
|---|---|---|---|
| `model/response` 带不带 `turn_id` | 设计用 `turn/start` 的 `turn_id` + `step/start` 位置分轮（design 25–37、78–88） | **不带**。payload 只有 `step_id`（`turn_loop.py:1633–1646`、`1061–1072`）；`turn/start` 带 `turn_id`（`1206`），`step/start` 只带 `step_id`（`1465`） | **正确**：只能按 `turn/start` 位置分轮，设计写法与内核一致 |
| 压缩 `model/response` 的 `step_id` | 「`purpose=compaction` 且该 `step_id` 没有 `step/start` → 归入所在 seq 的轮」（design 86；spec 69；Scenario 85–88） | **压缩复用当前步的 `step_id`**：`step/start` 在 `1465` 先落，`_compact_if_over_line(step_id=step_id)` 在 `1490` 调用，压缩请求/响应写的是同一个 `step_id`（`1040`、`1063`）；测试也这样造（`tests/test_context_fold.py:708–712`） | **B1**：该分支在真实日志里不可达；压缩响应会与同 step 的正式响应撞键 |
| compaction usage 是否进总量 | 「`purpose=compaction` 的响应 SHALL 计入轮合计与总量」（spec 69、85–88；proposal 14；design 116；tasks 2.2） | `collect_usage` 以 `step_id` 为键、**后写替换**（`metering.py:87–107`）：压缩响应先写、本步响应后写，压缩那笔被覆盖，`minihns usage` 因此不计它（`cli/main.py:1368`） | **B1**：按规格实现会把压缩额度加进轮合计，`202`/`CSV` 总计与 CLI 不再逐桶相等，违反同一 Requirement 的「零误差」 |
| 轮完整度 | `complete = 每个 step_id 都有响应`（design 87） | `model/retry` 只带 `step_id/attempt/status`，**不带 usage**（`turn_loop.py:619–626`），重试的失败尝试额度根本不在日志里 | **simplified**：DSH 要求「每次已开始的模型尝试都回报精确 usage」才能披露，mini 只能退到「每步有响应」；proposal 未记这条差异（N1 同栏） |
| 流中 / 结束后 `running` | 「有 `model/request` 或 delta、但还没有 `model/response`」→ `running`（design 73；spec 45–46） | 取消收尾写的 `model/response` **没有 `usage`**（`turn_loop.py:747–762`）；provider 失败与上下文溢出**只写 `step/end`、完全不写 `model/response`**（`822`、`854`） | **B3**：`finalized` 只在「带 usage 的响应」时置真，上述三条路之后速率位永久 `…`，且与 spec 的 running 条件自相矛盾 |
| 压缩步的排除粒度 | 「排除 compaction 步（`model/request.purpose` 或 `model/response.purpose`）」按 `step_id` 排除（design 71–72；tasks 1.1 末句） | 现有 `stepSpeeds` 正是按 `step_id` 整步排除（`metering.ts:186–207`），一旦压缩发生在该步，**该步自己的响应也被跳过**，步永远 `running` | **B4**：`latestRate` 照抄即复现同一缺陷；应按「单条记录 `purpose=compaction`」排除，而不是按步 |
| `assistant/chunk` 的类型与 `text` | 只认 `type == "text-delta"` / `"reasoning-delta"` 且 `payload.text != ""`（design 67–68） | `ChunkType` 五值 `block-start / text-delta / reasoning-delta / tool-call-delta / block-end`（`stream.py:19–25`）；`text` 只在这两类 delta 上出现（`52–63`）；适配器已过滤空串（`provider/openai_compat.py:595–604`） | **正确**（`!= ""` 属冗余防御，无害） |
| 速率分母 | 总速率 = `output ÷ 总 delta 首末秒差`（spec 11；design 74） | 主规格原文与 ADR-0063 都是 `output ÷ 首末 chunk 时间差`，轨迹页仍按含 `block-start`/`block-end` 的首末 chunk 算（`metering.ts:223–233`、`TrajectoryView.tsx:76,123–127`） | **N2**：同一步在 composer 与轨迹页会出现两个 `tok/s`；改口径未留 ADR/design 理由 |
| 计量范围 | 「统计口径是当前已加载窗口」（spec 73，面板标语）同时保留「壳内总量与 `minihns usage` MUST 逐桶相等」（spec 5、Scenario 18–21） | 分页按 2000 条业务事件**整轮截头**（`paging.ts:4,24–58`），`foldedTurns` 记丢了几轮（`reduce.ts:20–21`）；`Composer` 目前只把记录交给 `UsageBar`，未传 `foldedTurns`（`Composer.tsx:185`） | **B2**：长会话下两者不可同时成立；披露只落在新面板，计量条本身没有范围限定 |
| 占用条 hover | 三值 `已用 / window / reserve`（spec 7；tasks 3.2） | 现为 `${used} / ${limit} token`，只有两值（`UsageBar.tsx:59`） | **正确**，任务与事实一致 |
| 回放口径 | 「只统计 `seq <= 游标`」（spec 73、Scenario 100–103） | `Composer` 已按 `replay.cursor` 过滤后再交给 `UsageBar`（`Composer.tsx:27–29,185`） | **正确**，零改动 |
| CSV 行序与列 | 步→轮→总计；八列固定；`index` 「步 1..n / 轮为轮序号」（design 92） | 无对应实现（新增）；`collectUsage` 无 index 概念 | **N4**：总计行的 `index` 与「步 index 是全局还是轮内」都未定；Scenario 93 只数行数，不会暴露 |
| 面板入口 testid | `usage-bill-open`（design 55）vs「点 `usage-toggle` 打开」（design 99、tasks 4.3） | 现在 `usage-toggle` 只在 `hasUsage` 时渲染（`UsageBar.tsx:26–34`） | **N5**：两个入口名并存，实现与测试会分叉 |

---

## 三、DSH 十项对齐

| 能力 | mini 标注 | 复核结论 | 一手证据（URL 均为 npm 包 README） |
|---|---|---|---|
| 形状：按步/按轮的用量数据 | `aligned`（按轮以 `turn/start` 为边界、真实 provider usage） | **aligned**（轮边界、步归属一致；DSH 的轮/步 identity 来自引擎 match Location，mini 来自 `turn/start` 位置 + `step/start`，语义等价） | `dsh-experimental-client-ui-stats`：「Turn rows expand into steps with context and output tokens…」「Turn and step identity comes from the engine's match Location, never from module state」 |
| 形状：`decodeMs`/`decodeTokens` 口径 | `aligned`（速率 = 真实 output ÷ 实测 decode 跨度） | **simplified**（分子相同，分母不同：DSH 到「assembled message」为止，mini 到「最后一个 delta」为止 → mini 系统性偏高；且 mini 只对**最近一步**取速率，DSH 统计坞是整会话平均） | `dsh-session-stats`：「`decodeMs`/`decodeTokens` sum first token → assembled message and the provider-reported output tokens, only over steps carrying both」 |
| 机制：谁折日志 | `simplified`（DSH host 侧 `sessionStats` 投影折整份日志；mini 壳内纯函数折已加载窗口） | **simplified（成立，但漏了 `tokenUsage`）**：DSH 的整会话 token 总量来自 host 的 `tokenUsage` 投影，`sessionStats` 只给计数与墙钟；mini 两个都没有，故「历史会话累计」的 defer 成立 | `dsh-session-stats`（projection seam）；`dsh-experimental-client-ui-stats`：「When the host exposes the `sessionStats` and `tokenUsage` projections, the totals row covers the complete Session… Without those projections the row falls back to the loaded window and is labelled `Window total`」 |
| 机制：按轮/按步账单视图 | 未标注（proposal 只说「汇总报表 P2 自己实现」） | **simplified**：DSH 已有一等公民的按轮/按步统计页（实验包，默认不挂载，Developer tools bundle 才挂），mini 做成账单面板；形状接近，但 mini 少了缓存命中率、首 token、model/tool 墙钟、总时长条 | `dsh-experimental-client-ui-stats` 全文（六 Definitions、`stats-usage.ts`、`stats-totals.ts`） |
| 语义：压缩归属 | `aligned`（「累计真实 provider usage」） | **与一手相反**：DSH 把压缩当「log-only transaction, not a step」，插一条合成 `Compaction` 行，并明确「These rows are excluded from the turn and totals step sums」；mini 规格要把它加进轮合计 | `dsh-experimental-client-ui-stats`：「Compaction is a log-only transaction, not a step… These rows are excluded from the turn and totals step sums」 |
| 语义：不完整的按轮披露 | `simplified`（DSH 隐藏整条披露；mini 显示已报告步之和 + 「不完整」） | **simplified（成立）**，但前提是 mini 的「完整度」定义更弱（见二表「轮完整度」行）：mini 无法看到重试失败尝试的 usage | `dsh-client-ui-chat`：「only when the loaded window includes `turn/start` and every started model attempt reports safe, exact usage… Incomplete or contradictory accounting hides the complete disclosure instead of presenting a partial total」 |
| 不变量：分页/压缩不能改变数字 | 未标注（mini 明确允许窗口口径） | **simplified**：DSH 的 `sessionStats` 是「counts are log-scoped, not surface-scoped」；mini 一旦 `foldedTurns > 0` 数字就变小，与主规格「零误差」互斥 → 见 B2 | `dsh-session-stats`：「Counts are log-scoped, not surface-scoped… figures describe the whole session, not the current model-visible surface」 |
| 面：composer 常驻计量 | `unverified`（四桶条与流中 tok/s 无官方一手文本） | **部分可升级为 simplified**：官方 composer 有 sticky stats dock（会话统计坞），且 Think 行有「live reasoning throughput」；但四桶分列与 `N tok/s` 的文本形态仍无一手出处 → `unverified` 只在「四桶分列」这一层成立 | `dsh-client-ui-conversation`：「the sticky composer stack (stats dock + input docks + bar)」「composer dock (session stats sticky with the input)」「A Think row… exposes live reasoning throughput」 |
| 机制：CSV 导出 | `unverified` + 「只有第三方插件有」 | **需改写**：官方**没有用量 CSV**，但有官方 `dsh-session-log-export`（原始日志 ZIP，`/export` 命令 + 头部按钮），与 PRD「不提供原始日志下载」相斥故不复用；官方 stats 页只有 copy 控件。结论应为 `无对照（官方无聚合账单 CSV）`，而不是「导入导出 JSON 只是第三方」 | `dsh-session-log-export`：「Web Session-log download control over the host-streamed ZIP endpoint」「`/export` → downloads `GET /api/session.export?...`」；`dsh-experimental-client-ui-stats`：「copy controls」 |
| 回放与确定性 | 未标注，但 spec 要求游标前缀 | **aligned（无对照）**：DSH 的 Trajectory/Stats 只覆盖当前已加载窗口（「Selection, timeline navigation, folding, search, and Request totals cover the currently loaded window」），没有游标回放概念；mini 的游标前缀是壳侧新增，不与 DSH 冲突 | `dsh-client-ui-trajectory` 同句 |
| 资源与约束 | 未标注 | **simplified**：DSH 侧 `PAGE_LIMIT` 对应物是「加载更早一页」的增量分页（不丢总数，靠 projection 兜底）；mini 是整轮截头且无 host 兜底 → 见 B2 | `dsh-client-ui-chat`：「older transcript nodes become available only after Session Controller loads the preceding event page」 |

---

## 四、Blocking

### B1（correctness）压缩响应共用 `step_id`，规格的归因与「零误差」互斥

- 位置：`specs/web-shell/spec.md:69`（「`purpose == "compaction"` 且无 `step/start` 的响应归入它所在 seq 的轮」）、`:85–88`（Scenario 压缩响应归属）、`:5`（零误差）；`design.md:86,116`；`proposal.md:14`；`tasks.md:16`；`verification-contract.md:29`。
- 事实：`turn_loop.py:1465` 先写 `step/start`，`:1490` 才压；`:1040`/`:1063` 的压缩请求与响应带的是**同一个 `step_id`**。`metering.py:87–107` 按 `step_id` 后写替换，压缩那笔被本步响应覆盖；`minihns usage` 因此**不计**压缩额度（`cli/main.py:1368`）。
- 修法：把归因改成真实形状——压缩响应占用当前步的 `step_id`，在同键后写替换下不单独计入轮/总计（与 DSH `ui-stats` 的「压缩不进轮/总计步求和」一致）；删掉不可达的「无 `step/start` 的压缩响应」分支与对应 Scenario，改为「同一 `step_id` 先有压缩响应、后有本步响应 → 只计本步响应」。fixture 也必须用真实形状（`shell/tests/core/metering.test.ts:77` 的 `step_id: "compaction-1"` 是虚构的，`tasks.md:39` 不要照抄）。

### B2（correctness）「与 `minihns usage` 零误差」与「只统计已加载窗口」自相矛盾

- 位置：`specs/web-shell/spec.md:5`（MUST 逐桶相等）、`:18–21`（Scenario 与 CLI 零误差）、`:67`（「显示本会话总量」）、`:73`（口径是已加载窗口、MUST NOT 声称整会话）；`design.md:124`。
- 事实：`paging.ts:4,24–58` 在业务事件 >2000 时整轮截头，`reduce.ts:20–21` 记 `foldedTurns`；`Composer.tsx:185` 未把 `foldedTurns` 传给 `UsageBar`。一旦折过头，壳内总量恒小于 CLI 总量，PRD §9 S3 的完成判据（第 732 行）也不再成立。
- 修法：在 MODIFIED Requirement 里给零误差加范围限定（`foldedTurns == 0` 时 MUST 相等；`> 0` 时 MUST 显著披露且 MUST NOT 声称整会话），并把「本会话总量」改成「已加载窗口合计」；`foldedTurns > 0` 的披露同时下移到计量条（否则 composer 仍在无声地少报）。

### B3（correctness）`running` 永不收敛：取消 / provider 失败 / 溢出之后速率位永久 `…`

- 位置：`design.md:73`（running 只由「无 `model/response`」判定，`finalized` 只由「带 usage 的响应」置真）；对照 `design.md:109`（无速率时显示 `—`/不渲染）；`specs/web-shell/spec.md:45–46`。
- 事实：取消收尾的 `model/response` **无 usage**（`turn_loop.py:747–762`）；`_provider_error` 与 `_context_overflow` **只写 `step/end`**（`:822`、`:854`）。这三条路之后该步既无带 usage 的响应、也永远等不到，壳就永久显示 `…`。
- 修法：把「已定稿」改成「该步已出现 `model/response`（无论有无 usage）**或** `step/end`」；`running` 只在两者都未出现时为真；无 usage 的定稿步按「无速率」处理（不渲染或 `—`）。补一条坏法：取消一轮后速率位必须离开 `…`。

### B4（correctness）按 `step_id` 整步排除压缩，会连带排除真实步

- 位置：`design.md:71–72`；`tasks.md:7`（末句）；实现同款缺陷在 `metering.ts:186–207`（`compactionSteps.has(stepId)` 之后连 `model/response` 一起 `continue`）。
- 事实：压缩与真实步共用 `step_id`（见 B1），按步排除等于把该步的 delta 与正式响应全部丢掉 → `latestRate` 对该步返回 `running` 或 null，恰好命中本 change 唯一新增的常驻速率位。
- 修法：排除粒度改为**单条记录**（`record.payload.purpose === "compaction"`），保留同 step 的其它记录；`tasks.md:7` 改写为「跳过 `purpose=compaction` 的记录，不跳过该 `step_id`」。

---

## 五、Non-blocking

- **N1** proposal `:36` 把 decode 速率记 `aligned`：DSH 的分母是「first token → assembled message」，mini 是「首个 delta → 末个 delta」，且 mini 取最近一步、DSH 统计坞取整会话平均。建议标 `simplified` 并写清代价（速率略偏高、口径是单步非会话均值）。
- **N2** 速率分母从主规格/ADR-0063 的「首末 chunk 时间差」悄悄改成「首末 delta 秒差」（`specs/web-shell/spec.md:11` vs 主规格 `:709`），轨迹页仍用旧口径（`TrajectoryView.tsx:76,123–127`）→ 同一步两处 `tok/s` 可能不同。要么统一分母，要么在 design 里明写分歧理由（ADR-0063 只能覆盖「不做平滑」，覆盖不了分母）。
- **N3** 一手资料断言不准，建议一并改写 proposal `:23,37,39`：
  - 官方有 `@deepseek-ai/dsh-session-log-export`（原始日志 ZIP，`/export` 与头部按钮），不是「第三方才有的导入导出」；mini 不复用它是因为 PRD 禁原始日志下载，理由要写出来。
  - 官方有 `@deepseek-ai/dsh-experimental-client-ui-stats`（按轮/按步账单页），是最贴近「汇总报表」的一手对照，应进 proposal 与对齐表。
  - 整会话 token 总量在 DSH 走 host 的 `tokenUsage` 投影，`sessionStats` 只给计数与墙钟——「历史会话累计 deferred」的理由应指 `tokenUsage`，不是 `sessionStats`。
  - 「composer 四桶与流中 tok/s 无官方一手文本」只在「四桶分列」这一层成立：官方 composer 有 sticky stats dock，Think 行有 live reasoning throughput。
- **N4** CSV 总计行的 `index` 取值、以及步的 `index` 是全局还是轮内（`design.md:92`）未定；`specs/web-shell/spec.md:93` 只数行数，不会暴露歧义，实现时容易各写一套。
- **N5** 面板入口 testid 冲突：`design.md:55` 新增 `usage-bill-open`，`design.md:99` 与 `tasks.md:33` 却写点 `usage-toggle` 打开。留一个。
- **N6** 缺「速率 MUST NOT 参与预算判断」（`specs/web-shell/spec.md:11`）的判据与坏法；建议加一条变异种子：把 rate 接进占用率/阈值判断必须被测试杀死。
- **N7** `docs/verification/shell-s5-accounting-uat.md` 已存在骨架，`tasks.md:46` 引用一致；交付粒度合格（各组 ≤3 task；`tasks.md:43–48` 收尾四项齐全：真实端点 / UAT / 变异 / Learning Gate）。

---

## 六、最终判决

**GAPS**

B1–B4 修的都是一句话级别的规格/设计措辞与两处判据，但都属于「按现行文本实现会做出错误数字或永久卡住的 UI」，未修之前不得 apply。修完只需复核 B1–B4 涉及的行，不必重跑全篇。

---

# 第二轮复核（2026-12-13）

范围：只核 B1–B4 与 N1–N6 已改项，未重跑全篇。基准仍是 `main` @ `30b525b`；`npx --yes openspec validate shell-s5-accounting --strict` → `Change 'shell-s5-accounting' is valid`（exit 0）。

## 一、B1–B4 关闭情况

| 项 | 改后形态 | 与内核/规格的一致性核对 | 结论 |
|---|---|---|---|
| **B1** 压缩归因 | spec `:5`「与所在步共用 `step_id`，同键后写替换，通常被正式响应覆盖；只有压缩响应时按该步计入一次」；`:84` 同口径；Scenario `:100–108` 改为「同键先压缩后正式响应」「只有压缩响应的步」；design `:86–88,119`；tasks `:16`；contract `:32` | 与 `turn_loop.py:1040/1063`（压缩复用当前步 `step_id`）、`metering.py:87–107`（后写替换）、`cli/main.py:1368`（`minihns usage`）逐点相符；两条 Scenario 正好覆盖真实日志的两种终局 | **已关闭** |
| **B2** 零误差 vs 窗口 | spec `:5` 给零误差加 `projection.foldedTurns == 0` 前提；`:88` 与 Scenario `:26,118` 要求计量条与账单同时披露；tasks `:25` 传 `foldedTurns` 并在计量条显示「窗口合计」；contract `:35` 把零误差断言限定在 `foldedTurns==0` 的 fixture | `foldedTurns` 口径在 proposal `:14`、design `:104,122`、spec `:5,26,88,118`、tasks `:25,31` 前后一致，无第二套定义 | **已关闭** |
| **B3** `running` 收敛 | spec `:11` 定稿 = 任意 `model/response`（有无 usage）或 `step/end`；Scenario `:50,55` 分别覆盖「两者都未出现」与「取消/失败」；design `:70,74,113`；tasks `:9`；contract `:13` | 对应 `turn_loop.py:747–762`（无 usage 的响应）、`:822`/`:854`（只写 `step/end`）三条收尾路径；`…` 不再残留 | **已关闭** |
| **B4** 压缩排除粒度 | spec `:11` 末句「只跳过 `purpose == "compaction"` 的记录本身」；Scenario `:60`；design `:73,120`；tasks `:7`（并顺带修 `stepSpeeds`）；contract `:14` | 与 B1 的共用 `step_id` 事实同源，两处不再自相矛盾 | **已关闭**（但见 R3/R4） |

N1/N2（decode 改 `simplified`、分母统一到「首末 chunk」）、N3（补 `dsh-experimental-client-ui-stats` 与 `dsh-session-log-export`、deferred 指向 `tokenUsage`）、N4（CSV `index` 三态）、N5（删 `usage-bill-open`）、N6（新增「不参与预算」判据与变异种子）均已在 proposal `:23–24,34–42`、design `:55,94`、spec `:86`、contract `:17,41`、tasks `:46` 落实。

## 二、三项交叉一致性

1. **MODIFIED 是否仍覆盖主规格原 Requirement 的全部 Scenario**：主规格 `openspec/specs/web-shell/spec.md:711–744` 的 7 条（同一步后写替换 / 与 CLI 零误差 / 缺 usage 不猜 / 窗口阈值 / 压缩行不替换 transcript / 压缩区间非法 / 上下文超窗横幅）在 delta `:13–76` 全部保留，另新增 6 条（分页后的窗口合计、速率分列、缺边界不分列、流式中省略号、取消后收敛、压缩步仍可算速率）。Requirement 正文的三段规范也都在（计量口径、窗口占用、压缩行/横幅、速率）。**无遗漏、无语义漂移**；唯一的改动是把零误差加上 `foldedTurns == 0` 前提（B2 的本意）。
2. **`foldedTurns` 口径**：见 B2 行，proposal/design/spec/tasks 四处一致；contract 只用它限定零误差断言，未另立语义。
3. **速率分母**：spec `:11`「`output ÷ 首末 chunk 秒差`（与轨迹页同分母）」、design `:69,75`「任意 `assistant/chunk` 的首/末，含 `block-start`/`block-end`」、tasks `:8`「`round(output / 首末 chunk 秒差)`」三处一致；分列仍用各自 delta 首末，三处也一致。**一致**（唯一未覆盖的边界见 R1）。

## 三、残留项（不阻塞 apply，落笔时各改一行/一句）

- **R1** 无 chunk 的步没有定义：design `:69,75` 只给「任意 chunk 首末」，没说没有 chunk 时退回「`model/request.ts → model/response.ts`」；而既有 `stepSpeeds`（`shell/src/core/metering.ts:223–230`）有此兜底，contract `:15` 又要求 `composer 总速率 == stepSpeeds.tokensPerSecond`。壳只面向 host 会话、每步至少有 `block-start`/`block-end`，实际多半不触发；但 mock/非流式 fixture 会撞上。**改法**：design 补一句兜底，或把 contract `:15` 限定为「有 chunk 的步」。
- **R2** 畸形日志下 CSV 行不自洽：总计行取 `collectUsage`（不校验 `step/start`），轮/步行取 `turnUsage`（spec `:84` 要求跳过无 `step/start` 的响应）。零误差仍成立（都与 CLI 同口径），但「总计 ≠ 各轮之和」可能出现在损坏日志上；建议在 design `:94` 注明或让总计改用 `turnUsage` 的汇总。
- **R3** proposal `:25`「不改轨迹页既有的步速率展示」与 tasks `:7`「顺带修 `stepSpeeds` 的整步排除缺陷」、contract `:15`（两处值必须相等）相抵：修缺陷会改变轨迹页在压缩步上的数值。建议把 proposal 那句改成「展示形态不变（仍 `<n> tok/s`），修掉整步排除缺陷」。
- **R4** tasks `:11`「`stepSpeeds` 既有断言不变」不成立：`shell/tests/core/metering.test.ts:167–176` 的 fixture 里 `model/response` 没有 `purpose`，按 B4 的单条记录排除后该步由「不在表里」变成「在表里且 `tokensPerSecond=null, running=false`」，`expect(speeds.has("c1")).toBe(false)` 必红。这不是实现问题，是 fixture 与内核形状不符（真实压缩响应总带 `purpose`，`turn_loop.py:1068`）；tasks 那句应改为「既有断言的合成形状按真实 payload 修正（压缩响应带 `purpose`），其余不变」。
- **R5**（可选）design `:55` 只给 `usage-rate` 一个 testid，计量条上的「窗口合计」没有 testid；tasks `:25` 只按文案断言，RTL 用 `getByText` 可行，不必补。

## 四、第二轮判决

**PASS**

B1–B4 实质关闭，规格仍完整覆盖主规格原 Requirement 的全部 Scenario，`foldedTurns` 与速率分母三处一致，`openspec validate --strict` 绿。R1–R4 都是 apply 时同步改一行/一句的文字级修正（不改变任何数字口径或语义），不构成 apply 的前置阻断；建议在第一个红绿循环的提交里一并落地，避免实现者按两条互斥的指令（`stepSpeeds` 的兜底、`has("c1")` 的断言）自行选边。
