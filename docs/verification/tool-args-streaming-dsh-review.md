# tool-args-streaming 契约与 DSH 对齐复核（两轮）

**日期**：2026-12-07

**复核对象**：`openspec/changes/tool-args-streaming/`（proposal / design / verification-contract / tasks / 三份 spec delta）

**复核输入**：`docs/reference/dsh-alignment-checklist.md`、`docs/process/devops-loop.md` §0.4、现状实现（`provider/contract.py`、`provider/openai_compat.py`、`provider/mock.py`、`loop/turn_loop.py`、`cli/main.py`），以及 DSH 一手 checkout（commit `47f943859bef60e4160492346772ded9b24f765a`）。

**第二轮总判定**：**GAPS**。第一轮 9 条中 7 条已闭合（G1/G3/G4/G5/G7/G8/G9），2 条部分闭合（G2/G6），另新增 2 条 low 残余（N-C/N-D）；合计 4 条 low，无 high/medium 残留。

---

## 一、第二轮关闭矩阵

| Gap | 第一轮 severity | 第二轮状态 | 证据（当前版本） | 说明 |
|---|---|---|---|---|
| G1 `chat --events jsonl` 不存在 | high | **已闭合** | `proposal.md:13` 明写「`chat` 没有 `--events`，jsonl 是 `run` 的旗标，不在本 change 范围」；`design.md:63`、`:84-85` 已删 chat 的 jsonl 断言；`specs/chat-tool-events/spec.md:15` 只保留 `--no-stream`；`verification-contract.md:27`；`tasks.md:19`。全目录检索无残留 `--events jsonl` 的 chat 断言。 | 错误面已从规格/契约/tasks 清除。 |
| G2 `run` 与 `_tool_observer` 自相矛盾 | medium | **部分闭合** | `design.md:85` 已明确「`run` 不装工具参数 sink，也不装 `_tool_observer`」；但 `design.md:63` 仍写「没有流式片段的调用（未装 sink、`--no-stream`、`run`）仍走原 `_tool_observer` 的规范行……该 observer 只装在 chat」。 | 同一份 design 内仍把 `run` 列进 observer 规范行，见 N-A。 |
| G3 坏法 #7 命中后不收行无判据 | medium | **已闭合** | `design.md:112`「参数行以 `\n` 结束，下一行以 `[tool] bash ->` 开头；不出现 `}{"}[tool]`」；`verification-contract.md:24`；`specs/chat-tool-events/spec.md:32-35`；`tasks.md:18`。 | 判据与 Scenario 都钉了换行。 |
| G4 只装 `on_tool_delta` 的流式触发无正例 | medium | **已闭合** | `design.md:107`；`verification-contract.md:21`；`specs/provider/spec.md:93-96`；`tasks.md:7`。 | 正例已补。 |
| G5 id 缺失 / FIFO 兜底无判据 | medium | **已闭合** | 语义改为按唯一键 `tool_call_id` 认领、id 空不开行：`design.md:60-61`、`:74`、`:81`、`:114`；`verification-contract.md:25`；`specs/chat-tool-events/spec.md:42-45`；`tasks.md:18`。 | FIFO 兜底已删除，改为明确的降级规则。 |
| G6 交界面 / 轮末收行无红判据 | medium | **部分闭合** | 思考/正文交界已闭合：`design.md:115`；`verification-contract.md:26`；`specs/chat-tool-events/spec.md:52-60`；`tasks.md:18`。轮末收行仍只有 `design.md:60`、`:75` 的机制描述、`specs/chat-tool-events/spec.md:13` 的 Requirement 句子与 `tasks.md:20` 的绿任务，没有 Scenario/红判据。 | 见 N-B。 |
| G7 参数不混进 reasoning 无判据 | low | **已闭合** | `design.md:108`；`verification-contract.md:21`；`specs/provider/spec.md:98-101`；`tasks.md:7`。 | 正文与 reasoning 两半都有判据。 |
| G8 `index` 语义被标 aligned | low | **已闭合** | `proposal.md:21` 已改 simplified，并写明「`index` 是 DSH 的全局 block index，另有 `block-start` / `block-end`；mini 直接用 wire 的 `tool_calls[].index`，无 block 生命周期」。 | 与一手实现一致。 |
| G9 摘要键序示例不精确 | low | **已闭合** | `proposal.md:23` 已改为「`bash` 取 `description` 再 `command`；`read` 取 `path` / `file_path` / `url`」，与 `tool-call-model.ts:142-150` 一致。 | 示例已精确。 |

