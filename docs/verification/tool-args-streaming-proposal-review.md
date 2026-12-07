# tool-args-streaming 提案审核（独立审核者，apply 前）

**日期**：2026-12-07
**审核对象**：`openspec/changes/tool-args-streaming/`（proposal / design / verification-contract / tasks / 三份 spec delta）
**审核依据**：`AGENTS.md`、`docs/process/devops-loop.md` §0.4、`docs/reference/dsh-alignment-checklist.md`；现状实现 `src/mini_harness/{cli/main.py,provider/contract.py,provider/openai_compat.py,provider/mock.py,loop/turn_loop.py}`；`docs/CURRENT.md:88` 的原始缺口；DSH 一手 checkout commit `47f943859bef60e4160492346772ded9b24f765a`。
**审核方式**：只读。未修改任何 change 文档与实现。

## 总判定

**第一轮总判定：GAPS**。共 15 条：**1 high / 9 medium / 5 low**。最高 severity 为 **high**：取消分叉的判据写反了唯一可观察路径，按当时 Scenario/tasks 写出的测试杀不死「工具片段置 `streamed_any`」这个指定变异。

上一轮 dsh-review 的 N-A / N-B / N-C / N-D 大体已落到文本；但 N-D 只算部分闭合，且本轮新发现的问题集中在「取消语义」「终端行模型」「run 边界」「变异可杀死性」四处。

**第三轮复核（2026-12-07）**：第二轮遗留的 R3 / R4 / R5 已全部闭合；本轮总判定 **PASS**，可进入 apply。逐条结论见文末「五、修订复核」；原一至四节保留不动。

---

## 一、问题列表

### R1（high）取消分叉的判据把「只流参数后成功返回」误写成「无 model/response」

**位置**：
- `specs/chat-streaming/spec.md:34-37`（Scenario「只流过工具参数不算流式正文」）
- `design.md:82`（「只流了参数就被打断」仍按未落盘分叉）
- `design.md:121`（坏法 #2：置 `streamed_any` → 取消后写半条 interrupted message）
- `verification-contract.md:23`（「只有工具片段时取消 → 无 interrupted message、无 `model/response`」）
- `tasks.md:13`（2.1 红：「仅流过工具参数后再取消，不写 interrupted message、不写 `model/response`；带与不带该 sink 的日志……逐点相同」）
- 代码：`src/mini_harness/loop/turn_loop.py:1539-1551`（provider 返回 `PROVIDER_ABORTED` 的分支）与 `:1556-1561`（`cancel.is_set() and delta_state.streamed_any` 的分支）

**为什么会让实现做错**：
`streamed_any` 只在「provider 已成功返回、但取消信号在写 `model/response` 之前置位」这条路径上决定分叉（`:1556`）。在这条路径上，正确行为是**写出完整的 `model/response`**（规格自己的判断点说明：「没流过则模型已完整返回……按已落盘处理」）；置 `streamed_any` 的变异才会让它走 `_abort_turn`、不写 `model/response`。
但当前 Scenario 把条件写成「随后流式读取被中断」——那是 `PROVIDER_ABORTED` 分支（`:1539`），该分支根本不看 `streamed_any`，正确实现与变异都会「没有 `model/response`」。因此：

1. 按 Scenario 写测试，变异存活；
2. `tasks.md:13` 同时要求「不写 `model/response`」和「带与不带 sink 的日志逐点相同」，二者只在 provider 成功返回时才有比较对象，而成功返回时正确行为恰恰要写 `model/response`；
3. `design.md:121` 声称变异会「写半条 interrupted message」，但 `_abort_turn` 在只有工具参数、`capture.blocks()` 为空时（`:744-756`）只写 `model/attempt` + `error/abort` + `step/end`，**不写 `model/response`**，所以连这个预期现象也不会出现。

**建议的判据**：新增/改写一个 Scenario——「provider 返回完整 `AssistantTurn`，取消在写 `model/response` 之前置位，本步只有工具参数增量」→ 正确实现写完整 `model/response`（`streamed=false`、`first_token_ms=null`），不写 interrupted message；变异则没有 `model/response`。另保留「流被中断」的 `PROVIDER_ABORTED` Scenario，两条分开。顺带把 `first_token_ms` 也钉住：现有 wrapper 的 text/reasoning 分支同时置 `streamed_any` 与 `first_delta_at`（`:692-708`），工具 wrapper 若照抄会污染首 token 指标；规格目前只禁了 `streamed_any`。

