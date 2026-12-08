# session-stream 契约与对齐复核（六项检查）

**日期**：2026-12-09

**复核对象**：`openspec/changes/session-stream/`（proposal / design / verification-contract / tasks / 四份 spec delta）

**复核输入**：`docs/process/devops-loop.md` §0.4/§1.1/§1.2、`docs/reference/dsh-alignment-checklist.md`、`docs/roadmap.md` L258–288、`docs/verification/tool-args-streaming-host-plan.md`、`docs/prd-web-shell.md` F4 与附录 A、以及现状实现（`loop/turn_loop.py`、`session/host.py`、`cli/serve.py`、`cli/host.py`、`cli/main.py`、`provider/contract.py`）与相关主规格/测试。本机**没有 DSH 一手 checkout**；DSH 行号只作为二手索引，见 `docs/verification/tool-args-streaming-dsh-review.md`（其第二轮已核对过）。

**机械检查**：`openspec validate session-stream --strict` → valid。

## 总判定：**GAPS**

14 条 gap，其中 high 6 条。核心问题：入口对齐的几条「逐字段相等」判据在现有架构下**不成立**（宿主的 `session/start` 与流式事实天然不同、`first_token_ms` 跨 run 不可重复）；`serve --stream` 的帧序等价没有可行的实现路径说明；`chat --no-stream` 与既有 `chat-streaming` 规格会互相矛盾。

---

## 一、六项检查

| 检查 | 结论 | 摘要 |
|---|---|---|
| ① 可追溯 | **PASS** | 目标 → 5 条可观察行为 → 判据成链；每条行为都标了 seam。 |
| ② 可证伪 | **GAPS（high）** | 判据 4/5 在现架构下恒不成立（G1/G2/G6），判据 3 的「`data` 逐字段等于 fixture 片段」缺精确键集（G7）。 |
| ③ 坏法覆盖 | **GAPS（medium）** | 有 10 个坏法（≥3 达标），但慢读者丢块边界（G11）、call_id 晚到（G8）、兼容帧 index 作用域（G10）没有对应判据；坏法 2 的「参与 `Last-Event-ID`」没有可执行判据。 |
| ④ 范围 | **PASS** | `不验什么` 明确（`verification-contract.md:41-46`），契约页没有混入实现细节。G13 是形状表述与 roadmap 目标形态不一致，不是范围漂移。 |
| ⑤ 可读 | **PASS** | 目标一句可被非实现者读懂；四入口差异用「允许的入口差异」收口。 |
| ⑥ 对齐 | **GAPS（low）** | 契约页没有 DSH 赋值点/「无对照」标注；design §9 只是承诺（G12）。 |

---

## 二、GAPS（按 severity）

### G1（high）「四个入口日志除 `session/start.entry` 外逐字段相等」不成立

- 位置：`verification-contract.md:15`、`:25`；`specs/session/spec.md:84-89`；`docs/roadmap.md:269`（上游同款）。
- 事实：`session/start.payload` 至少四处天然不同：
  - `prompt`：`run`/`serve` 是 `-p` 原文，`chat` 与 `host` 固定 `""`（`cli/main.py:986`、`session/host.py:415`）；
  - `capabilities`：chat/host 为 `["ask_user","present"]`，run/serve 为空（`turn_loop.py:111-115`、`assembly.py:342`）；
  - `components.approval`：host 为 `approval/host`，其余为 `approval/<mode>`（`session/host.py:423-429`、`components.py:459`、`:474`）；
  - 此外 `model/response.first_token_ms` 跨 run 是单调时钟值，不可能逐字段相等（`turn_loop.py:1622`）。
- 建议：把判据改成「**排除整条 `session/start`**，且 `model/response` 比较时排除 `first_token_ms`」；或在契约里列出允许差异键 `{entry, prompt, capabilities, components}`。同步改 UAT S4。

### G2（high）「`run --events jsonl` 与 host durable 帧逐字段相等」在默认入口下不成立

- 位置：`specs/session/spec.md:84`；`verification-contract.md:15`（隐含）；`docs/roadmap.md:266`。
- 事实：不带 `--stream` 的 `run` 不装 sink（`cli/main.py:399-421`、`turn_loop.py:1450-1462`），`model/response.streamed=false`、`first_token_ms=null`；host 一律装 `publish_delta`（`session/host.py:318-329`），同一带 delta 的 fixture 得到 `streamed=true`、非 null。两者必然不等。
- 建议：判据改为 **`run --events jsonl --stream`**（design §2.3 的「空 `SessionStream`」路径）与 host 比，或明确「排除 `streamed`/`first_token_ms`」。

