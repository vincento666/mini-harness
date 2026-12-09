# durable-stream-chunks 契约复核（独立子代理）

**复核对象**：`openspec/changes/durable-stream-chunks/{proposal,design,verification-contract,tasks}.md` 与六份 delta；对照 `docs/roadmap.md` P3 段/「判定」段、`docs/process/devops-loop.md` §0.3–§0.4 与六个主规格。
**复核方式**：只读文件与现有实现定位（`session/stream.py`、`loop/turn_loop.py`、`events/{fold,writer}.py`、`cli/serve.py`），不改任何 change 或源码。
**结论**：`GAPS`

---

## 特别关注（逐条结论）

- **非流式不变 vs 只在流式入口出现**：规格语义一致（非流式入口无 sink、无 `assistant/chunk`；流式入口四条均落盘）。但 `design.md:44` 把 `--events jsonl` 与 `--stream` 写在同一格，读不出「`--events jsonl` 不带 `--stream` 不建流」；判据也没有单列这条组合（见 H4）。另外「流式 vs 非流式日志逐字段相同」把信封也算进去，字面必然失败（见 B1）。
- **删除 `model/chunk` 与主规格**：四份主规格中所有 `model/chunk` 行为要求都被对应 delta 覆盖，没有漏改的行为断言。遗留问题是 sync 后**需求标题仍叫 ephemeral**，与正文矛盾（见 M5）。
- **`LOG_WRITE_FAILED` 能否在 seam ①/⑥ 变红**：seam ① 只断言 `SessionStream.write_failure` 置位，不能证明步循环消费它；seam ⑥ 的「把日志文件改成不可写」在多数情况下会在启动或首个非 chunk 追加时就红，chunk 路径根本没有被走到（见 H1）。
- **fold / replay / 预算忽略 chunk**：`fold` 的「与去掉 chunk 后消息列表相同」是有效判据，能抓「重复进上下文」；但 replay 只验证自洽（运行时与重算用同一份错误 fold 也会绿），且「`verified` 行不变」因 chunk 占 `seq` 而不可满足；「窗口预算」只写在目标里，没有判据（见 B1、M2）。
- **tasks 末尾四项**：齐全。`7.1` 真实端点、`7.2` UAT（独立代理跑判）、`7.3` 变异、`7.4` Learning Gate 都在；`0.4` 的 UAT 骨架 `docs/verification/durable-stream-chunks-uat.md` 已存在。

---

## Gaps

### blocker

**B1. 相等类判据的基准未定义，且按字面必然失败（`seq` / `ts` / `session_id` 被算进「相同」）**
- 位置：`verification-contract.md:14`（行为 4）、`:24`（判据 4）；`design.md:98`、`:129`（seam ⑥ 第 2 条）；`tasks.md:25`（3.1）；`openspec/changes/durable-stream-chunks/specs/chat-streaming/spec.md:12`；`docs/verification/durable-stream-chunks-uat.md:11`（S2）。
- 为什么必败：chunk 记录与其它记录**共用同一条 `seq`**（design §3），所以 `chat --stream` 日志里第一条 chunk 之后的所有记录 `seq` 都比 `--no-stream` 大；`ts` / `session_id` 跨两次运行本来就不同。`replay` 的 `verified seq=N: OK` 取的是 `context/assembled` 的 `seq`，多步会话中第二步及以后必然与 `--no-stream` 不同。现有实现测试也是先 `pop` 掉 `seq` / `ts` / `session_id` 再比较（`tests/test_cli_host.py:958-960`）。
- 修法：把「两份日志相同」定义成一个明确的比较投影：逐条比较 `(type, payload)`，并排除 chunk 记录与 `model/response.streamed` / `first_token_ms`；信封 `seq` / `ts` / `session_id` 明确不参与。`replay` 判据改为「退出码 0、无 `REPLAY_MISMATCH`、`final_context.messages` 相同、`verified` 装配点数量相同」，并注明 `verified` 行里的 `seq` 数字会因 chunk 占号而变，不可比较。`chat-streaming` 的 Scenario 同步改写（「逐字段」改成「载荷逐字段」）。