---

### R2（medium）「正文已流、工具参数后到」的交界没有定义

**位置**：`design.md:75`（只写「开工具行前先封思考行」「工具行打开期间来了正文/思考先换行」）；`specs/chat-tool-events/spec.md:52-60`（只有思考→工具、工具→正文两个方向）；`verification-contract.md:26`。

**为什么会让实现做错**：
模型在同一回复里先流出一段正文（`text()` 已写 stdout、末尾没有换行），随后流 `tool_calls.arguments` 是常见路径。设计只说明「工具行→正文」和「思考→工具」，没有说明「正文→工具」：实现若直接写 `[tool] <name> `，`[tool]` 会粘在 stdout 最后一段正文后面。现有 `_tool_observer` 的 `print` 也只补行尾换行、不补行首，因此这个粘行在改变前就存在；但本 change 既然新建了工具行状态，就应把「正文→工具」也纳入交界矩阵，否则规格声称管理的交界是不完整的。判据表没有这一条，删除「开工具行前先封正文行」也不会变红。

---

### R3（medium）同一步多调用「按 index 分行」没有定义交错片段

**位置**：`design.md:74`（新 index 首段到达时收上一行）；`specs/chat-tool-events/spec.md:13`（MUST 按 index 分行）与 `:47-50`（两条独立行）；`proposal.md:43`（推荐「不合并、不交错」）。

**为什么会让实现做错**：
wire 上的 `tool_calls[].index` 允许交错（DSH 的 block 模型正是为此存在；mini 还显式发 `parallel_tool_calls: true`，见 `openai_compat.py:425`）。若序列是 index 0、index 1、index 0，当前规则只会把「新 index」分行；index 0 的后续片段到达时，上一行是 index 1，append-only 终端无法回到 index 0 的行，片段会被写进错误的行。规格写了 MUST 分行，却没有交错时的行为或判据，也没有「假设 wire 不交错」的降级说明。

---

### R4（medium）终端「行」模型未覆盖空参数与片段内换行，且设计自相矛盾

**位置**：`design.md:60`（「name 或 fragment 至少一个非空」才开头行）与 `:80`（「只有空片段的调用不会提前出现行」）；`specs/chat-tool-events/spec.md:37-40`（未流式显示的调用照旧）。

**为什么会让实现做错**：
- **空参数调用**：provider 对空 `arguments` 仍回调（规格要求），若 `name` 非空、fragment 为空，`:60` 会开行并写 `[tool] <name> `；随后 `tool/call` 按 id 认领、只收行不重打，最终屏幕上没有 `{}`，而 `tool/call` 的规范形状是 `[tool] <name> <arguments JSON>`。`:80` 又说「只有空片段的调用不会提前出现行」，两者对同一输入给出相反行为。规格需要二选一：只在 fragment 非空时开行（延迟头行），或认领时补 `{}`；并补一条无参工具的判据。
- **片段内换行**：设计说「原样追加、不 trim、不重新序列化」，但判据全部按「一行」写（`specs/chat-tool-events/spec.md:32-35` 的 `\n` 收行、`design.md:112` 的「下一行以 `[tool] bash ->` 开头」）。模型完全可能发 pretty-printed JSON（片段内含真实换行），此时「参数行」是多物理行，收行/粘连判据的含义未定义。

---

### R5（medium）tasks 的假 provider 清单错误且不完整，seam ① 的透传链也没列全

**位置**：`tasks.md:9`（只列 `test_goal_replay.py`、`test_vocabulary_reachability.py`、`tool_harness.py`）；`tasks.md:14`（2.2 绿）；`design.md:68-69`；代码 `src/mini_harness/loop/turn_loop.py:1419-1425`。

