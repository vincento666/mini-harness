# session Specification

## Purpose
TBD - created by archiving change e2-component-seams. Update Purpose after archive.
## Requirements
### Requirement: 会话级组件组合与清单

会话开始前 MUST 从一组组件（`provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory` / `skill` / `subagent` / `runner`）组合出 `SessionComponents`；轮循环 MUST 只经该组合装配上下文（首装配、压缩后重折、溢出重试重折三处），并只经它判定压缩、provider 失败、工具面、记忆加载与技能目录，不得在循环里写死这些策略，MUST NOT 直接持有 `MemoryStore`、技能注册表或子代理 preset 表。`ToolPolicy` MUST 同时提供模型可见工具面（`specs`）与派发解析（`lookup`），两者 MUST 同源；被策略遮蔽的工具 MUST 在派发时得到 `UNKNOWN_TOOL`。`ToolPolicy` MUST 提供每次调用的并发类别与并行上限，轮循环 MUST 按它调度同一批调用；策略 MUST 只能收窄调度（把 `parallel` 追加为 `exclusive` 或降低上限），内核仍 MUST 保证会改动的工具串行、同时运行的 `parallel` 在 `[1, 8]` 内。`MemoryStore` MUST 提供 `load` / `read` / `write` / `display` 与组件清单项；`memory` 工具与子会话 MUST 只经 `SessionComponents.memory` 读写记忆。`SkillCatalog` MUST 提供 `snapshot` / `get` / `scoped` 与组件清单项；模型目录消息、命令面、子会话以及**会话运行期**的 `skill` 工具 MUST 只经 `SessionComponents.skill` 发现技能与读取正文，MUST NOT 从 `session/start.payload.skills` 或装配期 `settings.skills` 折出模型目录。无会话上下文的直接派发（仅测试辅助，不是会话路径）MAY 回落到装配期快照。`get()` 返回 `None` 时，`skill` 工具与命令面 MUST 按未知技能失败，MUST NOT 读盘或开启轮次。子会话的 preset 技能层 MUST 由父 `SkillCatalog.scoped` 派生（近层同名胜出），父会话视图 MUST NOT 受影响；子会话的 `session/start.payload.skills` 与 `skills_incomplete` MUST 同取一次派生快照。空目录（`skill/none`）的 `scoped` 返回自身是合法空派生。`SubagentPolicy` MUST 提供 `info`、`allowed_presets()` 与 `async spawn(request, parent, *, parent_tool_call_id)`；`subagent` 工具 MUST 只经 `SessionComponents.subagent.spawn` 执行委派，MUST NOT 直接读深度/容量常量、持有 preset 表或自行创建子会话；无会话运行时的直接派发 MUST 在任何策略调用之前返回 `TOOL_IO_FAILED`。spawn 生命周期（深度、容量、preset、persona、技能层、子会话与子日志、等待与取消）的细节见 `subagent-delegation` 规格；策略 MUST 返回结构化结果，工具 MUST 把它映射为既有结果词（`OK` / `TOOL_ARGS_INVALID` / `DEPTH_EXCEEDED` / `ACTIVATION_LIMIT_REACHED` / `DENIED_BY_APPROVAL` / `DENIED_BY_FENCE` / `TOOL_IO_FAILED`），MUST NOT 新增结果词。子日志 MUST 仍经 `EventLog` 创建，父日志 MUST 仍只有一对 `tool/call` + `tool/result`。`CommandRunner` MUST 提供 `info`（`id` / `version` / `config_hash`）；会话运行期的 `bash` MUST 只经 `SessionComponents.runner` 取执行器，MUST NOT 在工具层直接调用 `default_command_runner()`；无会话上下文的直接派发（仅测试辅助）MAY 使用注入的 `runner` 或平台默认。子会话 MUST 继承父组合的 `runner`。`session/start.payload.components` MUST 记录本次会话的组件清单 `[{id, version, config_hash}]`，MUST NOT 写文件路径或密钥。组合只在会话开始时发生；运行中的会话 MUST 不受后续替换影响。

#### Scenario: 默认组合与现状一致