### high

**H1. `LOG_WRITE_FAILED` 的判据不能在 seam ① 证明步循环消费，seam ⑥ 的触发也不针对 chunk**
- 位置：`verification-contract.md:25`；`design.md:122`（seam ① 第 3 条）、`:130`（seam ⑥ 第 7 条）；修法落点 `tasks.md:20-21`。
- 问题：seam ① 只要求 `write_failure` 置位、后续不再调用 sink、不抛异常——这三条在「步循环根本不检查 `write_failure`、继续写 `model/response`」的实现下**全绿**。seam ⑥ 的「把日志文件改成不可写后跑 `run --stream`」若在启动前做，失败发生在 `EventLog.create/open`；若在首个非 chunk 追加处做，失败先落在 `model/request` / `tool/call` 等记录上；加上 mock provider 的 delta 之间没有可插手的延迟窗口，无法确定性地把失败卡在 `assistant/chunk` 上。该判据作为「chunk 追加失败被处理」的证据是空转的。
- 修法：在 seam ① 加一条**回合循环级**判据：注入一个只对 `assistant/chunk` 返回 `LogWriteFailure`、其余追加成功的 `EventLog`（或等价 fake），断言 `TurnOutcome.failure_code == "LOG_WRITE_FAILED"`、该步没有 `model/response`、没有成功形态的 `step/end`，并确认已写入的 chunk 记录保留。seam ⑥ 只保留「退出码映射仍为 1」的回归，不再冒充 chunk 路径的证据，或在 `不验什么` 里写明不可确定性触发。

**H2. `serve --stream` 与 host 帧相等的排除清单不足，按契约字面不可执行**
- 位置：`verification-contract.md:23`；`openspec/changes/durable-stream-chunks/specs/session/spec.md:83`；`specs/event-stream/spec.md:31`；`tasks.md:31`。
- 问题：契约只允许排除 `session/start` 与 `model/response.first_token_ms`。实际上 host 多 `user/message`、多 `present` / `ask_user` 两个工具，`context/assembled` 与 `model/request.tools` 也不同；host 的 `user/message` 还会让后续所有 `seq` 整体偏移。现有等价测试必须额外排除 `user/message` / `context/assembled` 并 `pop` 掉 `seq` / `ts` / `session_id` / `model/request.tools`（`tests/test_cli_host.py:943-966`）。
- 修法：把归一化规则写进契约（复用现有 `_normalized_frames` 的投影并点名），delta 的 Scenario 同步补齐排除项，避免「照 spec 写测试必红」。

**H3. DSH 对齐结论与一手证据不符，且与 mini 的实际语义相反**
- 位置：`proposal.md:7`（「DSH 每个 `assistant/chunk` 都写进会话日志并参与 history」）、`:44-48`；`design.md:158-164`；`verification-contract.md:52-55`。
- 问题一：proposal 自述 DSH 的 chunk **参与 history**，而本 change 的规格要求 `fold` / 上下文装配 MUST 忽略 chunk、`model/response` 是唯一上下文真相。这是同名机制的**实质语义差异**，却被标成 `aligned`；至少应标 `simplified` 并写代价（mini 以 `model/response` 为唯一模型上下文真源）。
- 问题二：DSH「history 直接回 chunk」与 mini「`seq` + `GET /events` 回放」是两套机制，标 `aligned` 不成立，应为 `simplified`。
- 问题三：`design.md:164` 自述「本机无一手 checkout；引用均为二手索引」，但 proposal / contract 仍用 `aligned`。按 AGENTS「引用纪律」与 `devops-loop.md` §0.4，二手索引只能当索引，不能支撑 `aligned`；指不到一手赋值点必须明写「无对照」。
- 修法：逐条改结论——「参与 history / 回放机制」改 `simplified`（写代价）或 `无对照`；补一手 URL + commit（`agent.ts:349`、`chunk-rows.ts`、`types.ts:266` 的完整出处）后才有资格保留 `aligned`；contract 的「DSH 对照」同步。

