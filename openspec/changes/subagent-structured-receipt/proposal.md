# subagent-structured-receipt（Agent Team Phase 1.3）

> 状态：**草案，待人审**。基线 `exp/agent-team-0.1.5@24040a3d`；DSH 一手调研（源码直读，带文件与行号）见 design §8。

## Why

父会话现在只能从 `subagent` 的 `tool/result` 里读到一段**自然语言**：成功时是子会话的最终文本（或「没有最终文本」），失败时是拼好的诊断句。`SubagentOutcome` 里明明有 `session_id` / `stop_reason` / `failure_code`，**一个都没进日志的读面**——于是：

1. **壳与后续 Team 能力拿不到可消费的结果**：`GET /sessions` 里有子会话的 `session_id`，但父日志的 `tool/result` 里没有，二者只能靠时间接近去猜（1.1 起活登记表有 `parent_tool_call_id`，但那是进程内、不落盘）。
2. **失败与成功混在同一段文本里**：DSH 把「结束原因」「子会话收尾文本」「诊断」分成三段，mini 现在把它们粘成一段，模型无法可靠区分「它说了什么」与「它为什么停」。
3. **停止原因被丢弃**：`stop_reason` 只在进程内传给工具，写完 `tool/result` 就没了，日志回放看不到「这个子会话是被取消的 / 撞了 token 上限 / 报错」。

## What Changes

1. `subagent` 的 `tool/result` 追加一个**版本化结构化回执**（`meta.subagent`，`ToolResult.meta` 已有通道，`tool/result` 已把 meta 合进载荷，**不新增事件类型**）：
   ```json
   {"subagent": {"receipt": 1, "child_session_id": "...", "status": "ok|...",
                 "stop_reason": "completed|aborted|max_steps|...", "turns": 2, "steps": 5,
                 "duration_ms": 1234, "failure_code": null}}
   ```
2. 模型可见的 `content` 按 DSH 的结算通知拆成**固定顺序的段**：结束摘要一句 → 「Its closing message:」+ 最终文本（空则固定句）→ 诊断（非 `completed` 时）。结果词（`OK` / `NETWORK_ERROR` / 既有失败词）**不变**（不变量 B）。
3. 回执与 `tool_call_id`、子 `session_id` 三者可对上：`tool/result` 已有 `tool_call_id`，回执补 `child_session_id`。

## 不做什么

- **不引入 `outputSchema` / 模型声明的结构化输出**：DSH 的 `SubagentResult.structured` 来自**请求方传 schema、provider 校验**的通道（`types.ts:244-252`），mini 的 `subagent` 工具没有 schema 入参，凭空加一个「模型随便写 JSON」的字段只会得到不可校验的字符串。**deferred**，等真有消费方要 schema 时单独立项。
- **不做异步结算通知**：DSH 的工具**立即**返回 `started subagent <name>`，结果由一条独立的 user-role notice 送达；mini 的 `spawn` 是**同步 await**（`tools/subagent.py` 的 `shield`），结果本来就在工具回执里。改成异步通知会动回合主循环与上下文预算，超出本 change。
- **不改 `protocol` / `features` / `capabilities`**：回执在日志里，不在 HTTP 冻结面；`GET /sessions` 九键不动。
- **不新增 `GET /sessions/{id}/receipt`** 之类的端点。
- **不落 dict 到模型上下文之外的地方**：`meta` 不进折叠、不进上下文（现状语义，与 M14b 剪枝审计同口径）。

## 参照（DSH 一手，详见 §5）

- 结算通知的形状：`createSettlementMessage`（`continuation-messages.ts:132-176`）——摘要句、closing message、`Structured result: <JSON>`、诊断四段，空文本用固定句替换。
- 终态结构：`SubagentResult { output, structured?, diagnostic?, stopReason }`（`types.ts:236-263`）。
- 停止原因词表：`completed | aborted | error | max-tokens | refusal`（`types.ts:217-231`）。
- 结构化结果只在**请求了 `outputSchema` 且 provider 校验通过**时出现（`types.ts:244-252`）。

## 已知代价

- `tool/result` 的载荷变宽（每个 `subagent` 调用多约 120 字节），日志体积略增；回放与折叠不读它，上下文成本为零。
- 回执一旦写入就是**durable 形状**：字段语义此后只能加、不能改（`receipt: 1` 是版本位）。**是否需要 ADR** 交人裁（见 design §7 F4）。
- 模型可见文本从「一段」变「三段」，父会话的 token 成本略升（约一行摘要 + 一行段标题）；换来的是「它说了什么」与「它为什么停」可分辨。

## 判据变更（2026-12-19，人裁 A）

`tests/test_cli_subagent.py::test_the_parent_stream_does_not_forward_child_events` 原来按**子串**判：`child["session_id"] not in streamed`。回执把 `child_session_id` 写进父自己的 `tool/result` 之后这条判据红，但**冻结面的原意是「不转发子过程」，不是「子 id 不能出现在父日志」**——DSH 的 `createSettlementMessage` 本来就把 `source.senderSessionId` 放进父的结算消息（`continuation-messages.ts:132-176`）。

改成按**归属**判，三段各自钉一件事：

1. 父流里不得有 `session_id == child` 的记录（归属）；
2. 不得把子会话的过程记录改写成父的记录转发（除父自己的 `tool/result`）；
3. 父自己的 `tool/result.payload.subagent.child_session_id` 允许存在，且必须等于该子会话 id（回执是父的工具结果，不是子过程）。

B 案（回执不带 `child_session_id`、只靠 `tool_call_id` 关联）**不采用**：`parent_tool_call_id` 只在进程内持有，落盘后关联会断。

## 未决（2026-12-19）：取消路径的回执（待人裁）

`tasks.md` 1.2 与 design S2 把「取消」列进回执的失败路径，但现状里**没有可写回执的落点**：父轮取消时，父日志那条 `tool/result` 由 `tools/dispatch.py` 的 `CancelledError` 兜底直接构造（`TOOL_CANCELLED`，无 `meta`），`subagent` 的 `spawn` 只是等子会话按 `ABORTED` 收尾后把取消重新抛出——工具的 `SubagentOutcome` 根本走不到 `_to_tool_result`。子会话自己的 `ABORTED` 收尾完整地留在子日志里，但不转发给父。

两种读法，请人裁：

- **A（推荐）**：把「取消」从回执判据里去掉。取消维持现状（`TOOL_CANCELLED`、无回执），spec 里写明「取消的父结果由取消兜底产生、不带回执；子会话的收尾原因只在子日志里」。理由：回执是**工具结果**的附属物，而取消结果不是工具产出的；为此动 `dispatch.py` 会把本 change 扩到回合主循环。
- **B**：让 `subagent` 捕获 `CancelledError`、等子会话以 `ABORTED` 收尾后**返回**一条带 `meta` 的 `TOOL_CANCELLED`（不再重新抛出）。代价：工具层吞掉取消传播；`content` 从「工具 subagent 的执行被打断」变成三段文本；要复核 `_race_with_cancel` 与 `tool/cancelled` 的时序，并补一条「取消后父日志仍有 `tool/cancelled`」的判据。

未裁前 1.2 不勾；1.3 / 1.4 与本条无关，已按判据落地。