- **WHEN** 不指定任何覆盖、用 CLI 默认审批模式开会话
- **THEN** 组件清单按 `provider` / `approval` / `tool` / `context` / `compaction` / `failure` / `memory` / `skill` / `subagent` / `runner` 的顺序各一条，含 `tool/default`、`memory/file`、`skill/filesystem`、`subagent/inherit` 与平台对应的 `runner/posix` 或 `runner/win32`，且 `version` 与 `config_hash` 稳定；host 与子会话的 `approval` id 分别反映 `host` 门与 `unavailable` 门
- **AND** 除 `session/start.payload.components` 新增末项 `runner` 外，同一输入的模型请求、工具面、记忆注入、技能目录消息、停止理由与其余事件序列与改动前逐点一致；清单前 9 项不变、总数为 10

#### Scenario: 配置了 preset 时清单反映 subagent/presets

- **WHEN** 配置文件带 `[subagent]` 段并用默认审批模式开会话
- **THEN** 组件清单里 `subagent` 项是 `subagent/presets`，其 `config_hash` 由 default / allowed / 各 preset 的工具名 / persona / skill dirs 派生，同一配置两次开会话稳定
- **AND** 未配置 `[subagent]` 的会话该项是 `subagent/inherit`；两种情况末项都是 `runner/<platform>`

#### Scenario: 替换 ContextPolicy 改变装配

- **WHEN** 测试注入一个在装配后追加一条哨兵 user 消息的 `ContextPolicy`
- **THEN** `context/assembled` 记录的消息里出现该哨兵，下一次 `model/request` 的上下文与该记录一致
- **AND** `turn_loop.py` 不含该 fake 的分支

#### Scenario: 替换 CompactionPolicy 改变压缩

- **WHEN** 测试注入一个 `shadowed_range` 恒为 `None` 的 `CompactionPolicy`
- **THEN** 越线时不再写 `compaction/summary`，按现有语义走向 `CONTEXT_WINDOW_EXCEEDED`

#### Scenario: 替换 FailurePolicy 改变重试

- **WHEN** 测试注入一个把 provider 上下文超限判为非超限的 `FailurePolicy`
- **THEN** 不再触发请求级压缩重试，直接按 provider 失败收尾

#### Scenario: 替换 ToolPolicy 遮蔽工具面

- **WHEN** 测试注入一个 `specs` 与 `lookup` 都不含 `bash` 的 `ToolPolicy`
- **THEN** `session/start.payload.tools`、每次 `model/request.tools` 与 provider 收到的工具表都不含 `bash`
- **AND** fixture provider 仍声明一次 `bash` 调用时，该调用的 `tool/result.outcome` 为 `UNKNOWN_TOOL`

#### Scenario: 替换 ToolPolicy 改变并发调度

- **WHEN** 测试注入一个把只读工具判为 `exclusive`（或 `max_parallel` 为 1）的 `ToolPolicy`
- **THEN** 同一批两个只读调用的执行区间不重叠
- **AND** 默认策略下同一批只读调用仍可重叠

#### Scenario: 策略不能放宽内核并发边界

- **WHEN** 测试注入一个把 `write` 判为 `parallel`、`max_parallel` 为 99 的 `ToolPolicy`
- **THEN** 两个 `write` 仍串行执行，同时运行的只读调用仍不超过 8

#### Scenario: 替换 MemoryStore 改变注入

- **WHEN** 测试在组合期注入一个返回哨兵正文的 `MemoryStore`（不修改 `turn_loop.py`）
- **THEN** `memory/loaded.content` 是 `render_memory` 对该哨兵文档的渲染结果，模型上下文包含该正文
- **AND** `session/start.payload.components` 的 `memory` 项反映该 fake 的 `info`
- **AND** 默认 `FileMemoryStore` 的注入结果与改动前逐点一致

#### Scenario: 记忆写入与子会话都走组件存储

- **WHEN** 测试注入一个把写入记在进程内字典的 `MemoryStore`，经 `memory` 工具执行 `add`
- **THEN** 写入落在该 fake store，磁盘上的默认路径不变；子会话读写同一份组件存储

#### Scenario: 替换 SkillCatalog 改变目录、正文与命令面

- **WHEN** 测试在组合期注入一个 `snapshot()` 返回哨兵技能、`get()` 返回哨兵正文的 `SkillCatalog`（不修改 `turn_loop.py`）
- **THEN** 模型目录消息含该哨兵技能，`skill` 工具返回该哨兵正文，`/skills` 与 host 命令清单列出它
- **AND** `/skill <名>` 打印该哨兵正文，`/<技能名>` 展开成含该哨兵正文的 `user/message`
- **AND** `session/start.payload.components` 的 `skill` 项反映该 fake 的 `info`
- **AND** 默认 `FilesystemSkillCatalog` 的目录消息、正文与命令清单与改动前逐点一致

