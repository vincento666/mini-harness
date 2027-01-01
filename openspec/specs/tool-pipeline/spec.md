# tool-pipeline Specification

## Purpose

工具执行的可观察契约：六段派发、平台命令 runner、并发类别与 barrier、read 窗口、bash/搜索预算与 spill、批内日志前缀复用。
## Requirements
### Requirement: 工具派发走六段管线

系统 SHALL 按 `pre-execute → guard → execute → post-execute → finalizeContent → tools/result` 六个阶段执行一次工具调用；每个阶段 SHALL 只产出「继续 / 结果」两种出口，失败也是结果，MUST NOT 抛出未捕获异常打断步。`guard` SHALL 复用现有围栏与 approval 语义；`finalizeContent` 是 `bash` 的 16 KiB/尾部/spill 收尾点，`read`/`grep`/`glob` 的窗口与条数上限在各自工具内生效。

#### Scenario: 六段顺序可观察

- **WHEN** 一次成功的 `read` 调用经过派发
- **THEN** 派发按 `pre-execute → guard → execute → post-execute → finalizeContent` 的顺序执行，最终只写一条 `tool/result`

#### Scenario: execute 失败不进 post-execute

- **WHEN** 工具执行段返回 `TOOL_IO_FAILED`
- **THEN** 结果带上该 outcome，后续阶段不执行，该步继续

### Requirement: CommandRunner 是 injectable 的缝

系统 SHALL 通过一个 `CommandRunner` 缝执行外部命令；至少提供 win32 与 posix 两个 adapter。`CommandRunner` MUST 提供 `info`（`id` / `version` / `config_hash`），并 SHALL 作为会话组件 `SessionComponents.runner` 在会话开始时组合一次。会话运行期的 `bash` MUST 只经 `SessionComponents.runner` 取执行器，MUST NOT 在工具层直接调用 `default_command_runner()`；子会话 MUST 继承父组合的 `runner`。无会话上下文的直接派发（仅测试辅助）MAY 使用注入的 `runner` 或按平台默认。命令执行器不可用时 SHALL 产出 `FenceCode.SANDBOX_UNAVAILABLE`，CLI 以退出码 3 结束，且 MUST NOT 回退到未受限的 runner。

#### Scenario: runner 不可用

- **WHEN** 注入一个构造即失败的 `CommandRunner` 并执行一次 `bash`
- **THEN** `error/fence` 的 `code` 为 `SANDBOX_UNAVAILABLE`，退出码为 3，命令没有真正执行

#### Scenario: 平台 adapter 选择

- **WHEN** 在 win32 上运行一次 `bash`
- **THEN** 使用的是 win32 adapter；在 posix 上使用 posix adapter
- **AND** 组件清单里的 `runner` id 分别为 `runner/win32` 或 `runner/posix`

#### Scenario: 运行期经组件取执行器

- **WHEN** 会话组合里注入一个记录调用、返回哨兵结果的 `CommandRunner`
- **THEN** `bash` 由它执行，`tool/result` 来自它的返回值
- **AND** 有会话上下文时，工具定义闭包里注入的另一个 `runner` 不被采用；`default_command_runner()` 不会被执行

### Requirement: 工具并发类别与 barrier

`ToolDefinition` SHALL 声明 `ConcurrencyClass`：`parallel`（只读/无副作用）或 `exclusive`（会改动/需独占）。同一时刻在跑的 `parallel` SHALL ≤ 8；`exclusive` SHALL ≤ 1，并且是 barrier：它之前声明的调用先完成，之后声明的调用等它完成。`tool/call` SHALL 按声明顺序落盘，`tool/result` SHALL 按完成顺序落盘。

`subagent` SHALL 是 `parallel` 类别：同一批声明的多个子代理 SHALL 并发执行，父会话只收它们各自的最终结果。额度耗尽（`ACTIVATION_LIMIT_REACHED`）与深度超限（`DEPTH_EXCEEDED`）SHALL 是 `tool/result` 的结果词，MUST NOT 抛出异常打断父步。

#### Scenario: 并行只读批次真并发

- **WHEN** 同一批声明 4 个 `parallel` 调用，每个阻塞 0.1 s
- **THEN** 批次 wall-clock 明显小于串行 0.4 s，且同时最多 8 个在跑

#### Scenario: 改动调用是 barrier