---

## 二、仍未闭合 / 新发现的 gap

#### N-A（low）`design.md:63` 仍把 `run` 列进 `_tool_observer` 的规范行

- 位置：`design.md:63`；对照 `design.md:85` 与 `cli/main.py:534`、`:864`。
- 说明：`design.md:85` 已说 `run` 不装 observer，但 `:63` 的括号仍写「（未装 sink、`--no-stream`、`run`）仍走原 `_tool_observer` 的规范行」。两处对同一事实给出相反表述；`run` 实际从不安装 observer。
- 影响：实现者可能误给 `run` 装 observer，或测试去断言一条不存在的行。

#### N-B（low）`finish_turn` / 轮末收工具行仍无 Scenario 或红判据

- 位置：`design.md:60`、`:75`（机制）；`specs/chat-tool-events/spec.md:13`（Requirement 有「或该轮结束时，先给上一行换行」）；`verification-contract.md:20-27` 与 `specs/chat-tool-events/spec.md:27-60` 的 Scenario 都没有这一条；`tasks.md:20` 只在绿任务里提「轮末清理」。
- 说明：工具行由参数增量开行、但 `tool/call` 未落盘就走轮末收尾（例如 provider 流末非法 JSON，`design.md:98` 说无 `model/response`、无 `tool/call`）时，`finish_turn` 是否收行没有任何判据钉住。删掉该收行逻辑不会变红。
- 影响：失败路径上下一轮输出可能与半截参数行粘连。

#### N-C（low）`call_id` 晚到的混合序列未定义

- 位置：`design.md:60`（拿到非空 `call_id` 才开头行）、`design.md:81`（`call_id` 为空时不开行、不缓存片段）；`specs/chat-tool-events/spec.md:42-45` 只覆盖「`id` 为空」的整条调用。
- 说明：若同一调用先到无 `id` 的片段、后到带 `id` 的片段，前段因「不缓存」被丢弃，后段开行；`tool/call` 按 `tool_call_id` 认领成功后又不打规范行，stderr 可能只显示后半截 JSON。该混合序列既没有判据，也没有语义裁决。
- 影响：只影响「无 id 的野生响应」这一降级边界；OpenAI 兼容端点正常在首批条目给 `id`，但设计既然写了降级，就应把混合序列说清。

#### N-D（low）`tasks.md` 的变异清单与新增坏法不同步

- 位置：`tasks.md:31`（只列 6 个变异）；对照 `design.md:127-129` 新增的坏法 8（参数混进 reasoning）、9（id 为空也开行）、10（交界处不换行）；`verification-contract.md:31-39` 的坏法表也缺 design #10（虽然判据 `:26` 覆盖交界）。
- 说明：5.3 说「至少覆盖……六处」，但新增的三类坏法没有进变异计划；设计里的坏法总数已是 10。
- 影响：收尾变异测试可能漏掉本轮新增的三条覆盖。

---

## 三、六项检查（第二轮）

| 检查 | 结论 | 摘要 |
|---|---|---|
| ① 可追溯 | **PASS** | 目标 → 4 条可观察行为 → 判据成链；G3/G4/G5/G7 的判据已补，G6 的交界部分已补。 |
| ② 可证伪 | **PASS** | 已无无法执行的判据（G1 的 chat jsonl 已删除）；新补的收行、流式触发、reasoning、id 空、交界判据都能在实现改坏时变红。 |
| ③ 坏法覆盖 | **GAPS（low）** | 契约列了 9 个坏法、design 列了 10 个（数量达标），但 N-B 的轮末收行、N-C 的 id 晚到混合序列没有判据；N-D 的变异清单未同步新增坏法。 |
| ④ 范围 | **PASS** | `不验什么` 明确（`verification-contract.md:43-46`、`design.md:131-136`）；未把实现细节写进验证契约。N-A 是 design 表述错误，不是范围漂移。 |
| ⑤ 可读 | **PASS** | 目标一句话可被非实现者读懂（`verification-contract.md:7`），4 条可观察行为各自对应 seam。 |
| ⑥ 对齐 | **PASS** | 四个 DSH 机制均指到一手赋值点（`translate.ts:152-170`、`chunk-rows.ts:96-175`、`tool-call-model.ts:165-239`、`mock-adapter.ts:45-46`）；G8/G9 已关闭。mini 的 `_capture_sinks`、`DeltaState.streamed_any`、`_ChatStreamRenderer` 行状态仍明写「无对照」。 |