#### Scenario: 目录有名字但正文取不到

- **WHEN** `SkillCatalog.snapshot()` 列出技能 `x`，但 `get("x")` 返回 `None`
- **THEN** `skill` 工具返回 `TOOL_ARGS_INVALID`，`/skill x` 返回 `ok=false`，`/<x>` 打印读不出正文且不开轮

#### Scenario: 子会话 preset 层经 scoped 派生

- **WHEN** 父会话用默认 `FilesystemSkillCatalog`，子会话按 preset 的 `dirs` 派生一层
- **THEN** 子会话的目录消息与 `skill` 工具看到 preset 层的同名覆盖与层独有技能
- **AND** 父会话的目录消息与 `skill` 工具仍只看到全局层
- **AND** 子会话 `session/start.payload.skills` 与 `skills_incomplete` 反映同一份派生后的快照

#### Scenario: 替换 SubagentPolicy 改变 spawn 行为

- **WHEN** 测试在组合期注入一个 `spawn` 直接返回哨兵 `ok` 与哨兵文本、不创建子会话的 `SubagentPolicy`（不修改 `turn_loop.py` 与 `tools/subagent.py`）
- **THEN** `subagent` 工具的 `tool/result` 是 `OK` 且正文为该哨兵文本，父日志仍只有一对 tool 记录，磁盘上没有新的子会话日志
- **AND** `session/start.payload.components` 的 `subagent` 项反映该 fake 的 `info`

#### Scenario: 替换 SubagentPolicy 改变限额与 preset

- **WHEN** 测试注入一个 `spawn` 返回 `depth_exceeded`（或 `activation_limit`）的 `SubagentPolicy`，再注入一个用哨兵 preset 创建子会话的 fake
- **THEN** 前者让 `subagent` 的 `tool/result` 是 `DEPTH_EXCEEDED`（或 `ACTIVATION_LIMIT_REACHED`）且不建子日志；后者让子 `session/start.payload` 的 `preset`、`tools`、`preset_persona` 与技能快照都来自该 fake
- **AND** 工具的 `run` 与工具定义闭包不再读取 `MAX_DEPTH` / `MAX_ACTIVE_SUBAGENTS`，也不再持有 preset 表；常量仍留在 `session/delegation.py` 供策略默认值与测试使用

#### Scenario: 替换 CommandRunner 改变 bash 执行

- **WHEN** 测试在组合期注入一个记录调用、返回哨兵退出码与输出的 `CommandRunner`（带稳定 `info`），再用默认注入参数跑一次 `bash`（不修改 `turn_loop.py` / `tools/bash_tools.py` 的分支）
- **THEN** `bash` 的 `tool/result` 内容来自该 fake，`runner` 记录的入参是 `(command, 工作区根, timeout, sandbox, os_write_deny)`；`session/start.payload.components` 的 `runner` 项反映该 fake 的 `info`
- **AND** 默认组合下同一命令仍由平台 adapter 执行，输出 / 退出码与改动前逐点一致
- **AND** 有会话上下文时，即使 `bash_tool_definitions(runner=...)` 注入另一个 runner，也不会被采用（真实会话只认组件）

#### Scenario: 同一进程两套组件互不影响

- **WHEN** 同一进程先用 fake 组合开会话 A，再用默认组合开会话 B，然后让 A 再跑一轮
- **THEN** 两份 `session/start.payload.components` 不同
- **AND** A 的后续轮仍按 fake 的工具面、调度、技能目录、子代理策略与命令执行器执行，B 的所有轮都按默认

### Requirement: 会话层产生统一的 ephemeral chunk

系统 SHALL 提供 `StreamChunk`，类型为 `block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`，公共字段含 `step_id` 与 `block_index`。chunk SHALL 在步循环里由 provider 的正文、思考、工具参数三条 sink 统一产生；非流式入口（`chat --no-stream`、`run` 默认、`run --events jsonl` 不带 `--stream`、`serve` 默认、子会话及其它未安装 sink 的入口）MUST NOT 写进事件日志、MUST NOT 改变 `model/response` 的载荷或 `fold` / `replay` 的结果。流式入口（`chat --stream`、`run --stream` 含 `--events jsonl --stream`、`serve --stream`、`host`）SHALL 在同一个 `SessionStream` 上把每个 chunk 额外写成一条 `assistant/chunk` durable 记录（见 `event-log`）；chunk 的语义、块生命周期与 `payload()` 键集不因落盘而改变。溢出恢复只允许在本次 attempt 没有产生任何 chunk 时重试；已产生 chunk（含工具参数片段）后仍报溢出 SHALL 按失败收尾、MUST NOT 发起第二次 `generate`。