### G3（high）「`serve` 不带 `--stream` 时 MUST NOT 发任何 ephemeral 帧」与现有行为/测试冲突

- 位置：`specs/event-stream/spec.md:7`、`:52`、`:64-68`。
- 事实：默认 `serve` 在读日志失败时**已经**发 `stream/end(reason=error, code=LOG_UNREADABLE)`（`cli/serve.py:126-133`），并有测试钉住（`tests/test_cli_serve.py:309-335`）。新 Requirement 的正文写「任何 ephemeral 帧」，与自己的 Scenario（只列 `model/delta` / `reasoning/delta` / `model/chunk`）也自相矛盾。
- 建议：改成「不带 `--stream` 时 MUST NOT 发 `model/delta` / `reasoning/delta` / `model/chunk`；既有的 `stream/end(reason=error)` 终止帧不变」。

### G4（high）design 让 `chat` 无条件建 `SessionStream`，会让 `chat --no-stream` 变成流式

- 位置：`design.md:64`；`specs/session/spec.md:46-49`（「默认入口不变」只列了 `run` 与 `serve`）。
- 事实：`chat --no-stream` 现在不装任何 sink，`streamed=false` 是既有契约（`cli/main.py:973-984`、`chat-streaming/spec.md:159`、`tests/test_cli_chat.py:1273` 对比键集合）。按 design 字面实现会装上 sink，改变日志形状。
- 建议：design 写明「`chat --stream` 才建 `SessionStream`；`--no-stream` 时 `env.stream=None`」；规格「默认入口不变」补 `chat --no-stream`，判据补一条 `model/response.streamed=false`。

### G5（high）本 change 没有修改 `chat-streaming` 规格，归档后两份规格互相矛盾

- 位置：`openspec/specs/chat-streaming/spec.md:140`：「`on_tool_delta` 是可选的，**只在 `chat --stream` 的终端渲染路径安装**」。
- 事实：本 change 要让 `run --stream`、`serve --stream`、`host` 都经同一条流消费工具参数（`proposal.md:13-16`、`specs/session/spec.md:37`）。不改这份规格，归档后 `chat-streaming` 与 `session-stream` 直接冲突。
- 建议：在 change 里加一份 `specs/chat-streaming/spec.md` 的 MODIFIED delta，把该句改成「由会话层 `SessionStream` 安装，`chat` 与 `run --stream` 共用渲染器」。

### G6（high）`serve --stream` 与 host 的帧序等价，按现架构没有可行路径

- 位置：`verification-contract.md:24`；`specs/session/spec.md:67-70`；`design.md:70-88`；`docs/verification/session-stream-uat.md:26-30`。
- 事实：`serve` 的事件流是**文件轮询**（`cli/serve.py:116-142` 的 `LogTail`），不是进程内订阅；host 是进程内 durable 队列。design 的「写一条 durable 记录之前先清空 chunk 队列」在 serve 的**批量读**下无法确定因果边界：一次 `read_new()` 可能同时返回 `model/request` 和 `model/response`，此时清空 chunk 队列会把 chunk 写在 `model/request` **之前**，与 host 的帧序不同（host 先写 `model/request`）。另外 `first_token_ms` 也参与 durable 比较（见 G1）。
- 建议：二选一并写进 design：(a) `serve --stream` 改用进程内 `EventLog` 订阅（像 host），或 (b) 给冲刷器加「按 `step_id` 门控」——chunk 必须在其步的 `model/request` 写出之后、`model/response` 之前冲刷，并新增坏法「chunk 落在 `model/request` 之前」。

### G7（medium）`block-start` 没有 `index`，`payload()` 的键集未钉，判据无法执行

