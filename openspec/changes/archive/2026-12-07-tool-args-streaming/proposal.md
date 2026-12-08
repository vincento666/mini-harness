# tool-args-streaming：工具调用参数增量的终端可见性

## Why

`restore-chat-streaming` 场次 1（会话 `82db8aad…`）暴露了一个可见性缺口：模型把长文本放进 `tool_calls.arguments`（例如 `bash.command` 里的一段程序）时，正文 sink 没有内容可显示，参数增量也不呈现；读者在整段工具调用结束前看不到任何进展，随后 `[tool] bash {...}` 在流末一次性打出全文。这是 H2 的既有边界：流式 `tool_calls` 只按 index 拼装，参数片段不交给任何 sink。

`docs/CURRENT.md` 已把它记为开放缺口（「工具调用参数增量的终端可见性，待办，2026-11-25，另开 change」），并要求：把参数增量接进 sink、在 stderr 给可见反馈，不污染 stdout 正文投影、不改日志形状；范围与判据另立 propose。

## What Changes

- **provider 契约新增一个可选 sink**：`on_tool_delta`，形状 `(step_id, index, call_id, name, arguments_fragment)`。OpenAI 兼容适配器在流式 `delta.tool_calls` 的每个条目上回调一次：`call_id` / `name` 是该 index 已累积到此刻的值，`arguments_fragment` 是这一段原始片段（**允许空串**，对齐 DSH 的 `tool-call-delta`）。mock fixture 新增可选 `tool_deltas`，同一份契约可测。
- **步循环只做透传**：`SessionEnv` 新增 `on_tool_delta`，`_capture_sinks` 绑定当前 `step_id` 后转发。工具参数增量 **MUST NOT** 置 `DeltaState.streamed_any`——取消分叉仍只看正文/思考增量。
- **chat `--stream` 的终端反馈**：`_ChatStreamRenderer` 在 stderr 增量追加参数片段，拿到非空 `call_id` 后首段打 `[tool] <name> ` 头；`tool/call` 事件按 `tool_call_id` 认领已流式行、只收行不重打。`--no-stream` 完全不变（`chat` 没有 `--events`，jsonl 是 `run` 的旗标，不在本 change 范围）。
- **不改变的四面**：stdout 正文投影、日志事件类型与载荷、`replay`、host SSE。参数增量仍是 ephemeral，不落日志。
- **明确不做**：把 delta 写进日志或做 DSH 式 chunk 折叠、SSE/host 的工具参数帧、原始参数以外的工具专属摘要渲染、`run --stream` 的工具事件行（见「待裁决」）。

**DSH 对照**（一手资料，commit `47f943859bef60e4160492346772ded9b24f765a`）：

| 机制 | DSH | mini 本提案 | 结论 |
|---|---|---|---|
| wire → 统一 chunk | `translate.ts:152-170` 把每个 `delta.tool_calls` 条目翻成 `tool-call-delta {index, id, name?, argumentsDelta}`，空片段也发；`index` 是 DSH 的全局 block index，另有 `block-start` / `block-end` | 每个 wire 条目回调 sink，`id`/`name` 传累积值，片段原样；`index` 直接用 wire 的 `tool_calls[].index`，无 block 生命周期 | simplified（代价：没有统一 chunk 信封） |
| 持久化 | `chunk-rows.ts:96-175` 把 delta chunk 落为 `tool-call-chunks` 并折叠 | 不落日志，保持现有事件形状 | simplified（代价：replay 时没有部分参数可看） |
| UI 呈现 | `tool-call-model.ts:165-239` 从部分 args 派生 tool 专属摘要（`bash` 取 `description` 再 `command`；`read` 取 `path` / `file_path` / `url`），解析失败回退 raw 首行 | 终端追加原始 JSON 片段，不做解析/重写 | simplified（代价：显示的是原始 JSON，不是摘要） |
| 测试替身 | `mock-adapter.ts:45-46` 把 args JSON 拆成两个 fragment | fixture `tool_deltas` 同形 | aligned |

## Impact

- 代码：`provider/contract.py`（sink 类型与 `generate` 签名）、`provider/openai_compat.py`（流式回调）、`provider/mock.py`（fixture）、`loop/turn_loop.py`（`SessionEnv`、`_capture_sinks`、三处 `generate` 调用；压缩摘要不传 sink）、`cli/main.py`（renderer 与 observer 协同）。
- 规格：`provider` MODIFIED（契约、mock、流式拼装）；`chat-streaming` MODIFIED（sink 清单、取消口径、日志不变）；`chat-tool-events` MODIFIED（`tool/call` 行的流式形态与不重复）。
- 测试：`tests/test_provider_openai.py`（seam ⑤ 假 SSE）、`tests/test_provider_mock.py`（fixture）、`tests/test_chat*.py`（seam ⑥ 黑盒）、`tests/test_turn_loop*.py`（seam ① 透传与取消）。
- 文档：`docs/CURRENT.md` 的开放缺口在该 change 归档时移除。

## Non-goals

不落日志、不新增事件类型、不改 `tool/call` / `model/response` 载荷；不做 host SSE 工具参数帧；不做 DSH 的 chunk 折叠与历史回放部分参数；不做工具专属摘要渲染、终端回车重写、语法高亮；不覆盖 `run --stream`（除非人裁要求）；不改变重试、取消、预算与围栏语义。

## 待裁决