`block_index` SHALL 以步为作用域从 0 单调递增；正常收尾（成功、失败、取消）且日志可写时，每个 `block-start` SHALL 有配对的 `block-end`；chunk 追加失败或进程被硬杀时允许孤儿 `block-start`，客户端 MUST 以 `model/response` / `error/*` 校正。`block-start.kind` SHALL 是 `reasoning` / `text` / `tool-call` 之一；`tool-call-delta` 另带 wire 的 `tool_calls[].index`、`call_id`、`name` 与 `fragment`，`block_index` 与 wire `index` MUST NOT 混用。空正文/思考片段 MUST NOT 开块；空工具片段在块已存在时 SHALL 照发。

`assistant/chunk` 的 `payload` 键集 SHALL 按类型固定（与 P2 `model/chunk` 的 `data` 同形；`model/chunk` 帧在 P3 删除，仅作形状基准）：`block-start` 是 `{type, step_id, block_index, kind}`，`kind == "tool-call"` 时另带 `call_id` 与 `name`；`text-delta` / `reasoning-delta` 是 `{type, step_id, block_index, text}`；`tool-call-delta` 是 `{type, step_id, block_index, index, call_id, name, fragment}`；`block-end` 是 `{type, step_id, block_index}`。MUST NOT 出现该类型以外的空占位键；`legacy_index` MUST NOT 进 payload。

#### Scenario: 正文与思考各自成块

- **WHEN** provider 依次产生 reasoning 片段 `想` 与正文片段 `答`
- **THEN** chunk 序列是 `block-start(kind=reasoning)`、`reasoning-delta(想)`、`block-end`、`block-start(kind=text)`、`text-delta(答)`、`block-end`，`block_index` 依次递增

#### Scenario: 工具片段在正文之后

- **WHEN** provider 先产生正文片段，再产生 wire index 0 的工具参数片段
- **THEN** 先有关闭 text 块的 `block-end`，再有 `block-start(kind="tool-call", block_index=N, call_id=..., name=...)` 与随后 `tool-call-delta(index=0, ...)`；该步的 `assistant/chunk` 记录按同一序列出现

#### Scenario: 空片段不开块

- **WHEN** provider 只发送空的正文或思考片段
- **THEN** 没有对应的 `block-start`、`text-delta` / `reasoning-delta`，也没有兼容 `model/delta` / `reasoning/delta` 帧，日志里没有该 chunk；`model/response.streamed` 仍为 `false`

#### Scenario: 取消或失败也收块

- **WHEN** 一步在 provider 返回失败或用户取消时结束，且日志可写
- **THEN** 已经开过的块都收到 `block-end`（流式入口另有对应的 durable 记录）；没有为未到的内容补发 delta

#### Scenario: 产生 chunk 后不重试

- **WHEN** 一次 `provider.generate` 已经产生至少一个 chunk（正文、思考或工具参数），随后返回上下文溢出
- **THEN** 该步不再发起第二次 `generate`，按失败收尾；日志里没有两次 attempt 混进同一个块

#### Scenario: 写失败允许孤儿块

- **WHEN** chunk 追加在某个 `block-start` 之后失败，或进程被硬杀
- **THEN** 允许该块没有 durable `block-end`；客户端以 `model/response` / `error/*` 校正，不把孤儿块当成功

#### Scenario: 非流式入口的日志逐点不变

- **WHEN** `chat --no-stream`、`run` 默认或 `serve` 默认跑完一步
- **THEN** 日志里没有任何 `assistant/chunk` 记录，事件类型与载荷与加本能力之前逐点相同

### Requirement: 四个入口消费同一条流