**为什么会让实现做错**：
- `tests/tool_harness.py` **没有 `async def generate`**，它只有 `build_session_env` / `run_session_fixture` 等 helper；「补默认参数」这句话对它不成立。
- 真正会因 `Provider` Protocol 新增 `on_tool_delta` 而失败（mypy strict 与运行期 TypeError）的显式五参假 provider 至少 20 处，分布在 `tests/test_components.py:203,218,548,575`、`tests/test_turn_loop.py:331,372,419,1118,1186,1201`、`tests/test_goal_replay.py:37`、`tests/test_goal_rounds.py:61,216,289,388`、`tests/test_turn_compaction.py:76,449,511,628`、`tests/test_subagent.py:341`、`tests/test_cli_run.py:892`、`tests/test_vocabulary_reachability.py:100`。tasks 只列三个文件，按它执行会大面积红。
- seam ① 还需要把 `_run_steps` 的 sink 构造条件从「`on_delta` 或 `on_reasoning` 非空」扩到包含 `on_tool_delta`（`:1419`），并给 `run_session` / `run_session_fixture` / `tool_harness.build_session_env` 加 `on_tool_delta` 透传；tasks 2.2 没写，design 也只写了 `_capture_sinks` 第三个包装。同一处的取消分支条件（`:1539-1543`）也只检查 `on_delta` / `on_reasoning`；若真的只装 tool sink，流式中断会走 `_provider_error` 而不是 `_abort_turn`，与「只装参数 sink 也走流式」的规格不一致。

---

### R6（medium）UAT 场次手册骨架没有在 propose 时建立

**位置**：`tasks.md:30`（5.2 引用 `docs/verification/tool-args-streaming-uat.md`）；`docs/verification/` 目前只有 `tool-args-streaming-dsh-review.md`。

**为什么会让实现做错**：
`AGENTS.md` 的 Learning Gate 明确要求「场次手册 propose 时立骨架」。当前没有骨架，意味着 Ctrl-C 与 tty 观感场次还没定义观察表、判据和「先问人代跑还是人跑」的分界；apply 后再补会把 UAT 设计挤到实现之后，容易出现「实现了但没场次可判」。

---

### R7（medium）`run --stream` 不变只有文字承诺，没有判据；且 renderer 是共享的

**位置**：`design.md:85`（`run` 不装工具参数 sink，也不装 `_tool_observer`）；`proposal.md:44`；`verification-contract.md:45`（不验 `run --stream` 的工具事件行）；代码 `src/mini_harness/cli/main.py:373-381`（`run --stream` 复用 `_ChatStreamRenderer`）。

**为什么会让实现做错**：
`_ChatStreamRenderer` 同时服务 `run --stream`。设计让这个类新增 `tool_delta`，又在 `_run` 里已经从 renderer 取 `on_delta` / `on_reasoning` / `on_step_end`，实现者很容易顺手加上 `on_tool_delta=renderer.tool_delta`。这会让 `run --stream` 的 stderr 出现参数片段，违反设计承诺，但契约的「不验」只排除了「工具事件行」，没有排除「工具参数片段」。需要一条 seam ⑥ 判据：`run --stream` + 带 `tool_deltas` 的 fixture → stderr 无参数片段，与加本能力前逐点相同。

---

### R8（medium）「两处 generate」与实际三处不符，压缩摘要调用是否被排除未写

**位置**：`design.md:70`、`proposal.md:28`、`tasks.md:14`（均写「两处 generate」）；代码 `src/mini_harness/loop/turn_loop.py:956`（超限重试）、`:1012`（压缩摘要）、`:1506`（正常一步）。

**为什么会让实现做错**：
实际有三个 `provider.generate` 调用点。设计只数了两处，没有明确「`:1012` 的压缩摘要调用 MUST NOT 收 `on_tool_delta`」。实现者若把同一个包装传给所有调用点，压缩摘要请求会从非流式变成 `stream: true`（`openai_compat.py:446` 的触发条件新增 `on_tool_delta` 后），改变摘要请求的 usage / `stream_options` / 失败路径。需要一个明确排除句，最好再加一条「压缩摘要请求不带 sink」的判据。

---

### R9（medium）「片段被 strip / 排序 / 重新 json.dumps」没有能被 CLI 判据杀死的测试数据