- 位置：`specs/session/spec.md:23`（`block-start(tool-call, index=0)`）；`design.md:12-26`（`block-start` 无 `index`；`payload()` 只有 docstring）；`verification-contract.md:23`（「`data` 逐字段等于 fixture 片段」）。
- 事实：`block-start` 的字段是 `kind`/`call_id`/`name`（外加公共 `step_id`/`block_index`），`index` 只在 `tool-call-delta` 上。Scenario 断言了一个不存在的字段，判据 3 的「逐字段」也没有可对照的键集。
- 建议：Scenario 改为 `block-start(kind="tool-call", block_index=N, call_id=..., name=...)`，再 `tool-call-delta(index=0, ...)`；在 design/spec 里逐类型列出 `data` 的键（含空值是否出现）。

### G8（medium）工具块在 `call_id` 晚到 / 首片段为空时的语义未定义

- 位置：`design.md:57`、`:106`；`specs/session/spec.md:13`；`tools/subagent` 无关，问题在 `_ChatStreamRenderer.tool_delta` 的既有降级（`cli/main.py:692-724`）。
- 事实：既有渲染器规定「某 index 的第一段片段没有非空 `call_id` → 永不开行、后续不补开」；chunk 化后 `block-start` 的 `call_id` 可能为空串，后续 `tool-call-delta` 才携带 id。此时 `block-start` 已发出、壳/渲染器按 `call_id` 关联会失配，`claim_tool(call_id)` 可能认领失败 → 重复打印整条规范行。
- 建议：在规格里钉死「首片段无 id 时是否仍发 `block-start`、`call_id` 取首见值还是后到值、渲染器按 `(step_id, block_index)` 关联并按 `tool/call` 的 `tool_call_id` 认领」，并补 Scenario。

### G9（medium）兼容 `reasoning/delta` 的 `data` 与规格写的形状不一致

- 位置：`specs/host-api/spec.md:7`（「`data` 是 `{step_id, index, text}`」）。
- 事实：现实现 reasoning 帧的载荷多一个 `kind:"reasoning"`（`session/host.py:325-329` 写入，`cli/host.py:292-295` 用它选 event 名）。按规格写「逐字段相等」的测试会失败，或被迫删掉 `kind` 改变旧客户端载荷。
- 建议：规格写成 `model/delta` → `{step_id,index,text}`；`reasoning/delta` → `{step_id,index,text,kind:"reasoning"}`，并说明 `kind` 是既有字段、本 change 不改。

### G10（medium）兼容帧的 `index` 作用域被悄悄从「会话级」改成「每连接」

- 位置：`design.md:75-81`（`DeltaProjection` 随共用 `StreamPump`）、`:95`；`session/host.py:274-275`、`:318-329`。
- 事实：今天 `delta_indexes`/`reasoning_indexes` 挂在 `HostSession` 上，所有订阅者收到同一序号；design 删掉它们后，计数器落在每连接的泵里，中途连接的客户端会从 0 重新编号。规格说「`index` 口径与今天相同」，但多客户端场景下不同。
- 建议：明确计数器放在会话级（`SessionStream` 或 `HostSession`），`StreamPump` 只负责编码；补一条「第二个客户端中途连接，`model/delta.index` 不重头开始」的判据。

### G11（medium）慢读者丢最旧会丢掉块边界，没有坏法/判据（反方取证）

- 位置：`design.md:30`、`:97`、`:111`；坏法清单 `design.md:127-138` / `verification-contract.md:29-38`。
- 事实：chunk 队列满时 `get_nowait()` 丢最旧（沿用 `DELTA_QUEUE_MAX=256`，`session/host.py:57-58`、`:331-337`）。若被丢的恰好是 `block-start` 或 `block-end`，客户端会收到没有开头的 delta 或缺闭合的块，而粘性块状态无法自愈。
- 建议：新增坏法「队列满时丢 `block-start` 留下孤儿 delta」，判据钉「丢帧只能整块丢，或至少保证 `block-end` 与 `block-start` 配对可见」；design 写明策略。

### G12（low）契约页缺少 DSH 赋值点/「无对照」标注

- 位置：`verification-contract.md` 全文；`design.md:148-157`。
- 事实：`StreamChunk`/`block-start`/`block-end`/`tool-call-delta` 与 DSH 同名，但契约页没有一处指到赋值点，也没有写「无对照」。§0.4 ⑥ 要求每个同名机制都指到或明写无对照。
- 建议：在契约页加一行：「`block-start`/`block-end`/`tool-call-delta` 形状对照 `types.ts:291-303`、`translate.ts:152-170`（二手索引见 `tool-args-streaming-dsh-review.md`）；`step_id`/`block_index`/ephemeral/双发/`health.features` 为 mini 扩展，无对照」。