---

## 四、DSH 十项对齐（第二轮）

| # | 项 | DSH 怎样 | mini 本 change 怎样 | 结论与依据 |
|---|---|---|---|---|
| 1 | 形状 | `StreamChunk` 联合类型里的 `tool-call-delta {index, id, name?, argumentsDelta}`，另有 `block-start` / `block-end`；`types.ts:291-303`，发出点 `translate.ts:163-169`。 | `ToolDeltaSink(step_id, index, call_id, name, arguments_fragment)` 回调；`index` 是 wire `tool_calls[].index`，`name` 恒为字符串（缺失为空串），无统一 chunk 信封、无 block 生命周期。`proposal.md:21`、`design.md:15-21`。 | **simplified**。proposal 已按此结论改写；代价是没有统一 chunk 信封与 block 生命周期。依据：`types.ts:291-303`、`translate.ts:152-169`、`design.md:19`。 |
| 2 | 机制 | adapter 把 wire delta 翻成 `StreamChunk`；runtime/session 消费并落 `assistant/chunk`；trajectory 再累积 `argsRaw`（`trajectory-assistant-definition.ts:134-146`）。 | provider 在 SSE 解析处直接回调可选 sink；步循环 `_capture_sinks` 绑定 `step_id` 后转发；CLI renderer 直接写 stderr。`design.md:67-75`、`turn_loop.py:683-710`。 | **simplified**。触发点对齐（每个 wire 条目一次），但省掉了统一 chunk 管道与 session 事件层。依据：`translate.ts:152-170`、`trajectory-assistant-definition.ts:134-146`、`design.md:67-75`。 |
| 3 | 语义 | 空 fragment 也发（`call.function?.arguments ?? ''`）；name 可选；非 JSON 片段在 UI 侧 `parseArgs` 失败回退 raw 首行。`translate.ts:161-169`、`tool-call-model.ts:119-126`。 | 空 fragment 仍回调；片段原样不 parse；流末整体 JSON 不合法才塌 `PROVIDER_SCHEMA_INVALID`，不撤回已显示片段。`design.md:79-83`、`openai_compat.py:364-379`、`:626-636`。 | **aligned**。默认值、空片段、错误词与「失败也是结果」一致；仅 `name` 恒存在（空串 vs 可选）是缺省差异。 |
| 4 | 不变量 | DSH 以日志为真源，delta 作为 `assistant/chunk` 事件可落盘。 | 参数片段不落日志、不进 stdout；A（日志唯一真源）、B（失败是结果）、C（循环显式）、D/E/F 均未触碰。`design.md:90-93`、`specs/chat-streaming/spec.md:41`、`proposal.md:12`。 | **aligned**。A–F 无放宽，执行点明确在 `openai_compat` 回调与 `_capture_sinks` 透传，且不写 `_StepCapture` / 不置 `streamed_any`。 |
| 5 | 面 | 人机面：UI 从部分 args 派生摘要与 body（`toolRowModel`）；日志面：落 `tool-call-chunks`；宿主/回放任取日志。`tool-call-model.ts:211-239`、`chunk-rows.ts:163-175`。 | 终端面：stderr 追加原始 JSON 片段；日志、stdout、replay、host SSE 都不新增该事实。`proposal.md:22-23`、`design.md:5-7`、`:84-86`。 | **simplified**。mini 的人机面显示原始片段而非工具专属摘要；代价已写（显示原始 JSON、非摘要）。依据：`tool-call-model.ts:211-239`、`chunk-rows.ts:163-175`、`proposal.md:22-23`。 |
| 6 | 失败与降级 | adapter 可抛异常，`LlmRuntime.stream()` 归一化为 terminal `error`/`aborted`（`types.ts:287-289`）；UI 对不完整 JSON 回退原文。 | 不新增异常捕获：sink 异常逃出 `generate`（沿用现有 `on_delta`/`on_reasoning` 口径）；非法 JSON 仍塌 `PROVIDER_SCHEMA_INVALID`；取消只看正文/思考。`design.md:82`、`:97-99`、`specs/chat-streaming/spec.md:34-37`。 | **aligned**。失败词与结果路径不变；与 DSH 的 runtime 归一化属既有差异（mini 的 sink 不是 adapter），本 change 不扩大。 |
| 7 | 组合与扩展 | adapter 是通用流式协议的生产者，任何消费层都可订阅 `tool-call-delta`。 | sink 是 `generate` 的选项参数，只在 chat renderer 安装；host/run 不装，host 默认 `None`。`design.md:7`、`:85-86`、`specs/chat-streaming/spec.md:41`。 | **simplified**。没有统一的订阅/分层扩展点，消费面被写死为 chat 终端；代价是 host/run 无法复用同一增量。 |
| 8 | 资源与约束 | 流式片段不设运行时上限；持久化侧按 `MIN_RUN = 3` 折叠成 chunk row，属于存储编码而非截断。`chunk-rows.ts:72-77`。 | 不新增预算、超时、并发或截断；终端行原样追加，长度随模型输出增长。`design.md:134`。 | **aligned**。本 change 没有新增约束，也没有在错误的位置加截断。 |
| 9 | 信任与授权 | 工具参数增量只是显示事实，不改变审批与沙箱边界。 | 无审批、围栏、权限或网络行为改动；参数片段只进 stderr。`design.md:93`、`proposal.md:35`。 | **aligned**。没有新的信任边界或授权点。 |
| 10 | 回放与确定性 | `tool-call-delta` 落为 `tool-call-chunks`（`args` 数组），回放可重建部分参数。`chunk-rows.ts:163-175`。 | 参数增量 ephemeral，不落日志；`replay` 与加本能力之前逐点相同；代价是回放看不到参数流入过程。`proposal.md:22`、`design.md:90`。 | **simplified**。这是 proposal 待裁决 4 已明示的取舍，沿用既有「delta 不落日志」决定。 |