**位置**：`tasks.md:18`（3.1 红）、`tasks.md:31`（5.3 变异清单）；`verification-contract.md:24`、`:36`；`specs/chat-tool-events/spec.md:30`（完整行是 `[tool] bash {"command": "ls"}`）。

**为什么会让实现做错**：
provider 层判据钉的是 callback 的 fragment 值（`specs/provider/spec.md:78-81`），能杀 provider 的 strip/排序；但 renderer 层的 strip/排序/重新 `json.dumps` 只能在 seam ⑥ 的 stderr 上判。当前 fixture 用的是 `{"comm` + `and": "ls"}`，拼接结果 `{"command": "ls"}` 恰好等于 `json.dumps(..., sort_keys=True)` 的规范形态，且片段边界没有前导/尾随空白。于是：

- 对每个片段 `.strip()`：不变红；
- 累积后 `json.dumps(sort_keys=True)`：不变红；
- 片段被重新序列化：只要最终形态巧合相同，也不变红。

需要一份「原始片段与规范 JSON 明显不同」的 fixture（非排序键、冒号前后多余空格、片段边界带空白），并在 CLI 判据里逐字符断言 stderr 原文。

---

### R10（medium）「待裁决」四项已写进规范性 delta，建议被当成既成事实

**位置**：`proposal.md:37-45`（四项待裁决）；`verification-contract.md:48-53`；`design.md` 全篇按 A 展开；`specs/chat-tool-events/spec.md:13`、`specs/chat-streaming/spec.md:41`、`specs/provider/spec.md:71` 已是 MUST/SHALL 形态；`tasks.md:3` 也说「未裁决不写实现」。

**为什么会让实现做错**：
`AGENTS.md` 规定调研给出的简化/弱化只是建议，由人裁决，agent 不得自行定案。现在 proposal 说 A/B/C、按 index 分行、`run` 是否覆盖、是否 ephemeral 都还待裁决，但 design/spec/tasks 已把 A、分行、不覆盖 `run`、ephemeral 写成规范条款。若人裁选 B 或 C，三份 delta 与 tasks 都要重写；若人裁选 A，当前的「待裁决」又只是形式。建议在 proposal 里明确「本 delta 按推荐 A 起草，人裁若选 B/C 则整份重写」，或先完成裁决再写规范性 delta。

---

### R11（low）「第一段可见片段」与「第一段片段」不一致（N-C 残余）

**位置**：`specs/chat-tool-events/spec.md:13`（「该 index 的**第一段可见片段**同时带非空 `call_id`」）vs `design.md:81`（「某个 index 的**第一段片段**没有非空 `call_id` 时……后面再拿到 id 也不补开」）。

**为什么会让实现做错**：
若第一段回调是空片段（name/fragment 都空）且没有 id，第二段才是第一段「可见」片段并带 id：按规格字面可以开行，按设计应整体不开。需要统一为「第一段回调（无论是否可见）没有非空 id 就永不开行」。场景 `:42-45` 写的是「第一段 `tool_deltas` 的 id 为空」，实际意图是设计那边，但 Requirement 措辞仍可误读。

---

### R12（low）「MUST 补一个换行」与多调用时的「必要时换行」冲突

**位置**：`specs/chat-tool-events/spec.md:13`（认领成功 MUST 只收行、补一个换行）vs `design.md:72`（收行、**必要时**换行）；`:47-50`（同一步两个调用分行）。

**为什么会让实现做错**：
同一步两个调用时，第一个调用开行后，第二个调用的头行到达会先给第一行换行；随后第一个 `tool/call` 认领时，第一行已经收过。若按 Requirement 字面再补一个换行，会多出空行；判据「两条 `[tool]` 行、无 `}{`」不会变红，错误实现存活。应写成「确保该行以换行结束；若已收行则不得重复补」，并把「已收行」状态纳入判据。

---

### R13（low）坏法清单三处数量/集合不一致，N-D 只部分闭合

**位置**：`design.md:127-129`（坏法 1–10）；`verification-contract.md:31-39`（9 条，缺 design #10「交界不换行」）；`tasks.md:31`（5.3 的 9 条，含「交界不换行」，但缺 design/contract #4「未装 sink 或非流式也回调」）。