**H4. `run --events jsonl`（不带 `--stream`）没有被判据覆盖，design 表的写法还会误导接线**
- 位置：`design.md:44`（`| run --stream | 建（--events jsonl 也建） |`）；`tasks.md:25`；`verification-contract.md:21`。
- 问题：这一格在字面上可以被读成「`run --events jsonl` 单独也建流」，与「非流式入口不装 sink」矛盾；而判据只列了 `run` 默认与 `chat --no-stream` 的「无 chunk」，没有点名 `run --events jsonl`（无 `--stream`）这条最容易接错的组合。它的 stdout 是逐行日志，一旦多落 chunk，`session` delta 的「stdout 逐点不变」会被违反但当前判据抓不到。
- 修法：表格改成「`run --stream`（含 `--events jsonl --stream`）」，并在行为 1 的判据里显式列出八条组合：`chat --stream` / `chat --no-stream` / `run --stream` / `run` 默认 / `run --events jsonl` / `run --events jsonl --stream` / `serve --stream` / `serve` 默认，逐一断言有无 chunk 记录。

### medium

**M1. 坏法 #5 / #6 / #13 没有对应判据，缺「坏法→判据」映射**
- 位置：`verification-contract.md:28-42`（14 条种子）与 `:18-25`（判据表）。
- 问题：种子列出了「chunk 不推进 `seq` 或多条共用 `seq`」「replay 多打印」「写入时脱敏/截断」，但判据里没有一条断言 `seq` 的唯一/严格递增，也没有断言 replay 输出集合不变；脱敏只能被「payload 与 P2 fixture 逐键相等」间接抓到，「与 `model/response` 一致」这层没有判据。
- 修法：加一条判据「日志内 `seq` 全局唯一且跨记录严格 +1（含 chunk）」；加「replay 的输出行集合/点数与不含 chunk 的等效日志相同」；补一张种子编号到判据的映射表。

**M2. 「窗口预算」只写在目标里；「不重复进上下文」只靠消息列表相等间接表达**
- 位置：`verification-contract.md:14`；`design.md:90`。
- 问题：判据 4 只写了 `fold` 消息列表、`replay` 退出码与 `context/assembled` 重算；没有断言 `budget_reading` / 预算三元组不受 chunk 影响。且 replay 是自洽校验，运行时与重算同时把 chunk 折进消息也会绿——真正能抓重复的只有「与无 chunk 基线比消息列表」。
- 修法：显式化基线（「与同一 fixture 的非流式日志比较」），加「正文在该 `step_id` 的折叠消息里出现恰好一次」与「含/不含 chunk 的预算读数相同」两条断言。

**M3. `LOG_WRITE_FAILED` 对 host 的语义未定义，「退出码 1」被写成了所有流式入口的通用结果**
- 位置：`openspec/changes/durable-stream-chunks/specs/event-log/spec.md:7`、`:19-22`；`specs/session/spec.md:7`；`verification-contract.md:15`。
- 问题：host 是常驻服务，没有「进程退出码 1」这回事；现有实现里 host 把 `LOG_WRITE_FAILED` 映射为服务端错误，而不是进程退出。规格与目标的措辞把 CLI 语义外推到了 host。
- 修法：把「退出码 1」限定到 `run` / `chat` / `serve`；host 写成「会话以 `LOG_WRITE_FAILED` 收尾、宿主按既有错误路径上报」，并在 `不验什么` 或判据里明确 host 这条不作为本 change 的退出码判据。

**M4. 子会话是否落 chunk 只在 design 表里，规格没写**
- 位置：`specs/session/spec.md:7`（非流式入口清单）；`design.md:49`。
- 问题：`session` delta 列了「非流式入口」与「流式入口」两组，但子会话（`entry=subagent`，无 stream）两组都没提；读者无法从规格判断子会话是否有 chunk。
- 修法：在非流式/未装 sink 的清单里加「子会话及其它未安装 durable sink 的入口」，或明确一句「`assistant/chunk` 只在四个流式入口出现」。