---

## 五、proposal 中 DSH 行号与语义核对（第二轮）

| 提案引用 | 一手实际 | 核对结论 |
|---|---|---|
| `translate.ts:152-170`：每个 `delta.tool_calls` 条目翻成 `tool-call-delta {index, id, name?, argumentsDelta}`，空片段也发；`index` 是全局 block index，另有 block-start/end | `translate.ts:152-170` 正是该循环；`:153-157` 分配 block index 并发 `block-start`；`:161` 取 `arguments ?? ''`；`:163-169` 发 chunk | **行号与语义均准确**。G8 已闭合。 |
| `chunk-rows.ts:96-175`：把 delta chunk 落为 `tool-call-chunks` 并折叠 | `classify` 在 `:96-123`；`buildRow` 在 `:154-180` 构造 `tool-call-chunks`（`:163-175`）；`MIN_RUN = 3`（`:72-77`） | **准确**。 |
| `tool-call-model.ts:165-239`：从部分 args 派生工具专属摘要，解析失败回退 raw 首行；`bash` 取 `description` 再 `command`，`read` 取 `path` / `file_path` / `url` | `deriveSummary` 在 `:165-175`，`toolRowModel` 在 `:211-239`；`SUMMARY_KEYS` 在 `:142-150`；`parseArgs` 失败回退 `firstLine`（`:119-126`） | **行号与语义均准确**。G9 已闭合。 |
| `mock-adapter.ts:45-46`：把 args JSON 拆成两个 fragment | `:45-46` 正是 `argumentsJson.slice(0, 5)` 与 `slice(5)` 两段 | **准确**。 |
| （任务要求核对，proposal 未引）`types.ts:288-300` | `tool-call-delta` 定义在 `:295`，字段 `{type, index, id, name?, argumentsDelta}` | **准确**；`name` 可选，与 mini 的恒存在空串是缺省差异。 |
| （任务要求核对，proposal 未引）`trajectory-assistant-definition.ts:130-150` | `tool-call-delta` 在 `:134-146` 把 `argsRaw = base.argsRaw + chunk.argumentsDelta` 累积 | **准确**；proposal 未引用它，不构成冲突。 |

---

## 六、需要人裁的 simplified / deferred 清单（只列，不裁决）