1. **终端呈现方式**（推荐 A）：
   - **A**：stderr 增量追加原始 JSON 片段，拿到非空 `call_id` 后首段打 `[tool] <name> ` 头；单调用结束时该行就是 `[tool] <name> <raw JSON>`，`tool/call` 按 `tool_call_id` 认领后不再重打。代价：显示的是模型原始 JSON（可能无空格、键序随模型），不再是现在排序后的规范 JSON；无 `id` 的野生响应降级为落盘时规范行。
   - **B**：运行中只显示一行占位（如 `[tool] <name> 参数流入中…`），流末仍打现有规范 JSON 行。代价：长文本仍要等到流末才可见，缺口只补了一半。
   - **C**：照 DSH 从部分参数派生工具专属摘要（`bash.command` / `read.path`），终端回车重写。代价：需要容忍不完整 JSON 的解析与回退，复杂度和测试面最大。
2. **同一步多个工具调用**（推荐按 index 分行）：A 下每个调用一行，新 index 首段到达时收上一行；不合并、不交错。是否接受多行？
3. **`run --stream` 是否一并覆盖**（推荐否）：`run` 当前不打印任何 `tool/*` 事件行，原缺口也发生在 `chat`；若要覆盖，需同时给 `run` 装 observer，范围扩大。
4. **DSH 持久化差异**：**已裁 deferred**（2026-12-07，v1 单用户远程）——本件仍 ephemeral，P3 `durable-stream-chunks` 落日志并回放，届时复审 ADR-0032。本件不再把「replay 看不到参数流入」作为永久取舍。

**起草状态**：design、三份 spec delta 与 tasks 均按推荐项（A、按 index 分行、不覆盖 `run`、本件 ephemeral）起草；人裁选 B/C 或要求覆盖 `run` 时整份 delta 重写。ADR 0055 只记本件的过渡取舍（终端原始片段、只给 chat、ephemeral）；chunk 信封与持久化在 P2/P3 另立 ADR。

## 简化与推迟的处置（人审补充）

**2026-12-07 人裁修订**：v1 定为**单用户远程**（一个 owner，多设备/标签页），多用户无限期后置、不排期；统一 chunk 与可回放因此从「永久简化」升级为「壳前欠债」；本件只做 chat 端的过渡形态。

| # | 点 | 现在的代价 | 处置 | 何时补 / 触发 | change 名与先决条件 |
|---|---|---|---|---|---|
| 1 | 形状：不引入 DSH 式 `StreamChunk` / `block-start` / `block-end`，`index` 用 wire 下标 | 没有统一 chunk 信封；host 与持久化不能直接复用 | **deferred**（壳前 P2） | 人裁已定：v1 单用户远程需要统一消费与重连契约 | `session-stream`；会话层统一 chunk，本件之后、host 帧之前 |
| 2 | 机制：provider 直接回调 sink，不经 adapter→session→消费层管道 | 消费面写死在装配点；chat/run/serve/host 各自装配，调试行为不可迁移 | **deferred**（壳前 P2，与 #1 同批） | 同 #1 | 同 #1；chat/run/serve/host 消费同一条流 |
| 3 | 面：终端显示原始 JSON 片段，不做工具专属摘要 | 长参数可读性差；键序与空格随模型 | deferred（壳后 P4） | UAT 或真实使用中原始 JSON 不可读，或壳需要摘要卡片 | `tool-args-summary`；复用 chunk 累积，日志不变 |
| 4 | 组合：sink 只给 `chat --stream`，`run --stream` 不显示工具进度 | `run --stream` 的 stderr 没有工具参数反馈 | deferred（壳后 P4） | `run --stream` 有真实使用需求 | `run-tool-args-streaming`；先确认不污染脚本输出 |
| 5 | host：SSE 没有工具参数帧 | 壳在 `tool/call` 时不缺参数；缺的是生成期观感与重连过程 | **被 P2 覆盖** | 壳前 | `session-stream` 统一产出；host 只是 SSE 适配器；原独立帧取消 |
| 6 | 回放：参数增量不落日志 | replay 看不到参数流入；中途重连看不到已发生片段 | **deferred**（壳前 P3） | v1 单用户远程要求中途重连 | `durable-stream-chunks`；落日志、`seq` 回放，复审 ADR-0032 |
| 7 | 远程安全 | 单 token、无 Origin/CSRF 强化、未冻结宿主协议、绑非 loopback 前 M15b 未做 | **独立前置**（v1 前 P1） | 任何远程暴露之前 | `host-single-user-remote` + `m15b-write-deny`；协议冻结在 chunk 形状定稿后；多用户无限期后置、不排期 |

**壳侧盘点**：2026-12-07 的独立核查见 [host-inventory-review](file:///Users/vincento/work/develop/mini-harness/docs/verification/tool-args-streaming-host-inventory-review.md)。两条修正必须记住：① chat 的 `_tool_observer` 只是 stderr 渲染，不产生帧；产生 durable 帧的是 host 的 append observer。② DSH 没有 ephemeral 概念，参数增量是 durable chunk 且可回放；mini 的 ephemeral 是过渡形态，P3 后对齐。

**欠债什么时候补**：

- **现在**：本 proposal 记处置；`docs/roadmap.md`「壳前流式欠债」与 `docs/CURRENT.md` 开放缺口记 P2/P3/P4 与安全前置。
- **归档时**：把 #1–#7 的处置同步进 CURRENT/roadmap；本件 tasks 不含实现。
- **ADR**：ADR 0055 只记本件的过渡取舍（终端原始片段、只给 chat、ephemeral）；P2 补 chunk 信封 ADR，P3 复审/取代 ADR-0032。
- **P4 触发式**：按正常 propose 单立；P2/P3 是已承诺的壳前欠债，不等触发。