`chat --stream`、`run --stream`、`serve --stream` 与 `host` SHALL 消费同一个 `SessionStream`；入口 MUST NOT 各自安装 `on_delta` / `on_reasoning` / `on_tool_delta`。`chat --stream` 与 `run --stream` SHALL 共用同一套终端渲染器与 tool observer：正文写 stdout，思考与工具行写 stderr，`run --stream` MUST 出现与 `chat --stream` 同形的 `[tool]` 行。流式入口 SHALL 用同一套 durable sink 把 chunk 写进日志；host 与 `serve --stream` SHALL 共用同一套 SSE 帧编码与冲刷顺序。

`chat --no-stream`、`run` 不带 `--stream`、`serve` 不带 `--stream`、以及 `run --events jsonl`（不带 `--stream`）的 stdout MUST 与加本能力之前逐点相同；`run --events jsonl --stream` 的 stdout 仍只出 durable 日志（现在包含 `assistant/chunk`）。`chat --no-stream` MUST 保持 `model/response.streamed == false` 且日志里没有 chunk。

#### Scenario: run 与 chat 的工具行一致

- **WHEN** 同一份带工具调用片段的 fixture 分别跑 `run --stream` 与 `chat --stream`
- **THEN** 两者的 stderr 都出现 `[tool]` 参数行与结果行，内容与顺序一致；stdout 正文一致

#### Scenario: 默认入口不变

- **WHEN** `chat` 带 `--no-stream`、`run` 不带 `--stream`、`serve` 不带 `--stream`
- **THEN** 日志、stdout 与帧序列与加本能力之前逐点相同，没有 `assistant/chunk` 记录，`model/response.streamed` 仍为 `false`

#### Scenario: 工具片段不污染流式事实

- **WHEN** 一步只收到工具参数片段
- **THEN** `model/response.streamed` 仍为 `false`、`first_token_ms` 仍为 `null`；工具片段不算正文或思考增量

#### Scenario: 工具 call_id 晚到

- **WHEN** 某工具 index 的首个片段没有 `call_id`，后续片段才带上
- **THEN** `block-start` 与首个 `tool-call-delta` 的 `call_id` 是空串，后续 delta 带累积值；块仍按 `(step_id, block_index)` 可关联，`tool/call` 到达后按 `tool_call_id` 覆盖

#### Scenario: 丢帧不影响 durable

- **WHEN** chunk 队列满且订阅者很慢
- **THEN** 服务端丢最旧的 chunk 队列项、队列不超过上限且不抛错；已写的 `assistant/chunk` 记录、durable 日志、`tool/call`、`model/response` 与后续 chunk 不受影响

### Requirement: host 与 serve 的 ephemeral chunk 帧

（需求标题是历史名；P3 起 chunk 是 durable 记录，语义以本段为准。）host 与 `serve --stream` SHALL 把流式 chunk 作为 durable `assistant/chunk` 帧输出：`event` 是 `assistant/chunk`、`id` 是该记录的 `seq`、`data` 是整行记录的 JSON，参与 `?from=` / `Last-Event-ID` 游标。写一条 durable 记录之前 SHALL 先写掉已排队的兼容 delta 帧，保证正文/思考增量出现在最终 `model/response` 之前。`serve --stream` 在会话收尾时 SHALL 先发 `stream/end`（`reason=session_ended`）再结束响应。

host SHALL 继续发既有的 `model/delta` / `reasoning/delta` 兼容帧，并由 chunk 派生：`model/delta` 的 `data` 是 `{step_id, index, text}`，`reasoning/delta` 是 `{step_id, index, text, kind:"reasoning"}`（`kind` 是既有字段）。这些兼容帧 MUST NOT 带 `id`、MUST NOT 落日志、MUST NOT 在重连时重放。P3 起 MUST NOT 再发 `model/chunk` 帧。`/health` 的 `features` SHALL 仍为 `["delta", "chunks"]`，但 `chunks` 的含义是「日志有 `assistant/chunk`、可按 `seq` 回放」。`serve` 不带 `--stream` 时 MUST NOT 发 `model/delta` / `reasoning/delta`，也 MUST NOT 有 `assistant/chunk` 记录；既有的 `stream/end(reason=error, code=LOG_UNREADABLE)` 终止帧不变。

#### Scenario: host 在 tool/call 之前回放工具片段

- **WHEN** 同一 fixture 产生工具参数片段并最终落盘 `tool/call`
- **THEN** SSE 在 `tool/call` 之前出现 `assistant/chunk`（`tool-call-delta`），`data` 的键集与值逐项等于 provider 片段；该帧带 `id`