- **WHEN** 同一批是 `read → write → read`
- **THEN** 第一个 `read` 在 `write` 开始前完成，第三个 `read` 在 `write` 完成后开始

#### Scenario: 结果按完成顺序

- **WHEN** 两个 `parallel` 调用完成顺序与声明顺序相反
- **THEN** 两条 `tool/result` 按完成顺序落盘，`tool/call` 仍按声明顺序

#### Scenario: 同批两个子代理并发

- **WHEN** 同一批声明两个 `subagent`，两个子任务的模型步各阻塞一段
- **THEN** 两段阻塞重叠，父日志有两条 `tool/result`，按完成顺序落盘

#### Scenario: 额度用尽仍是结果

- **WHEN** 父会话的活跃子代理已经到了 `maxActiveSubagents`
- **THEN** 该次调用的结果是 `ACTIVATION_LIMIT_REACHED`，父步继续

### Requirement: read 是 capped window，不落 spill

`read` SHALL 同时受 `readLimit`（默认 2000 行）、`readMaxBytes`（默认 51200 字节）与 `readMaxLineLength`（默认 2000 字符/行）约束，先到者生效。超出时 SHALL 返回截断窗口、固定 capped footer 与 `offset=<next>` 续读提示；单行超长 SHALL 带 `... (line truncated to <max> chars)` mark。`read` MUST NOT 写 spill 文件；完整内容通过继续 `read` 同一路径获得，但被 `readMaxLineLength` 截断的单行剩余部分不可恢复。

#### Scenario: 超长单行只截该行

- **WHEN** `read` 一个包含超长单行的文件
- **THEN** 该行截到 2000 字符并带 mark，窗口仍可按 `offset` 继续读

#### Scenario: 字节上限结束窗口

- **WHEN** 所选行合计超过 51200 字节
- **THEN** 结果以 capped footer 结束并给出下一个 `offset`；没有 spill 路径

#### Scenario: 行数上限照旧

- **WHEN** `read` 不带 `limit` 读取超过 2000 行
- **THEN** 只返回前 2000 行与 `offset=2001` 的续读提示

### Requirement: bash 与搜索工具超限落 spill

`bash` 的输出上限 SHALL 保持 16 KiB，超限时 SHALL 保留可见尾部并写完整输出到工作区内 spill，结果带 `[output truncated; full output: <path>]`。`grep` SHALL 受 `grepMaxMatches=250`、`grepMaxLineBytes=2000` 与 `rawOutputMaxBytes=20000000` 约束；`glob` SHALL 受 `globMaxResults=100` 约束。超出 inline 上限时 SHALL 留 marker，完整结果 MAY 落 spill。spill 路径解析后 MUST 仍在工作区根内；M10 不做 GC。

#### Scenario: bash 保留尾部并 spill

- **WHEN** `bash` 输出超过 16 KiB
- **THEN** 结果保留尾部、带 `[output truncated; full output: <path>]`，完整输出可从 spill 读回

#### Scenario: grep 超限

- **WHEN** `grep` 命中超过 250 条
- **THEN** inline 只保留上限内的匹配并带 marker；超过 `grepMaxLineBytes` 的单行被截断

#### Scenario: glob 超限

- **WHEN** `glob` 命中超过 100 条
- **THEN** inline 只保留上限内的路径并带 marker

#### Scenario: spill 不越界

- **WHEN** 一次工具结果需要 spill
- **THEN** spill 路径解析后仍在工作区根内

### Requirement: read 与 edit 共用截断窗口

`read` 的行/字节/单行上限生效后，`edit` 的「写前必读」与 CAS 判定 SHALL 使用与 `read` 相同的截断窗口；否则合法编辑 MUST NOT 被误报 `STALE_EDIT`。

#### Scenario: 截断窗口内编辑不误报

- **WHEN** 模型先 `read` 一个超长文件（被行/字节/单行上限截断），再在窗口内做 `edit`
- **THEN** 编辑被接受，不出现 `STALE_EDIT`

### Requirement: 一批调用共享一次日志前缀

同一批工具调用 SHALL 只读取一次日志前缀，并把同一份「已读过」判定传给批内每个调用；MUST NOT 让每个工具各自 `read_events`。

#### Scenario: 批内只读一次前缀

