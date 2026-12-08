# Design: tool-args-streaming

## 0. 目标与边界

在 `chat --stream` 下，让工具调用的**参数**在流式读取期间就出现在 stderr，而不是等 `tool/call` 落盘后一次性打全文。只改「看得见」这一层：模型输入输出、日志、replay、host SSE 都不动。

`run --stream` 不装工具参数 sink（原缺口在 chat，且 run 目前不打印任何 `tool/*` 行）；`host` 不接（SSE 没有工具增量帧，另立 change）。

## 1. 形状（数据与接口）

### 1.1 sink 类型

```python
# provider 面：provider 不知道自己跑在哪个 step，第一个参数传 ""（与 ReasoningSink 同构）。
ToolDeltaSink = Callable[[str, int, str, str, str], Awaitable[None]]
# (step_id, index, call_id, name, arguments_fragment)
```

- `index`：OpenAI 流式 `tool_calls[].index`，同一步内稳定。
- `call_id` / `name`：该 index **到此刻为止**累积的值；模型没给就是空串。
- `arguments_fragment`：这一段原始 `function.arguments` 字符串；**允许空串**。不做拼接、不解析、不脱敏。

`Provider.generate` 追加末位可选参数：

```python
async def generate(..., on_delta=None, on_reasoning=None, on_tool_delta: ToolDeltaSink | None = None)
```

`SessionEnv` 追加 `on_tool_delta: ToolDeltaSink | None = None`，由 `_capture_sinks` 绑定 `step_id` 后转发；provider 收到的第一个参数被忽略（与 reasoning 包装一致）。

### 1.2 mock fixture

条目新增可选 `tool_deltas`：

```json
{
  "content": "",
  "tool_calls": [{"id": "call_1", "name": "bash", "arguments": {"command": "ls"}}],
  "finish_reason": "tool_calls",
  "tool_deltas": [
    {"index": 0, "arguments": "{\"comm"},
    {"index": 0, "arguments": "and\": \"ls\"}"}
  ]
}
```

- 每项必须是对象：`index` 是整数（`0 <= index < len(tool_calls)`），`arguments` 是字符串；可选 `id` / `name` 是字符串。
- 发出顺序与数组顺序一致；`id` / `name` 缺省取该 index 最终 `tool_calls` 的对应字段（允许显式 `""`，用于测「名字晚到」）。
- 给了 `tool_deltas` 但没有对应 `tool_calls`、或形状不合法，是 `FIXTURE_INVALID`（会话开始前退出码 2）。
- 没有 `tool_deltas` 时 mock 不制造工具增量，旧 fixture 逐点不变。

### 1.3 终端行

单调用、有参数片段时，`chat --stream` 的 stderr 形如：

```
[tool] bash {"command": "ls"}
```

- 开行条件：该 index 的**第一段回调**带非空 `call_id`（记为这个调用的 id 锚）；在此前提下，**第一段非空 `arguments` 片段**到达时开头行。`name` 可以晚到（头行写 `?`），空片段不开行——只有空参数的工具仍由 `tool/call` 打完整规范行 `[tool] <name> {}`。第一段回调没有非空 `call_id` 的调用永不开行，后续拿到 id 也不补开。
- 片段原样追加；片段里若有真实换行，它就是多物理行。这里的「行」指从 `[tool]` 头到收行之间的字节块，收行只保证块尾是换行，不保证块内单行。
- 收行时机：`tool/call` 认领、下一个调用开行、正文/思考到达、轮末。已经收过的行 MUST NOT 再补换行（避免空行）。
- 该行就是 `tool/call` 行本身：**按 `tool_call_id` 认领成功时，`tool/call` 只收行，不再打印规范 JSON 行**。
- 没有流式片段的调用（未装 sink 的入口、`--no-stream`）仍走原 `_tool_observer` 的规范行，逐点不变；该 observer 只装在 chat，`run` 从不安装。

## 2. 机制（谁在何时做什么）