#### Scenario: serve --stream 与 host 帧序列相等

- **WHEN** 同一 fixture 分别跑 `serve --stream` 与 host，并从会话开头读到收尾
- **THEN** 两边的 durable 帧（含 `assistant/chunk`）与兼容 delta 帧按 event 名与 data 逐项相等，直到 `stream/end`；比较使用既有归一化投影（排除 `session/start`、`user/message`、`context/assembled`、`model/request.tools` 与 `seq` / `ts` / `session_id`，归一化 `first_token_ms`）

#### Scenario: 兼容帧仍在且无 id

- **WHEN** 客户端只认 `model/delta` / `reasoning/delta`
- **THEN** 这些帧仍按原载荷出现（`reasoning/delta` 带 `kind:"reasoning"`），且都没有 `id`；只认 chunk 的客户端可忽略它们

#### Scenario: 第二个客户端不重头编号

- **WHEN** 第一个客户端已收到若干 `model/delta` 后，第二个客户端中途连接
- **THEN** 第二个客户端后续看到的是会话级 `index`（如 5、6），不是从 0 重来

#### Scenario: chunk 走游标

- **WHEN** 客户端收到 `assistant/chunk` 后带 `Last-Event-ID: n` 重连
- **THEN** 重连补发 `seq > n` 的记录，包括断开期间的 `assistant/chunk`，且每条恰好一次；兼容 delta 帧不重放

#### Scenario: 不再发 model/chunk

- **WHEN** 一次 host 或 `serve --stream` 会话产生增量
- **THEN** 事件流里没有 `event: model/chunk`；chunk 只以 `assistant/chunk` 的 durable 帧出现

### Requirement: 入口对齐

同一份 fixture 下，四个流式入口 SHALL 产生相同的日志事件类型与载荷；比较时 SHALL 逐条比 `(type, payload)`，不比较信封 `seq` / `ts` / `session_id`，并 SHALL 排除入口派生差异：整条 `session/start`（`entry` / `prompt` / `capabilities` / `components` / `tools` 天然不同）、`user/message`（host 由人发消息、run/serve 的 prompt 在 `session/start` 里）、`context/assembled` 的系统提示与 `header_fingerprint`、`model/request.tools`（host 多挂 `present` / `ask_user` 两个宿主工具）；并把 `model/response.first_token_ms` 归一化（它是每 run 的单调时钟值）。除这些入口派生项外，durable 事件（含 `assistant/chunk`）SHALL 逐项相同。`run --events jsonl --stream` 的记录 SHALL 与 host 的 durable 帧逐字段相等（同样归一化上述项）。`serve --stream` 与 host 的帧序列 SHALL 相等（允许 host 的 `snapshot` / `session/projection` 仅在对应请求下出现）。非流式入口不在「四入口对齐」的范围内：它们没有 chunk，其余事件仍与同一 fixture 的流式日志排除 chunk 后一致。

#### Scenario: 四个流式入口的日志一致

- **WHEN** 同一 fixture 分别经 `run --stream --events jsonl`、`chat --stream`、`serve --stream`、`host` 跑完同样的一轮
- **THEN** 四份日志的事件类型与载荷排除上述入口派生项后逐点相同，且 `assistant/chunk` 序列逐项相同

#### Scenario: 非流式日志没有 chunk

- **WHEN** 同一 fixture 经 `chat --no-stream` 或 `run` 默认跑完
- **THEN** 日志里没有 `assistant/chunk`，其余事件与同 fixture 的流式日志排除 chunk 后逐点相同

### Requirement: 会话内模型选择与每轮重建

会话 SHALL 维护一个当前模型选择，由 `provider`、`model`、`base_url`、`api_key_env`、`window`、`reserve` 组成（`provider=mock` 时另含 `fixture`）。宿主 MAY 在轮与轮之间替换该选择；替换 MUST 在**下一轮**的第一个 `step/start` 之前生效，MUST NOT 影响正在进行的轮，MUST NOT 重建 `SessionComponents`（工具面、记忆、技能、上下文/压缩/失败策略、审批门都不变）。每一轮开始时系统 SHALL 用该轮生效的选择提供 `Provider`，并把 `window` / `reserve` 作为该轮的设置；压缩触发线与压力预算 MUST 按该轮的值计算。