- **WHEN** 同一批有 4 个工具调用
- **THEN** 日志前缀只读取一次，四个调用都使用同一份前缀

### Requirement: 单条工具结果的剪枝与 spill 读回

系统 SHALL 在工具结果写进日志之前，对**非 bash** 的纯文本结果做有界剪枝：文本按 Unicode 码点计数，超过 8192 码点时 SHALL 保留头 4096 码点、固定标记 `\n\n[... tool result middle pruned ...]\n\n` 与尾 1024 码点，MUST NOT 超过阈值。`头 + 标记 + 尾` 之和 SHALL 不大于阈值，因此同一结果第二次处理 MUST NOT 再被改写。

被剪枝的全文 SHALL 写进 `<workspace>/.mini-harness/spill/<tool>-<digest16>.txt`，结果文本 SHALL 只给**相对路径**与一句取回指引（用 `read` 带 offset/limit，或用 `grep` 搜该路径），MUST NOT 写绝对路径。路径越出工作区 SHALL 拒绝写入。`tool/result` 的 payload SHALL 附带 `pruned: {chars, digest, spill}`，其中 `digest` 是剪前全文的 sha256，使日志不存全文也能核对 spill 文件与原文一致。

spill 写入失败时 SHALL 保留内联结果（MUST NOT 把成功调用变成失败），并 SHALL 在 `pruned` 里记 `spill: null` 与 `error` 说明原因。

bash 的结果 MUST NOT 走这条剪枝，它保留现有的「尾部 + spill」策略。`read` 的结果 MUST NOT 走这条剪枝：它有自己的 capped window + `offset` 续读约定，剪枝会造成 read → spill → read 循环。`read` 的结果 MUST NOT 走这条剪枝：它有自己的 capped window + `offset` 续读约定，剪枝会造成 read → spill → read 循环。

#### Scenario: 超大结果被剪短且给出去向

- **WHEN** 一个非 bash 工具返回 20000 码点的纯文本
- **THEN** 日志里的结果不超过 8192 码点，含标记与相对路径；spill 文件里是全文

#### Scenario: 剪枝留下可核对的凭据

- **WHEN** 一个结果被剪枝
- **THEN** `tool/result` 的 payload 里有 `pruned.chars`、`pruned.digest`、`pruned.spill`，且 `digest` 与 spill 文件内容的 sha256 相等

#### Scenario: 未超阈值不动

- **WHEN** 结果只有 100 码点
- **THEN** 结果与原文逐字节相等，且没有 spill 文件

#### Scenario: 剪枝是幂等的

- **WHEN** 对同一份已经被剪过的结果再跑一次剪枝
- **THEN** 结果不再变化

#### Scenario: read 不受影响

- **WHEN** `read` 返回一个很大的窗口
- **THEN** 结果仍是 read 自己的 capped window + 续读提示，没有剪枝标记与 spill

#### Scenario: read 不受影响

- **WHEN** `read` 返回一个很大的窗口
- **THEN** 结果仍是 read 自己的 capped window + 续读提示，没有剪枝标记与 spill

#### Scenario: bash 不受影响

- **WHEN** bash 返回超过 16 KiB 的输出
- **THEN** 仍是尾部保留 + 现有 spill 标记，头尾剪枝不触发

#### Scenario: spill 写失败保留内联

- **WHEN** spill 目录不可写
- **THEN** 结果仍是完整内联文本，payload 的 `pruned.error` 非空、`pruned.spill` 为 null，调用不被判为失败

### Requirement: 剪枝结果与回放

剪枝 SHALL 发生在写日志之前：日志里的 `tool/result.content` 就是当时模型看到的内容，`replay` MUST NOT 依赖 spill 文件，也 MUST NOT 重新剪枝。

#### Scenario: 回放不读 spill

- **WHEN** 删掉 spill 目录后对同一日志执行 `minihns replay`
- **THEN** 仍逐点相等

### Requirement: 工具面按宿主能力装配

系统 SHALL 在会话装配时按入口（`run` / `chat` / `serve` / `host` / `subagent`）决定宿主能力集合：
`chat` 与 `host` 声明 `present` 与 `ask_user`，`run` / `serve` / `subagent` 不声明任何宿主能力。
依赖未声明能力的工具 MUST NOT 出现在 `ToolRegistry.specs()` 发给 provider 的声明里，也 MUST NOT
出现在 `session/start.payload.tools` 里。能力的来源是入口，MUST NOT 由模型或 provider 决定。
审批门与审批默认值不属于宿主能力，本 Requirement MUST NOT 改变它们。