1. **provider**：流式路径在 `delta.tool_calls` 的每个条目上先更新 `tool_call_parts[index]`，再回调一次 `on_tool_delta("", index, part["id"], part["name"], fragment)`。**wire 上出现几个条目就回调几次**，即使 `arguments` 缺失或为空（对齐 DSH `translate.ts:152-170` 的 `tool-call-delta`，空 fragment 也发）。非流式路径与未装该 sink 时一次都不回调。
2. **流式触发条件**：`on_delta` / `on_reasoning` / `on_tool_delta` 任一非空即走流式；三者都为空时与非流式逐点相同。
3. **步循环**：`_capture_sinks` 返回第三个包装 `tool(step_id, index, call_id, name, fragment)`，用当前步的 `step_id` 覆盖 provider 传的空串。**不写入 `_StepCapture`**（参数不是回复块），**不置 `DeltaState.streamed_any`，也不写 `first_delta_at`**（取消分叉与首 token 指标只看正文/思考）。
4. **三处 `generate` 调用**：正常一步与上下文超限重试传同一个包装；**压缩摘要请求（`purpose=compaction`）MUST NOT 传任何 sink**——它保持非流式，不改变 usage / `stream_options` / 失败路径。
5. **CLI（chat `--stream`）**：`_ChatStreamRenderer` 新增 `tool_delta`；`_tool_observer(renderer)` 在 `tool/call` 时先问 renderer 该 `tool_call_id` 是否已开行。
   - 已开行：确保该行以换行结束（已收过则不重复补）并记下 name，供后续 `tool/result` 行使用；**不重打**。
   - 未开行：原样打印 `[tool] <name> <arguments JSON>`。
6. **多调用同一步**：按 index 分行。新 index 的第一段可见片段到达时，先给上一行换行，再开新行。renderer 以 `tool_call_id` 为键记录本轮已开行的调用；`tool/call` 按该 id 认领。**交错降级**：若某个已开行的 index 在另一行打开后又回来（wire 交错），先给当前行换行，本步 MUST 停止再开新的流式行；已显示的片段作为进度残留，所有调用在 `tool/call` 时各打一次完整规范行（完整参数因此可见一次，允许与残留片段重复）。
7. **与正文/思考的交界**：开工具行前先封思考行；若本步已向 stdout 流过正文（行还没收），先向 stderr 写一个换行再开工具行，避免 `[tool]` 粘在正文末尾。工具行打开期间来了正文或思考，先给工具行换行。`finish_turn` 先收工具行，再做原有 stdout 收尾与标记重置。

## 3. 语义与边界

- **只追加**：片段原样写 stderr，不 trim、不排序、不加空格、不重新序列化。模型给出的 JSON 若不合法，流末仍按现有规则塌 `PROVIDER_SCHEMA_INVALID`；屏幕上已出现的半截片段不撤回。
- **空片段**：provider 仍回调；renderer 只在**片段非空**时开头行（name 单独非空不够）。只有空片段的调用不会提前出现行，`tool/call` 时按未流式显示处理，完整规范行包含 `{}`。
- **片段内换行**：原样保留。收行后块尾是换行；块内多物理行是模型输出的一部分，不做行数或宽度限制。
- **id 缺失或晚到**：某个 index 的第一段回调没有非空 `call_id` 时，该调用整体不开行、不缓存片段；后面再拿到 id 也不补开（否则显示的是缺前缀的 JSON）。该调用落盘时走规范行，参数只出现一次、且是完整对象。OpenAI 兼容端点按协议在首批 `tool_calls` 条目里给 `id`，这是为「无 id / id 晚到」的野生响应定的降级，不是常态。
- **取消与首 token**：工具参数增量不算「本步流过增量」，`streamed_any` 与 `first_delta_at` 只看正文/思考；因此「只流了参数就被打断」仍按未落盘分叉。模型完整返回、取消恰好落在写 `model/response` 之前时，该记录照写，`streamed=false`、`first_token_ms=null`。
- **重试**：provider 的重试判定发生在读到任何流式增量之前（429/5xx 的响应体不是流）；流中断是 `PROVIDER_TRANSPORT`，不重试。工具增量不改变这两条。
- **`--no-stream`**：不装 sink，observer 无 renderer，行为与加本能力之前逐点相同。
- **`run`**：不装工具参数 sink，也不装 `_tool_observer`；`run --stream` 的 stderr 与加本能力之前一致。
- **host**：`SessionEnv.on_tool_delta` 默认 `None`，host 不传；SSE 帧集合不变。

## 4. 不变量

- **A（日志唯一真源）**：参数片段不落日志，`model/response`、`tool/call` 的键集合与值不变；`replay` 逐点相同。
- **B（失败是结果）**：sink 回调不改 provider 的失败判定；非法 JSON 仍塌 `PROVIDER_SCHEMA_INVALID` 结果。
- **C（回合主循环显式）**：新增的只是一条透传链，循环的停止判定、派发顺序、轮次语义不变。
- **D / E / F**：不触碰窗口预算、围栏与日志可观测性。

## 5. 失败与降级

- sink 抛异常时与现有 `on_delta` / `on_reasoning` 同口径：异常逃出 `generate`（内核故障路径），本 change 不新增捕获。
- 参数片段未形成合法 JSON：屏幕保留已追加片段，日志无 `model/response`、无 `tool/call`，按既有 provider 失败收尾。
- 终端不是 tty：与现有 stderr 输出一致，不做探测、不降级。

## 6. 范围与判据映射