**为什么会让实现做错**：
收尾变异测试按 tasks 5.3 的 9 条执行时，会漏掉「非流式/未装 sink 也回调」这个种子（虽然 provider 判据能杀它）；按 contract 的 9 条执行时，又会漏掉交界换行。三份清单应统一到同一集合，或明确「以 design 十条为准，contract/tasks 是子集」。

---

### R14（low）验证契约的 stdout 判据只挂在 `--no-stream` 上，且措辞把 propose 与 apply 写反

**位置**：`verification-contract.md:27`（「`--no-stream` 无片段且规范行各一次；stdout 无参数 JSON；……」）vs `tasks.md:19`（「stdout 任何模式下都没有参数 JSON」）；`verification-contract.md:3`（「通过后进入 propose → apply」）。

**为什么会让实现做错**：
坏法 #1「arguments 交给 `on_delta`」发生在 `--stream`，但契约的 stdout 判据读起来只覆盖 `--no-stream`；若按契约写测试，`--stream` 下 stdout 被污染可能不被发现（spec 与 tasks 有覆盖，契约这一页应一致）。另外 proposal 已经存在，「通过后进入 propose」应为「通过后进入 apply」；这是人审页的流程文案错误。

---

### R15（low）部分 simplified 没有落到 ADR 的代价记录

**位置**：`proposal.md:19-24`（raw JSON 而非摘要、不落 chunk）、`:35`（host/run 不做）；`design.md:21-23`；现有 `docs/adr/0032-streaming-deltas-are-ephemeral.md` 只覆盖「delta 不落日志」。

**为什么会让实现做错**：
`AGENTS.md` 要求「简化处必须在 `docs/adr/` 里写明代价」。ephemeral 可沿用 ADR-0032；但「终端显示原始片段而非工具专属摘要」和「sink 只给 chat、host/run 不复用」是两项独立的 intentionally simplified，目前只有 proposal 表格里的一行代价，没有 ADR。人裁接受后应补记（或明确哪份 ADR 覆盖），否则归档时容易被当成「未记录的设计弱化」。

---

## 二、六项检查结论

| 检查 | 结论 | 摘要 |
|---|---|---|
| ① 可追溯 | **部分 PASS** | 目标→4 条可观察行为→判据成链；但 R1 的取消行为与判据不一致。 |
| ② 可证伪 | **GAPS** | R1 的 Scenario 在唯一可观察路径上写反；R9 的 strip/排序/重序列化没有能变红的数据。 |
| ③ 坏法覆盖 | **GAPS（low）** | 数量够，但三份清单集合不一致（R13）；交错多调用、正文→工具、空参数/片段内换行没有坏法（R2–R4）。 |
| ④ 范围 | **GAPS（medium）** | 整体范围清楚；但 `run --stream` 不变没有判据（R7），待裁决项已写进规范（R10）。 |
| ⑤ 可读 | **PASS** | 目标一句话可被非实现者读懂；4 条行为各自对应 seam。 |
| ⑥ 对齐 | **PASS** | 四个 DSH 机制均指到一手赋值点；`translate.ts:152-170`、`chunk-rows.ts:96-175`、`tool-call-model.ts:165-239`、`mock-adapter.ts:45-46` 逐行核对一致。 |

## 三、DSH 十项与引用核对

未发现新的 DSH 引用错误。抽核结果：

- `translate.ts:152-170`：每个 `delta.tool_calls` 条目分配/复用 block，`arguments ?? ''` 空片段也发 `tool-call-delta`；`index` 是全局 block index——与 proposal 的 simplified 说明一致。
- `types.ts:291-303`：`tool-call-delta` 的 `id` 必填、`name?` 可选；mini 的 `call_id/name` 恒为字符串（空串表示未到）是缺省差异，已在 dsh-review 记录。
- `tool-call-model.ts:119-175,211-239`：`parseArgs` 失败回退 `firstLine`；`SUMMARY_KEYS` 的 `bash: description→command`、`read: path→file_path→url` 与 proposal 一致。
- `chunk-rows.ts:96-181`：`classify`、`MIN_RUN = 3`、`buildRow` 的 `tool-call-chunks {id, name?, args}` 与 proposal 一致。
- 十项结论仍以 dsh-review 的 `aligned / simplified / deferred` 为准；本审核只确认引用没有新的行号或语义错误。