选择 MUST NOT 表达为新 durable 事件类型；每次模型调用实际使用的选择 MUST 记录在同一条 `model/request` 的 payload 里（见 `event-log`「model/request 记录本次请求的选择」）。`session/start.payload.model` / `base_url` / `api_key_env` / `window` / `reserve` 与 `session/start.payload.components.provider` 是**创建时快照**，MUST NOT 因后续替换改写。

替换失败（未知 provider、非 mock 缺 `model` / `base_url` / `api_key_env`、密钥环境变量未设置或为空、mock 缺 `fixture`）MUST 是 `MODEL_UNAVAILABLE` 结果；非法窗口（非正整数或 `window <= reserve`）MUST 是 `INVALID_ARGUMENT`。两种失败都 MUST 保持替换前的选择，MUST NOT 回落到任何默认模型，MUST NOT 自动重试，MUST NOT 留下待生效状态。

本 Requirement 是「会话级组件组合与清单」中「组合只在会话开始时发生；运行中的会话 MUST NOT 受后续替换影响」的**第一条例外**：替换只换 `Provider` 实例与该轮的 `window` / `reserve`，MUST NOT 重新组合 `SessionComponents` 的任何一项。第二条例外是「会话内权限切换与每轮重建」，它只换该轮的 `sandbox` / `approval`；两条例外各自独立，同时待生效时都在同一轮边界装上。

跨重启恢复时，系统 SHALL 采用日志中**最后一条带 `provider` 的 `model/request`** 的选择字段重建 provider 与窗口；`provider=mock` 时 SHALL 取该记录的 `fixture`。没有这样的记录时 SHALL 回落 `session/start.payload` 的端点与窗口，mock 的 `fixture` 回落宿主启动值（与改动前一致）。恢复 MUST NOT 因旧日志缺选择字段而失败。

#### Scenario: 下一轮生效

- **WHEN** 空闲会话接受一次选择替换，随后收到一条新消息
- **THEN** 下一轮的第一条 `model/request` 带新选择，模型回答来自新 provider；替换前已落盘的记录逐字节不变

#### Scenario: 运行中的轮不被打断

- **WHEN** 会话正在跑一轮时接受替换
- **THEN** 该轮后续所有 `model/request` 仍带旧选择、`turn/end` 正常落盘；再下一条消息的那一轮带新选择

#### Scenario: 替换本身不落记录

- **WHEN** 接受一次替换后不再发送任何消息
- **THEN** 日志 `last_seq` 与替换前相同，事件词表没有新增类型

#### Scenario: 失败不改状态

- **WHEN** 替换请求指向未知 provider，或密钥环境变量未设置
- **THEN** 结果是 `MODEL_UNAVAILABLE`；随后一条消息的 `model/request` 仍带替换前的选择

#### Scenario: 窗口随选择

- **WHEN** 替换把 `window` 从 128000 改成 8000
- **THEN** 下一轮的 `model/request.window` 是 8000；装配后预算读数超过新压力预算时先按新触发线压缩，压不动则以 `CONTEXT_WINDOW_EXCEEDED` 收尾且不调模型

#### Scenario: 跨重启恢复最后一次

- **WHEN** 会话切到 B 跑完一轮后宿主重启，客户端 resume 并发送消息
- **THEN** 新 `model/request` 的选择与 B 相同，而不是 `session/start` 的创建值

#### Scenario: 组件不重建

- **WHEN** 一次会话内替换后继续跑
- **THEN** `session/start.payload.components` 与创建时逐项相同，工具面与审批门行为不变

### Requirement: 会话内权限切换与每轮重建

会话 SHALL 维护当前的围栏两条轴 `sandbox` 与 `approval`。宿主 MAY 在轮与轮之间替换它们；替换 MUST 在**下一轮**的第一个 `step/start` 之前生效，MUST NOT 影响正在进行的轮，MUST NOT 重建 `SessionComponents`（工具面、记忆、技能、上下文/压缩/失败策略与审批门组件都不变）。每一轮开始时的围栏判定、子代理权限宽度与 `bash` 的沙箱参数 MUST 只按该轮生效的两条轴计算。

替换 MUST NOT 表达为新 durable 事件类型；每轮实际生效的两条轴 MUST 记录在同一条 `turn/start` 的 payload 里（见 `event-log`「turn/start 记录当轮权限」）。`session/start.payload.sandbox` / `approval` 与 `session/start.payload.components.approval` 是**创建时快照**，MUST NOT 因后续替换改写。