| 行为 | seam | 判据（钉值） |
|---|---|---|
| provider 每个 wire 条目回调一次，id/name 累积、片段原样 | ⑤ | 假 SSE 两段 args → 两次回调，`(index, id, name, fragment)` 逐值相等；空 fragment 条目也回调 |
| 非流式 / 未装 sink 零回调 | ⑤ | 同一份响应走非流式，回调次数 0；`AssistantTurn` 逐字段相同 |
| 只装 `on_tool_delta` 也走流式 | ⑤ | 不装正文/思考 sink、只装参数 sink 时仍发 `stream: true` 并收到回调 |
| 参数片段不混进思考 | ⑤ | 工具专用响应下 `on_reasoning` 回调次数 0，stderr 无 `[thinking]` |
| mock 按 `tool_deltas` 顺序发 | ⑤ | 序列与 fixture 逐项相等；坏形状是 `FIXTURE_INVALID` |
| 步循环绑定 step_id、不置 `streamed_any`/`first_delta_at` | ① | 回调收到 `t<n>`；只流参数后流中断 → 无 `model/response`；只流参数但模型完整返回、取消在写记录前 → 记录照写且 `streamed=false`、`first_token_ms=null` |
| 压缩摘要请求不带 sink | ① | 触发压缩的那一步，摘要 `generate` 收到的 `on_delta`/`on_reasoning`/`on_tool_delta` 全为 `None`，摘要请求非流式 |
| chat 在 `tool/call` 之前可见、之后不重复 | ⑥ | stderr 中片段先于 `[tool] bash ->`；`[tool] bash ` 头恰一次 |
| 命中流式行必须收行且不重复补 | ⑥ | 参数块以 `\n` 结束，下一行以 `[tool] bash ->` 开头；两个调用之间没有空行；不出现 `}{"}[tool]` |
| 多调用分行与交错降级 | ⑥ | 顺序片段 → 两条独立行；交错 `0,1,0` → 本步停止开新流式行，两个完整规范行各一次，不出现 `}{` |
| id 缺失或晚到时不开行 | ⑥ | 第一段无 `id` 时无半截行，落盘时完整规范行恰一次 |
| 空参数/片段内换行 | ⑥ | 空 `arguments` 不开行，落盘行含 `{}`；多行片段原样保留且块尾是换行 |
| 工具行与思考/正文交界 | ⑥ | 思考先收行；正文已流时工具行前先换行，`[tool]` 不贴正文；工具行后正文到达时先换行、`[answer]` 独占一行 |
| `--no-stream` 不变 | ⑥ | 无片段且规范行一次，stdout/stderr 与加本能力前逐点相同 |
| `run --stream` 不变 | ⑥ | 带 `tool_deltas` 的 fixture 跑 `run --stream`，stderr 无参数片段，与加本能力前逐点相同 |
| 原始片段不被规范化 | ⑥ | fixture 用非排序键、冒号前后带空格、片段边界带空白；stderr 逐字符含原文，且不等于 `json.dumps(sort_keys=True)` |

## 7. 坏法清单（变异种子）

1. 把 arguments 片段交给 `on_delta` → stdout 出现 JSON。
2. 工具片段到达时置 `streamed_any` / `first_delta_at` → 模型完整返回后取消会丢 `model/response`，或首 token 指标被污染。
3. `tool/call` 对已流式调用仍打印规范行 → 长参数出现两遍。
4. 未装 sink 或非流式路径也回调 → `--no-stream` / `run --stream` 的 stderr 多出片段。
5. 同一步两个调用的片段写进同一行 → `}{` 粘连。
6. 片段被 strip / 排序 / 重新 `json.dumps` → 不再等于模型原文，判据钉的序列红。
7. `tool/call` 命中流式行但不收行 → 结果行粘在参数后面。
8. 把参数片段交给 `on_reasoning` → stderr 出现 `[thinking]` 且片段混进思考。
9. id 为空或晚到也开行 → `tool/call` 无法认领，规范行与半截行并存。
10. 交界处不换行 → `[thinking]`/`[answer]`/正文或结果行粘在参数后面。
11. 交错片段写进当前行 → 另一调用的 JSON 混入，出现 `}{` 或参数错位。
12. 空参数也开行 → 最终行丢了 `{}`，规范形状不完整。
13. 压缩摘要请求传了 sink → 摘要变成流式，usage 与失败路径改变。

## 8. 不验什么

- 不验 host SSE、日志回放部分参数、DSH 式 chunk 折叠。
- 不验工具专属摘要、语法高亮、终端宽度截断与回车重写。
- 不验 `run --stream` 是否新增工具事件行（本 change 明确不新增），只验它没有参数片段。
- 不验网络、真实端点在本设计层的行为（由收尾真实端点场次覆盖）。