### G13（low）`SessionStream` 的形状与 roadmap/规划文档的目标形态不一致

- 位置：`design.md:28-34`；`docs/roadmap.md:262`；`docs/verification/tool-args-streaming-host-plan.md:22`。
- 事实：roadmap 与规划写「`SessionStream` 同时提供 durable（日志 append，带 `seq`）与 ephemeral 两路」；P2 的 `SessionStream` 只有 ephemeral。P3 要么改这个类，要么另起一层，届时会推翻形状。
- 建议：design 明写「本 change 的 `SessionStream` 只承载 ephemeral；P3 在同一类上追加 durable 路，类名与订阅点不变」，或改名区分。

### G14（low）「13 处测试调用点」与实测不符，且会翻红的单条测试未点名

- 位置：`design.md:142`、`:144`。
- 事实：`grep "on_delta=\|on_reasoning=\|on_tool_delta=" tests` 有 68 处（含不受影响的 provider 测试）；`tests/test_cli_chat.py:1878` 的 `test_run_stream_does_not_show_tool_argument_fragments` 会因新语义整条翻红，§8 没点名。
- 建议：用已给出的 grep 命令替代固定数字，并把该测试列入「已知会变红」。

---

## 三、反方取证：作者可能没想到的坏法

1. **`first_token_ms` 跨 run 比较**：任何「两份日志/两份帧逐字段相等」的判据，只要 fixture 走流式，`model/response.first_token_ms` 一定是两个不同的浮点数。判据必须显式排除或归一化。
2. **慢读者丢最旧丢块边界**（G11）：丢一条 `block-start` 比丢一条 delta 更糟，客户端会永久留下一个孤儿块。
3. **`DeltaProjection` 每连接计数**（G10）：旧客户端在中途重连后看到 `index` 从 0 重来，而规格承诺「与今天相同」。
4. **`serve` 轮询批量读导致的错误序**（G6）：chunk 可能被写在 `model/request` 之前；用「写记录前清空队列」无法修复。

## 四、结论

**GAPS**。先修 G1–G6（high），再补 G7–G11 的判据/语义；G12–G14 可随改。G1/G2/G3 是判据与既有实现直接冲突，不改会在 apply 时立刻出现「判据永远红」或「实现与既有测试互斥」。

---

## 五、第二轮关闭矩阵（2026-12-09）

**总判定**：GAPS（仅 4 条 low 残余，无 medium/high）。