1. **形状 simplified**：不引入 DSH 式 `StreamChunk` / `block-start` / `block-end`，`index` 用 wire `tool_calls[].index`，`name` 恒为字符串（空串表示未到）。
2. **机制 simplified**：provider 直接回调 sink，不经过「adapter → 统一 chunk → session 事件 → 消费层」的管道。
3. **面**：终端显示原始 JSON 片段，不做 DSH 的工具专属摘要（`bash.description/command`、`read.path/file_path/url`）。**2026-12-07 人审补充后改判 deferred**：`tool-args-summary`，触发条件见 proposal「简化与推迟的处置」#3。
4. **组合**：sink 只给 `chat --stream` 安装，host 与 `run` 不复用同一增量；无通用订阅点。**2026-12-07 人裁后**：`run` 仍 deferred（`run-tool-args-streaming`）；host 与统一订阅点改由 P2 `session-stream`（chat/run/serve/host 同一条流）覆盖，不再作为永久 simplified。
5. **回放**：参数增量不落 `tool-call-chunks`，replay 看不到参数流入。**2026-12-07 人裁后改判 deferred（壳前 P3）**：`durable-stream-chunks`，复审 ADR-0032。
6. **host SSE 工具参数帧：原独立 `host-tool-delta-frames` 取消**（2026-12-07 人裁：v1 单用户远程，多用户无限期后置）。改为会话层 `session-stream`（chat/run/serve/host 同一条流）→ P3 `durable-stream-chunks`；协议与判据见 `docs/verification/tool-args-streaming-host-plan.md`，壳侧盘点见 `docs/verification/tool-args-streaming-host-inventory-review.md`。壳 v1 不依赖它：`model/response.blocks` 已带完整参数且先于 `tool/call`。
7. **`run --stream` 工具事件行 deferred**：见 proposal 表 #4，单立 `run-tool-args-streaming`。
8. **终端呈现方式 A / B / C 待选**：proposal 待裁决 1 推荐 A（原始 JSON 增量）。
9. **同一步多调用是否按 index 分行**：proposal 待裁决 2 推荐分行。
10. **N-C 的 id 晚到混合序列**：已按「整个调用都视为无 id，落盘规范行」写入 design 与 chat-tool-events 规格（第一段无 id 即不开行、后续不补开），待确认。

---

## 附录：第二轮残余项的处置（实现者修订，待人审确认；未再开第三轮）

| 项 | 处置 | 落点 |
|---|---|---|
| N-A | design 的规范行清单去掉 `run`，改为「未装 sink 的入口 / `--no-stream`」；另有一行明确 `run` 不装 observer、stderr 与之前一致 | `design.md:60-63`、`:85` |
| N-B | 新增「轮末收行」Scenario 与判据：该步没有 `tool/call` 时参数行以换行收尾 | `specs/chat-tool-events/spec.md` 场景、`verification-contract.md`、`tasks.md` 3.1 |
| N-C | 语义钉死：某 index 的第一段片段没有非空 `call_id` 时，整个调用不开行、不缓存、后续不补开；落盘走完整规范行 | `design.md:60`、`:81`、`specs/chat-tool-events/spec.md`、判据表 |
| N-D | 变异清单从 6 处扩到 9 处，纳入 reasoning、id 为空/晚到、交界不换行 | `tasks.md` 5.3 |

---

## 附录：第一轮 gap 列表（原始记录，2026-12-07）

| Gap | severity | 第一轮位置与要点 |
|---|---|---|
| G1 | high | `proposal.md:13-14`、`design.md:63`、`:84`、`specs/chat-tool-events/spec.md:15`、`:42-45`、`verification-contract.md:14`、`:24`、`tasks.md:19` 在 chat 名下引用不存在的 `--events jsonl`。 |
| G2 | medium | `design.md:63` 说 `run` 仍走 `_tool_observer` 的规范行，但 `run` 从未安装 observer。 |
| G3 | medium | 坏法 #7「命中流式行但不收行」没有判据钉换行。 |
| G4 | medium | 没有「只装 `on_tool_delta` 也走流式」的正例判据。 |
| G5 | medium | `call_id` 缺失 / 名字不匹配的 FIFO 兜底没有判据。 |
| G6 | medium | 工具行与正文/思考交界、`finish_turn` 收行没有红判据。 |
| G7 | low | 「参数片段 MUST NOT 交给 reasoning sink」没有判据。 |
| G8 | low | proposal 把 wire→chunk 标为 aligned，但 DSH 的 `index` 是全局 block index，mini 用 wire index。 |
| G9 | low | `bash.command` / `read.path` 的摘要键序示例不精确。 |