## 四、与上一轮 dsh-review 的差异

### 已闭合

- **N-A（design 把 `run` 列进 observer 规范行）**：`design.md:63` 已去掉 `run`，`:85` 明确 `run` 不装 observer。基本闭合；残余只在 `:63` 的「未装 sink 的入口」仍可被读成包含 `run`（low，不单列）。
- **N-B（轮末收行无 Scenario/红判据）**：`specs/chat-tool-events/spec.md:62-65`、`verification-contract.md:26`、`tasks.md:18` 都已补，闭合。
- **N-C（id 晚到混合序列）**：`design.md:81` 与 `specs/chat-tool-events/spec.md:42-45` 已钉「第一段没有非空 id 就永不开行」，语义闭合；残余是 R11 的「第一段可见片段」措辞（low）。
- **N-D（变异清单未同步新增坏法）**：`tasks.md:31` 已扩到 9 条并纳入 reasoning / id / 交界，基本闭合；但三份清单集合仍不一致（R13，low）。

### 未闭合 / 新发现

- **新 high**：R1 取消分叉判据写反，指定变异杀不死。
- **新 medium**：R2 正文→工具交界；R3 交错多调用；R4 空参数/片段内换行；R5 假 provider 清单与 seam ① 透传；R6 UAT 骨架缺失；R7 `run --stream` 无判据；R8 三处 `generate` 与压缩摘要排除；R9 raw 变异不可杀；R10 待裁决项已规范化。
- **上一轮判 PASS 的两项需要下调**：② 可证伪（R1/R9）、④ 范围（R7/R10）。上一轮说「已无无法执行的判据」，但 tasks 2.1 在「不写 model/response」与「带/不带 sink 逐点相同」之间自相矛盾，按字面不可执行。

### 建议的最小修订顺序

1. 先修 R1：拆分「流被中断」与「成功返回后取消」两条 Scenario，钉 `model/response`、`streamed=false`、`first_token_ms=null`。
2. 修 R4/R2/R3：把终端行模型写成状态机（开行条件、已收行、正文/思考/工具三向交界、同 index 交错）。
3. 修 R7/R8/R5：补 `run --stream` 判据、压缩摘要排除句、假 provider 与 helper 清单。
4. 修 R9/R13：统一坏法清单，补非规范形态 fixture 与逐字符 stderr 断言。
5. 修 R6/R10/R15：补 UAT 骨架，明确待裁决项的 contingent 状态，补 ADR 代价记录。

以上修订完成前，不建议进入 apply。

---

## 五、修订复核（第三轮结论，2026-12-07）

**总判定：PASS**。第二轮遗留的 R3 / R4 / R5 已在当前文本中逐条闭合；R1–R2、R6–R15 维持上一轮已闭合结论。没有仍未闭合项。