| Gap | 第一轮 severity | 第二轮状态 | 证据（当前版本） | 残余 |
|---|---|---|---|---|
| G1 四入口日志相等 | high | **已闭合** | `verification-contract.md:15`（排除整条 `session/start`、归一化 `first_token_ms`）、`:25`；`specs/session/spec.md:101`、`:105-106`；`design.md:135`；UAT `:30-31`。 | low 措辞：`specs/session/spec.md:101` 后两句（run↔host、serve↔host）只重申了 `first_token_ms`，没有重申排除 `session/start`；建议补「同样排除」。 |
| G2 `run --events jsonl`↔host | high | **已闭合** | 判据统一为 `run --events jsonl --stream`：`verification-contract.md:25`、`specs/session/spec.md:101`/`:105`、`design.md:78`、`proposal.md:42`。 | live 于 `tasks.md:26-27` 仍写「`--events jsonl` 的 `streamed`/`first_token_ms` 仍为真」，应写成 `--events jsonl --stream`（并入 G14）。 |
| G3 serve 默认的 ephemeral | high | **部分闭合（low）** | 「任何 ephemeral」已改为点名三类帧，并保留 `stream/end(error)`：`specs/session/spec.md:67`、`specs/event-stream/spec.md:52`、`:64-68`、`design.md:100`。 | `specs/event-stream/spec.md:7` 仍写「不带 `--stream` 时……MUST NOT 新增日志里没有的事件」，与同文件 `:52` 保留的 `stream/end` 字面冲突；建议加「终止帧除外」。 |
| G4 `chat --no-stream` | high | **已闭合** | `design.md:77`；`specs/session/spec.md:41`、`:48-51`；`verification-contract.md:12`、`:22`；`tasks.md:34-39`。 | — |
| G5 chat-streaming 冲突 | high | **已闭合** | 新增 `specs/chat-streaming/spec.md:7`（`on_tool_delta` 由会话层统一安装）、`:24-27`；`proposal.md:21`。 | —（delta 顺带写入 host/serve，属跨规格收口，不与主规格冲突）。 |
| G6 serve 帧序 | high | **已闭合** | `design.md:81`（`--stream` 改进程内 `EventLog` 订阅）、`:99`（按步门控：`model/request` 之后、`model/response` 之前）、`:152`；`proposal.md:15`、`:38`；`verification-contract.md:24`、`:35`；`specs/session/spec.md:74-77`；`tasks.md:55-60`。 | low：serve 的「先订阅、再读文件 backlog、按 `seq` 去重」顺序未写明（host 用 `after` 去重），漏掉会重复 durable 帧；建议在 `design.md:81` 补一句。 |
| G7 block-start 无 index / 键集 | medium | **已闭合** | `specs/session/spec.md:15`（逐类型固定键集）、`:25`（`block_index=N` + `tool-call-delta(index=0)`）；`design.md:29-35`；`verification-contract.md:23`。 | — |
| G8 call_id 晚到 | medium | **已闭合** | `specs/session/spec.md:58-61`；`design.md:110`、`:157`；`verification-contract.md:40`。 | — |
| G9 reasoning/delta 的 kind | medium | **已闭合** | `specs/host-api/spec.md:7`；`specs/session/spec.md:67`、`:82`；`design.md:97`；`verification-contract.md:23`。 | — |
| G10 legacy_index 作用域 | medium | **已闭合** | `design.md:20`、`:37-39`（不写进 data、生产者按步计数）、`:89`（`DeltaProjection` 不持计数）、`:108`；`specs/session/spec.md:84-87`；`verification-contract.md:21`、`:39`；`tasks.md:47-49`。 | low：`legacy_index` 只出现在 design/contract，`specs/session/spec.md:11-15` 的 `StreamChunk` 形状未列该字段；建议在 spec 补一句「派生字段、不进 `data`」。 |
| G11 慢读者丢块边界 | medium | **部分闭合（low）** | 客户端契约与坏法已写：`specs/session/spec.md:94-97`、`design.md:111`、`:127`、`verification-contract.md:41`。 | 坏法 13 仍没有判据（契约判据表无对应行）；且只写了丢 `block-start`，`block-end` 被丢留下的孤儿块未定义。 |
| G12 契约页 DSH 标注 | low | **已闭合** | `verification-contract.md:51-56`；`design.md:173-184`。 | — |
| G13 SessionStream 形状 | low | **已闭合** | `design.md:114`（P2 只承载 ephemeral，P3 在同一订阅点追加 durable）。 | — |
| G14 测试点数字/测试名 | low | **部分闭合（low）** | `design.md:162-167` 已改用 grep 命令并点名 `test_run_stream_does_not_show_tool_argument_fragments`；`tasks.md:66-67` 已收。 | `tasks.md:29` 仍写「13 处 seam ① 测试调用点」；`tasks.md:26-27` 的 `--events jsonl` 未带 `--stream`（见 G2）。 |

### 第二轮新发现

#### N-A（low）空正文 delta 的兼容帧与 index 会变

- 位置：`design.md:72`「空 text / reasoning 片段：不开块、不发帧（现有 provider 已跳过空串）」。
- 事实：`provider/openai_compat.py:600-604` 确实跳过空正文，但 `provider/mock.py:127-129` **原样转发**空串；旧 host 的 `publish_delta` 对空串也会发一帧并递增 index（`session/host.py:318-323`），已有测试 fixture 用 `deltas: ["", ""]`（`tests/test_cli_chat.py:1215`）。新实现丢空片段后，该 fixture 下的 `model/delta` 帧与后续 `index` 都会变，和「旧客户端行为不变 / index 口径与今天相同」不符。
- 建议：design 改成「openai_compat 跳过空串；mock 原样转发，空片段 fixture 下兼容帧会少一条」，并在规格里声明该边界不在「逐点不变」承诺内；或让兼容帧直接从 sink 回调派生（不依赖 chunk），保住 index。

### 二次校验

- `openspec validate session-stream --strict` → **valid**（含新增的 `chat-streaming` delta）。