#### Scenario: headless 会话不暴露宿主工具

- **WHEN** 以 `run` 或 `serve` 方式启动会话
- **THEN** 发给 provider 的工具声明里没有 `present` 与 `ask_user`，`session/start.payload.tools`
  也没有它们

#### Scenario: 子会话不继承父的壳能力

- **WHEN** 一个 `host` 或 `chat` 会话派出子代理
- **THEN** 子会话的 `session/start.payload.tools` 没有 `present` 与 `ask_user`

#### Scenario: host 与 chat 会话暴露宿主工具

- **WHEN** `host` 或 `chat` 会话声明了 `present` 与 `ask_user`
- **THEN** 两个工具出现在工具声明里，调用行为与改动前一致

#### Scenario: 被裁掉的工具调用得到既有结果词

- **WHEN** 模型调用一个因宿主能力缺失而未注册的工具
- **THEN** 该调用得到 `UNKNOWN_TOOL`，MUST NOT 新增 `TOOL_UNAVAILABLE`

#### Scenario: 能力声明可审计

- **WHEN** 会话启动并写出 `session/start`
- **THEN** `payload.capabilities` 是本次声明的能力集合（没有能力时是空数组），
  `replay` 只读日志，不依赖当前宿主

#### Scenario: 白名单与能力裁剪同时存在

- **WHEN** 配置白名单写了 `present`，但会话以 `run` 入口启动
- **THEN** 装配不因白名单报错，最终工具表按能力裁剪掉 `present`

### Requirement: 日志写入前策略（ToolDefinition.log_policy）

`ToolDefinition` SHALL 接受可选的 `log_policy`（日志写入前策略：入参侧 / 结果侧 / 流式片段侧）。
内核 SHALL 在写 durable 日志之前调用该策略一次：`tool/call` 与 `approval/request` 的 `arguments`、
`model/response` 的 `blocks` 与 `tool_calls[*].arguments`、`model/attempt.partial_blocks`、
`tool/result.content`，以及流式 `assistant/chunk` 的 `tool-call-delta.fragment`。
`log_policy` 是内核侧字段：MUST NOT 进入 `ToolRegistry.specs()`（provider 窄契约）或 `session/start.payload`。

缺省 SHALL 按 `mutates` 推导、分侧面：未声明 `log_policy` 且 `mutates=True` 的工具，入参侧
SHALL 整体擦除（空 dict，fail-closed，安全侧失败）、结果侧 SHALL 原样；`mutates=False` 的工具 SHALL 两侧原样。
内置写工具（`bash`、`write`、`edit`、`memory`、`memory_write_topic`）SHALL 显式声明原样（PASSTHROUGH）。
任何外部模块「只读却带正文」的工具（如 `schedule_confirm_write_plan`）SHALL 显式声明自己的策略。

#### Scenario: 未声明的写工具 fail-closed

- **WHEN** 一个 `mutates=True` 且未声明 `log_policy` 的工具被调用
- **THEN** `tool/call.arguments` 为空 dict，`tool/result.content` 原样

#### Scenario: 内置写工具原样落日志

- **WHEN** `bash` / `write` / `edit` / `memory` / `memory_write_topic` 被调用
- **THEN** `tool/call.arguments` 与 `tool/result.content` 原样，CLI 既有输出不变

#### Scenario: 声明了策略的工具入参与结果按策略收

- **WHEN** `schedule_confirm_write_plan` 携带 `rows`（排班正文）被调用
- **THEN** `tool/call.arguments` 只留 `rows_count` 与每行 `rowId` / `op` / `targetId`，排班正文不进任何 durable 事件

#### Scenario: 流式片段也过策略

- **WHEN** 流式入口下 provider 的 `tool_deltas` 携带非原样档工具的参数字段
- **THEN** durable `assistant/chunk` 的 `tool-call-delta.fragment` 为空串（块边界照发），不落正文

#### Scenario: 策略不进 provider 窄契约

- **WHEN** 工具声明了 `log_policy`
- **THEN** `ToolRegistry.specs()` 的 `ToolSpec` 仍只有 name / description / parameters
