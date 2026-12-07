# chat-tool-events Specification

## Purpose
定义 chat 在 stderr 显示工具调用/结果事件行，以及 observer 只收新事件的约束。
## Requirements
### Requirement: chat 在 stderr 显示工具事件行

`minihns chat` SHALL 在 stderr 按发生顺序显示新增的 `tool/call`、`tool/result`、`tool/cancelled`：

- `tool/call`：`[tool] <name> <arguments JSON>`；
- `tool/result`：`[tool] <name> -> <outcome>`，可带一行内容预览；
- `tool/cancelled`：`[tool] <name> cancelled`。

`--stream` 且装了工具参数 sink 时，`tool/call` 行 SHALL 允许在 `tool/call` 落盘之前由参数增量在 stderr 拼成：**该 index 的第一段回调带非空 `call_id`** 时记下这个调用的 id 锚；此后**第一段非空 `arguments` 片段**到达时，写一次 `[tool] <name> ` 头（`name` 为空时写 `?`），后续 `arguments` 片段原样追加；同一行 MUST NOT 被 strip、排序、补空格或重新序列化。第一段回调没有非空 `call_id` 的调用 MUST NOT 开行，后续拿到 id 也 MUST NOT 补开（否则显示缺前缀的 JSON）。只有空片段的调用 MUST NOT 开行，落盘时打含 `{}` 的规范行。片段内的真实换行 MUST 原样保留；这里的「行」指从 `[tool]` 头到收行之间的字节块。

该调用落盘为 `tool/call` 时，系统 SHALL 按 `tool_call_id` 认领已开的行：认领成功时 MUST 确保该行以换行结束、MUST NOT 再打印一遍完整的 `[tool] <name> <arguments JSON>`。若该行已因新调用、正文/思考到达或轮末收过行，MUST NOT 重复补换行。认领失败（含没有非空 id、没有非空片段）MUST 按上面的规范行打印一次。

同一步有多个调用时 MUST 按 index 分行：新调用的第一段可见片段到达、正文或思考到达、或该轮结束时，先给上一行换行。若 wire 的 index 交错（已开的 index 在另一行打开后又回来），本步 MUST 停止再开新的流式行，已显示片段作为进度残留保留；所有调用在 `tool/call` 时各打一次完整规范行，允许与残留片段重复。正文已向 stdout 流过、尚未收行时开工具行，MUST 先向 stderr 写一个换行，MUST NOT 让 `[tool]` 粘在正文末尾。参数片段 MUST NOT 写 stdout、MUST NOT 写进日志。

这些行 MUST NOT 写进 stdout，MUST NOT 写进日志；stdout 仍只放模型正文。chat SHALL 通过 `EventLog` 的 append observer 接收新事件，MUST NOT 靠扫描旧日志补打印；observer 在 append 落账后同步触发，退订后不再收到。`--no-stream` MUST 保持加本能力之前的行为：不显示参数片段，`tool/call` 规范行各打印一次。

#### Scenario: 工具调用与结果

- **WHEN** 一个段先 `tool/call read` 再 `tool/result OK`
- **THEN** stderr 有 `[tool] read` 与 `-> OK`，stdout 只有最终正文

#### Scenario: 只收新事件

- **WHEN** 连续两段各跑工具
- **THEN** 第二段只打印第二段 append 的事件，不重复第一段

#### Scenario: 参数在工具调用落盘之前可见

- **WHEN** `--stream` 下 fixture 的 `tool_deltas` 依次给出 `{"comm` 与 `and": "ls"}`
- **THEN** stderr 在 `[tool] bash ->` 结果行之前已出现这两段；完整行是 `[tool] bash {"command": "ls"}`，且该行只出现一次

#### Scenario: 认领后必须收行

- **WHEN** `tool_deltas` 的片段以 `}` 结束，随后 `tool/call` 落盘
- **THEN** 参数行以 `\n` 结束，下一行以 `[tool] bash ->` 开头；stderr 里不出现 `}{"}` 紧贴 `[tool]` 的形状

#### Scenario: 未流式显示的调用照旧

- **WHEN** `--no-stream`，或 `--stream` 下该调用没有任何参数片段
- **THEN** `tool/call` 落盘时打印一次规范行 `[tool] <name> <arguments JSON>`，没有增量片段混入

#### Scenario: 没有 id 的片段不开行

- **WHEN** `--stream` 下某个 index 的第一段 `tool_deltas` 的 `id` 为空
- **THEN** stderr 没有半截参数行；该调用落盘时完整规范行恰出现一次，后续片段即使带上 id 也不补显

#### Scenario: 同一步两个调用分行

- **WHEN** `--stream` 下同一步两个工具调用各自有参数片段
- **THEN** stderr 是两行独立的 `[tool]` 行，顺序与 index 一致，两段 JSON 不粘连，两个完整行之间没有空行

#### Scenario: 空参数调用不开行

- **WHEN** `tool_deltas` 只有空 `arguments`，最终 `arguments` 是 `{}`
- **THEN** 落盘时只出现一次规范行 `[tool] <name> {}`，没有提前开的空头行

#### Scenario: 首段空、次段非空

- **WHEN** 某 index 的第一段回调带非空 `id`、`arguments` 为空串，第二段 `arguments` 非空
- **THEN** 第二段到达时开头行并显示第二段原文；首段没有内容可丢，`tool/call` 认领后不重打

#### Scenario: 片段内换行原样保留

- **WHEN** 参数片段含真实换行（如 pretty-printed JSON）
- **THEN** stderr 原样包含这些换行，块尾以换行结束，后续结果行从新行开始

#### Scenario: 正文已流时工具行另起一行

- **WHEN** 同一步先流过正文、stdout 尚未收行，随后参数片段到达
- **THEN** `[tool]` 从新行开始，MUST NOT 贴在正文末尾

#### Scenario: 交错 index 降级

- **WHEN** 同一步两个调用的片段按 `index 0, 1, 0` 交错到达
- **THEN** 本步不再开新的流式行；`tool/call` 时两个调用各出现一次完整规范行，stderr 不出现 `}{` 或参数错位

#### Scenario: 思考在工具行之前收行

- **WHEN** 思考增量正在流时工具参数片段到达
- **THEN** `[thinking]` 行先换行，工具行从下一行开始，二者不粘连

#### Scenario: 正文到达时先收工具行

- **WHEN** 工具行打开后同一步又有正文增量
- **THEN** 工具行先以换行结束，`[answer]` 头行独占一行，stdout 正文不变

#### Scenario: 轮末收行

- **WHEN** 参数片段已显示、该步没有等到 `tool/call`（例如流中断）
- **THEN** 该轮结束时参数行以换行收尾，后续诊断或下一轮输出不粘在片段后面