| 项 | 状态 | 复核位置与结论 |
|---|---|---|
| R1 | **闭合** | `specs/chat-streaming/spec.md:34-42` 已拆成 `PROVIDER_ABORTED` 与「完整返回后取消」两条；后者钉 `streamed=false`、`first_token_ms=null`。`design.md:84`、`:127` 坏法 #2、`tasks.md:13`、`verification-contract.md:23` 同步。 |
| R2 | **闭合** | `design.md:76` 与 `specs/chat-tool-events/spec.md:17,66-69` 加入「正文已流、尚未收行时先写换行」；`tasks.md:18`、`verification-contract.md:27` 有判据。 |
| R3 | **闭合** | `design.md:75` 已改为「先给当前行换行，本步 MUST 停止再开新的流式行」；`tasks.md:18` 与 `verification-contract.md:27` 的判据同步为「`0,1,0` 交错时先收当前行再降级为完整规范行」。`specs/chat-tool-events/spec.md:17` 的 Requirement 没有重复这句，但 design/tasks/contract 已给出机制与判据，不构成新的实现分歧。 |
| R4 | **闭合** | `specs/chat-tool-events/spec.md:13` 已拆成「第一段回调带非空 `call_id` 记 id 锚」与「此后第一段非空 `arguments` 片段开行」；新增 Scenario「首段空、次段非空」（`:61-64`），`design.md:60`、`tasks.md:18`、`verification-contract.md:27` 同步。标准流的首段空 args 现在有明确的开行路径与红判据。 |
| R5 | **闭合** | `tasks.md:9` 已把清单写为 23 处并注明 `test_turn_loop.py:533` 是 `*args`；`tasks.md:14` 明确 helper `build_session_env` / `run_session_fixture` 加 `on_tool_delta` 透传，`run_session` / `run_session_env` 都不加。实现时 helper 应直接调用 `run_session_env`（env 已带字段），与「`run` 不装工具 sink」一致。 |
| R6 | **闭合** | `docs/verification/tool-args-streaming-uat.md` 已建，7 个场次、观察表、场次 1/4 先问人都在。 |
| R7 | **闭合** | `verification-contract.md:14,29`、`tasks.md:19`、`design.md:87,121`、UAT 场次 6 都补了 `run --stream` 无片段判据。 |
| R8 | **闭合** | `proposal.md:28`、`design.md:71`、`tasks.md:14` 已明确三处 `generate`，压缩摘要（`turn_loop.py:1012`）不传任何 sink。 |
| R9 | **闭合**（契约表未镜像，非阻塞） | `tasks.md:7,18` 要求非排序键、冒号前后空格、边界空白与 stderr 逐字符断言；`design.md:122` 同步。`verification-contract.md:29` 的判据表没有单独一行，但坏法 #6 与 tasks 已覆盖，不构成新缺口。 |
| R10 | **闭合** | `proposal.md:47`、`verification-contract.md:63`、`tasks.md:3` 均写明按推荐 A 起草，人裁选 B/C 或覆盖 `run` 时整份重写。 |
| R11 | **闭合** | `specs/chat-tool-events/spec.md:13` 改为「第一段回调（无论片段是否可见）」，`design.md:83` 同步为「第一段回调」。R4 的「首段空 args」是新的语义问题，不是 R11 的措辞残留。 |
| R12 | **闭合** | `design.md:62`「已经收过的行 MUST NOT 再补换行」、`specs/chat-tool-events/spec.md:15,36-39`、`verification-contract.md:26`、`tasks.md:18` 都有「两行之间无空行」判据。 |
| R13 | **闭合** | `design.md:126-138` 13 条；`verification-contract.md:31-47` 明确「以 design 13 条为准」并逐条镜像；`tasks.md:32` 以 13 条为准。三份集合已统一。 |
| R14 | **闭合** | `verification-contract.md:3` 改为「通过后进入 apply」；`:29` 明确 `--stream` 与 `--no-stream` 的 stdout 都没有参数 JSON。 |
| R15 | **条件闭合** | `proposal.md:47` 与 `tasks.md:26` 写明人裁接受 simplified 后、归档前补 ADR 0055；ephemeral 沿用 ADR-0032。当前 `docs/adr/0055-*.md` 尚未创建，属于人审接受后的 apply 步骤，不作为本轮缺口。 |

### 第三轮闭合结论

- **R4 已闭合**：id 锚与开行条件拆分；「首段空、次段非空」Scenario、tasks 3.1、契约判据三处都有。上一轮担心的「标准流首段空 args 不开行」不再成立。
- **R3 已闭合**：design 2.6 先收当前行再降级；tasks 3.1 与契约同步「先收当前行」。
- **R5 已闭合**：23 处含 `*args` 的注释、helper 透传、`run_session` / `run_session_env` 不加都写明；实现路径无歧义。
- 没有仍未闭合项；可进入 apply。

### 本轮确认不变

- 原 R1 的高危问题已消除：取消分叉现在有两条独立 Scenario，`PROVIDER_ABORTED` 与「完整返回后取消」不再混写。
- 原 R2/R3/R6/R7/R8/R10/R12/R13/R14 均已在 design/spec/tasks/contract 之间对齐。
- DSH 一手引用未因本轮修订改变；`translate.ts:152-170`、`chunk-rows.ts:96-181`、`tool-call-model.ts:165-239`、`mock-adapter.ts:45-46` 仍与 proposal 对齐。
- 三项均已闭合；没有未闭合项，可进入 apply。
