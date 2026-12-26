# subagent-structured-receipt：DSH 对齐复核

- 一手源码：`/tmp/dsh`，commit `9e7a0955611d0ce6ad198b8b750cbb90ee1d120b`（2026-12-17）
- 参照文件：`packages/subagent/subagent/src/types.ts`、`packages/subagent/subagent/src/continuation-messages.ts`
- 结论只用 `aligned / simplified / deferred`；简化的代价见 proposal「已知代价」与 ADR-0074。

| # | DSH 一手事实 | 出处 | 本 change | 结论 |
|---|---|---|---|---|
| 1 | 结算通知四段：摘要句 / `Its closing message:` 或 `It left no closing message.` / `Structured result: <JSON>` / 诊断，顺序固定 | `continuation-messages.ts:141-176` | `content` 三段：摘要 / `子会话最后的文本：` 或 `它没有留下收尾文本。` / 诊断（仅非 `MODEL_COMPLETED` 且非空） | **simplified**：没有 `structured`，故不设第三段；段数与措辞按 mini 词表（`结束` / `失败` / `没有派出`） |
| 2 | `SubagentResult` 四字段：`output` / `structured?` / `diagnostic?` / `stopReason` | `types.ts:236-263` | `final_text` / 无 / `detail`（已脱敏）/ `stop_reason`；另加 `status`、`child_session_id`、`turns`、`steps`、`duration_ms`、`failure_code`、`receipt` | **aligned**（前三项映射）+ **deferred**（`structured`：没有 `outputSchema` 入参，等有消费方再立项） |
| 3 | `stopReason` 词表 `completed \| aborted \| error \| max-tokens \| refusal`，可被后端扩展，未知原因按「异常结束」呈现而非成功 | `types.ts:217-231`、`continuation-messages.ts:124-131` | 沿用 mini 自己的 `STOP_REASONS`（`MODEL_COMPLETED` / `ABORTED` / `PROVIDER_ERROR` / `MAX_STEPS` / `FENCE_DENIED` / `NETWORK_ERROR` …），未知值走 `io_failed` 分支 | **aligned**（同一语义：不把未知收尾读成成功）；词表不照搬，避免两套词并存（F3 已裁） |
| 4 | `structured` 只在请求了 `outputSchema` 且 provider 校验通过时出现；schema 请求不保证存在 | `types.ts:244-252` | 不提供 `outputSchema`，回执里没有结构化结果 | **deferred**：要加它得先有 schema 入参与 provider 校验，超出本 change |
| 5 | 通知的 `source.{kind:'subagent-settled', form:'notice', stopReason, senderSessionId}` 与正文分开；`senderSessionId` 就是子会话 id | `continuation-messages.ts:167-175` | `tool/result.subagent.child_session_id` + `stop_reason` 与 `content` 分开 | **aligned**（这也是冻结面按归属判、允许父 `tool/result` 带子 id 的一手依据） |
| 6 | 工具调用立即返回 `started subagent <name>`，结果由完成通知送达；`delivery:'caller'` 时不发通知 | `packages/subagent/tool-subagent/README.md:180-213` | `spawn` 同步 await，结果就在回执里 | **simplified**：改异步通知会动回合主循环与上下文预算，proposal 明列为不做什么 |

## 一处需要读一手才发现的细节

DSH 的通知正文**只**把 `structured` 序列化成一行文本，`diagnostic` 单独一块；`output` 与 `diagnostic` 从不混排。mini 的旧实现把诊断与「子会话最后的文本」拼成一段，正是本 change 2.1/2.2 要修的形状问题——与 DSH 的做法一致。