替换失败（取值不在词表、缺键、宿主未开对应的启动开关）MUST 不改动当前两条轴，MUST NOT 留下待生效状态，MUST NOT 回落或重试。连续两次替换时 SHALL 后者胜，不排队、不报错。

本 Requirement 是「会话级组件组合与清单」中「组合只在会话开始时发生；运行中的会话 MUST NOT 受后续替换影响」的第二条例外（第一条是会话内模型选择）：替换只换该轮的两条轴，MUST NOT 重新组合任何组件；审批门组件不变，`approval` 轴的值只决定它是否提问。

跨重启恢复时，系统 SHALL 采用日志中**最后一条带 `approval` 的 `turn/start`** 的 `sandbox` / `approval` 重建；没有这样的记录时 SHALL 回落 `session/start.payload`。恢复 MUST NOT 因旧日志缺这两个字段而失败。

#### Scenario: 下一轮生效

- **WHEN** 空闲会话接受一次权限替换为 `read-only` + `ask`，随后收到一条会写文件的消息
- **THEN** 该轮 `turn/start.sandbox` 是 `"read-only"`，`write` 被判为围栏拒绝；替换前已落盘的记录逐字节不变

#### Scenario: 运行中的轮不被打断

- **WHEN** 会话正在跑一轮时接受权限替换
- **THEN** 该轮后续的工具调用仍按旧两条轴判定、`turn/end` 正常落盘；再下一条消息的那一轮按新两条轴

#### Scenario: 自动审批不再产生审批事件

- **WHEN** 会话从 `ask` 切到 `auto`，下一轮的 `write` 会改动文件
- **THEN** 该 `write` 的 `tool/result` 是 `OK`，该轮没有 `approval/request` / `approval/response`

#### Scenario: 从自动切回询问

- **WHEN** 会话从 `auto` 切回 `ask`，下一轮的 `write` 会改动文件
- **THEN** 该轮出现 `approval/request`，等待入口应答；未应答时按既有超时路径收尾

#### Scenario: 替换本身不落记录

- **WHEN** 接受一次权限替换后不再发送任何消息
- **THEN** 日志 `last_seq` 与替换前相同，事件词表没有新增类型

#### Scenario: 失败不改状态

- **WHEN** 替换请求给出词表外取值，或宿主未开 `--allow-auto-approval` 而请求 `auto`
- **THEN** 随后一条消息的 `turn/start` 仍带替换前的两条轴

#### Scenario: 跨重启恢复最后一次

- **WHEN** 会话切到 `read-only` 跑完一轮后宿主重启，客户端 resume 并发送消息
- **THEN** 新 `turn/start` 的 `sandbox` 是 `"read-only"`，不是 `session/start` 的创建值

#### Scenario: 组件不重建

- **WHEN** 一次会话内权限替换后继续跑
- **THEN** `session/start.payload.components` 与创建时逐项相同；审批门仍是同一个宿主门组件

### Requirement: 委派在 spawn 时登记运行中的子会话

会话的委派账本 SHALL 提供两个宿主回调：`on_child_spawned` MUST 在 `asyncio.create_task` 之前调用一次（此刻子日志可能还没有任何记录），`on_child_finished` MUST 在子会话收尾之后调用一次（含被取消的子会话）。回调 MUST NOT 改变 spawn 的结果：回调抛出的异常 SHALL 被吞掉，`subagent` 的结果词、子日志与父会话的轮都不受影响；根会话的账本默认两个回调都是 `None`，不产生任何登记。`active` 的加减语义不变（spawn 前加一、收尾后减一），两个回调 MUST NOT 改变额度判定。

#### Scenario: 先登记再开跑

- **WHEN** 父会话的一轮里 `subagent` spawn 一个子会话
- **THEN** `on_child_spawned` 在子会话任务创建之前被调用恰一次，宿主的会话列表此刻就能看到 `status=running` 的子会话

#### Scenario: 收尾回调在结束后

- **WHEN** 子会话跑完或被取消
- **THEN** `on_child_finished` 被调用恰一次，且此刻子日志已有收尾记录

#### Scenario: 回调异常不拖垮父轮

- **WHEN** `on_child_spawned` 或 `on_child_finished` 抛异常
- **THEN** `subagent` 仍按子会话的真实结果返回结果词，父轮不因此失败，父日志仍有一对 tool 记录