**M5. sync 后主规格的需求标题与正文矛盾（历史名遗留）**
- 位置：`specs/session/spec.md:5`（「会话层产生统一的 ephemeral chunk」）、`:69`（「host 与 serve 的 ephemeral chunk 帧」）；`specs/chat-streaming/spec.md:5`（「流式不改变日志与 provider 契约」）与其 delta 正文 `:7`（「这是本能力对日志的唯一新增」）。
- 问题：MODIFIED 必须沿用旧需求名才能对上主规格，于是归档后正文说 durable、标题说 ephemeral；「不改变日志」的标题也与「唯一新增 chunk 记录」直接冲突。下一个 agent 照标题理解会走偏。
- 修法：在 delta 正文首句明确「需求标题是历史名，语义以本段为准」；或归档后用 REMOVED + ADDED 改名（改名本身要在 tasks 里立一条），至少让 `chat-streaming` 的标题与「唯一新增」不再互相打脸。

### low

**L1. 「冲刷顺序」在三个 delta 里重申，但本 change 没有判据**
- 位置：`specs/session/spec.md:71`；`specs/event-stream/spec.md:7`；`verification-contract.md:23`。
- 说明：契约只比较 host 与 serve 的帧序列相等，两边同时把兼容 delta 排到 durable 帧之后也仍然相等；没有一条判据约束「兼容 delta 出现在同 chunk 的 durable 帧之前 / `model/response` 之前」。修法：补一条相对顺序断言，或显式引用既有 P2 回归用例名作为证据。

**L2. 「P2 fixture 的 `model/chunk` data」没有指名具体产物**
- 位置：`verification-contract.md:22`。
- 说明：`model/chunk` 帧在本 change 被删，等值比较只能靠预先捕获的 fixture；契约没有说它来自哪个文件/哪条测试，执行者可能各自造一份。修法：点名 fixture 路径（ADR-0022 口径），或写明由现有 P2 用例快照生成。

---

## 六项检查

| 检查 | 结论 | 说明 |
|---|---|---|
| ① 可追溯 | **GAPS** | 大部分「目标 → 可观察行为 → 判据」能一一对上；但「窗口预算」「子会话入口」「`run --events jsonl`（无 `--stream`）」「`LOG_WRITE_FAILED` 被步循环消费」四处没有判据落点（M2、M4、H4、H1）。 |
| ② 可证伪 | **GAPS** | 相等类判据把 `seq` / `ts` / `session_id` 与入口派生项算进「相同」，字面不可满足；`verified` 行跨日志比较不可能；seam ⑥ 的 chunk 写失败触发不可确定性成立，判据空转（B1、H1、H2）。其余判据（顺序、成对 `block-end`、无 `model/chunk` 帧、`id` 存在、payload 与 fixture 相等）都有明确的失败方式。 |
| ③ 坏法覆盖 | **GAPS**（数量达标） | 14 条种子满足「≥3」；但 #5（replay 多打印）、#6（`seq` 不推进/共用）、#13（写入时脱敏/截断）没有判据直接对应，也没有「种子 → 判据」映射（M1）。 |
| ④ 范围 | **PASS** | `不验什么` 明确（存储打包、保留上限、轮转、脱敏、stdout 增量、协议冻结、schema 迁移、UI 渲染）；契约页没有混入实现细节；内容都在 roadmap P3 与 proposal 范围内。仅 `host` 的退出码措辞越界（M3），属措辞而非范围漂移。 |
| ⑤ 可读 | **PASS** | 目标是一句话，非实现者能读懂「流式过程可回放、非流式不变、定稿仍是 `model/response`」。减分项是「逐字段相同」会让人以为是整条记录相同（已在 B1 记）。 |
| ⑥ 对齐 | **GAPS** | DSH 结论只有二手索引且自述「本机无一手 checkout」，却仍标 `aligned`；「参与 history」与 mini「fold 忽略」是实质差异，未标 `simplified`；回放机制不同也标成 `aligned`（H3）。 |
