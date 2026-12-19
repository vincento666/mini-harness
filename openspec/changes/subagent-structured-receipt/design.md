# subagent-structured-receipt：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开成可实施细节。基线 `exp/agent-team-0.1.5@24040a3d`，行号以该提交为准。

## 1. 目标与非目标

**目标**：`subagent` 的 `tool/result` 带**可校验、可回放、可对上子会话**的结构化回执；模型可见文本按 DSH 的结算通知拆段，能分清「它说了什么」与「它为什么停」。

**非目标**：`outputSchema` 结构化输出（deferred）；异步结算通知；新端点；`protocol` 变更；壳的消费（壳读 `tool/result` 的展示留到 2.x）。

## 2. 形状

### 2.1 数据

```python
# src/mini_harness/tools/subagent.py
RECEIPT_VERSION = 1

def _receipt(outcome: SubagentOutcome, env: SessionEnv, started_at: float) -> dict[str, Any]:
    """`tool/result` 的结构化回执；版本位只在加字段时递增，字段语义不改。"""
    return {
        "receipt": RECEIPT_VERSION,
        "child_session_id": outcome.session_id,
        "status": outcome.status,          # 已有词表（components.SubagentStatus）
        "stop_reason": outcome.stop_reason,
        "turns": _count(env.log.path, "turn/start"),
        "steps": _count(env.log.path, "step/start"),
        "duration_ms": int((time.monotonic() - started_at) * 1000),
        "failure_code": outcome.failure_code,
    }
```

字段来源与边界：

| 字段 | 来源 | 缺省 / 边界 |
| --- | --- | --- |
| `receipt` | 常量 | 恒 `1`；加字段才递增，**不改已有字段语义** |
| `child_session_id` | `outcome.session_id` | 派发失败（深度/容量/preset 校验在 `spawn` 之前）时为空串 `""`，与 `SubagentOutcome` 默认一致 |
| `status` | `outcome.status` | 既有词表，不新增结果词（不变量 B） |
| `stop_reason` | `outcome.stop_reason` | 派发前失败为 `null` |
| `turns` / `steps` | 子日志计数（与 `session/host.py:677` 的两个里程表同一算法） | 子日志读不出时都记 `-1`（不是 0：0 会被读成「一轮都没跑」） |
| `duration_ms` | 工具入口到结果落盘的单调时钟差 | 整数毫秒；不落高精度浮点 |
| `failure_code` | `outcome.failure_code` | 成功为 `null` |

### 2.2 落点（现状代码位置）

| 文件 | 现状 | 本 change 的改动 |
| --- | --- | --- |
| `src/mini_harness/tools/subagent.py:352` `_to_tool_result` | 只产出 `ToolResult(outcome, content)` | 追加 `meta={"subagent": _receipt(...)}` |
| `src/mini_harness/tools/subagent.py:381` `_child_outcome` | 把 `RunOutcome` 映射成 `SubagentOutcome` | 不改（`stop_reason` 已在里面） |
| `src/mini_harness/tools/subagent.py:381-430` 的文本拼装 | 失败时 `detail + "\n子会话最后的文本：…"` 混一段 | 拆成段：摘要 / closing message / 诊断（见 §4） |
| `src/mini_harness/tools/registry.py:78` `ToolResult` | `meta` 已存在（M14b 剪枝审计） | 不改 |
| `src/mini_harness/loop/turn_loop.py:497` | `result_payload.update(result.meta)` | 不改（回执自动进 `tool/result`） |
| `openspec/specs/subagent-delegation/spec.md` 「父子日志只通过 tool 结果相连」 | 只要求「能通过 `tool_call_id` 对上」 | MODIFY：加一条「结构化回执」要求与键集合 |

## 3. 机制（谁在何时做什么）

1. `subagent` 工具入口记 `started_at = time.monotonic()`。
2. `spawn` 返回 `SubagentOutcome`（成功、内核失败、审批拒绝、围栏拒绝、取消……）。
3. `_to_tool_result` 按 `outcome` 拼 `content`（三段，§4），并调 `_receipt` 现算 `turns` / `steps` / `duration_ms`。
4. `turn_loop.settle` 把 `meta` 合进 `tool/result` 载荷落盘（既有路径，零改动）。
5. 回放侧不读 `meta.subagent`（与剪枝审计字段同口径）；壳要消费时按版本位判。

## 4. 语义

- **模型可见文本的顺序**（照 DSH 的 `createSettlementMessage`）：
  1. 摘要句：成功 `子会话 <id> 结束（<stop_reason>）`、失败 `子会话 <id> 失败（<failure_code>）`、派发前被拒（没有子会话 id）`子会话没有派出（<status>）`；
  2. 最终文本段：非空则 `子会话最后的文本：\n<text>`，空则 `它没有留下收尾文本。`（与 DSH 的 `It left no closing message.` 对齐）；
  3. 诊断段：仅当 `stop_reason` 不是 `MODEL_COMPLETED` **且** `detail` 非空时出现（成功委派不带空诊断行），内容是既有 `detail`（已经过脱敏），与第 2 段分开。
- **结果词不变**：`_RESULT_WORDS[outcome.status]` 仍是 `OK` / `NETWORK_ERROR` / 失败词（不变量 B：失败也是结果）。网络失败仍以 `无法联网：` 前缀进入 `NETWORK_ERROR`。
- **不含敏感信息**：回执里只有 id、词、计数、毫秒——没有工具入参、文件内容、环境变量、凭据（照 DSH `diagnostic` 的约束，`types.ts:253-260`）。`detail` 的脱敏沿用既有实现。
- **长度上限**：回执是定长小对象（约 120 字节，id 32 字符）；`content` 不受本 change 影响（仍是最终文本 + 两行）。
- **错误**：
  - 子日志读不出 → `turns` / `steps` 记 `-1`，**不抛**（回执不许把一次成功的委派变成失败）。
  - 派发前失败（深度/容量/preset）→ `child_session_id` 空串、`stop_reason` 为 `null`、计数为 `-1`：回执仍然存在，壳可以据此区分「没派出去」与「派出去了但失败」。
  - **取消**（2026-12-20 人裁 A）→ 父那条 `tool/result` 由 `tools/dispatch.py` 的 `CancelledError` 兜底构造，**不带回执**；子会话的 `aborted` 收尾只在子日志里。不为补回执去动 `dispatch.py` 或回合主循环。
- **兼容**：旧日志没有 `meta.subagent`；读取方按「缺失即未知」处理，不做默认值填充。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ② 工具注册与管线 | 成功委派后父日志 `tool/result` 的 `subagent` 键集合恰为八键、`receipt == 1`、`child_session_id` 等于子日志的 `session_id`、`stop_reason == "completed"`、`turns`/`steps` 与子日志 `turn/start`/`step/start` 条数相等 | `tests/test_subagent.py` |
| S2 | ② | 失败路径（provider 报错 / 围栏拒绝）各自：`status` 与既有结果词一致、`stop_reason` 非空、`failure_code` 按路径给出、`content` 里诊断段与最终文本段**分属不同行** | `tests/test_subagent.py` |
| S3 | ② | 派发前失败（超深度 / 超容量 / 未知 preset）：回执存在、`child_session_id == ""`、`stop_reason is None`、计数 `-1` | `tests/test_subagent.py` |
| S4 | ② | 子日志坏掉：委派本身仍按原词表返回，回执 `turns`/`steps` 为 `-1`，**不抛** | `tests/test_subagent.py` |
| S5 | ⑥ CLI 黑盒 | 真实 host 子进程跑一次单子会话委派，`GET /sessions/{id}/history/events` 里能找到该 `tool/result`，`subagent.child_session_id` 与列表里的子会话 id 一致 | `tests/test_cli_subagent.py` |
| S6 | ⑥ 冻结面 | `protocol` 仍 `1`、`features` 仍 `["delta","chunks"]`、`capabilities` 仍五键、`GET /sessions` 九键不动（回执只进日志） | `tests/test_cli_host_protocol_surface.py` |

**坏法清单（变异种子）**：① `child_session_id` 写成父会话 id；② `turns`/`steps` 互换；③ 坏日志时抛异常（把成功委派变失败）；④ 诊断段与最终文本段合并回一段；⑤ `receipt` 版本位漏写；⑥ 派发前失败也填一个假的 `child_session_id`；⑦ 回执塞进 `content`（污染模型可见文本）。

## 6. 已裁（2026-12-19，人裁）

- **F1 已裁：回执放哪**：`ToolResult.meta`（推荐，已落进 `tool/result` 且不进上下文）vs 新增 `subagent/receipt` 事件。后者要动事件词表与折叠/投影，成本远超收益。
- **F2 已裁：模型可见文本拆段**：推荐**拆**（与 DSH 结算通知同序），代价是父上下文多两行；备选是保持一段、只加回执。
- **F3 已裁：用 `status`**：推荐 `status`（`SubagentOutcome.status` 的既有词表），不引入第二套词；结果词仍留在 `outcome` 字段。
- **F4 已裁：写 ADR**（`docs/adr/0074-subagent-receipt-in-tool-result-meta.md`）：回执是 durable 形状（写进日志后不能改语义）。三条判据（难回退 / 无上下文会困惑 / 真实取舍）里前两条成立，**推荐写一条 ADR** 记「为什么回执进 `meta` 而不是新事件、为什么带版本位」。请人裁。

## 7. 回滚

`git revert` 整支 change：`tool/result` 回到「只有 `outcome` + `content`」，文本回到一段。日志里已写下的 `subagent` 键成为**旧字段**——读取方按「缺失即未知」处理，不需要数据迁移；`protocol` 从未参与。

## 8. DSH 一手调研（源码直读，2026-12-19）

> 路径相对 DSH 仓库根。只引 `packages/subagent/**` 的一手实现与 README，不用本仓库的摘要。

### 8.1 结算结果的形状（谁产出）

`packages/subagent/subagent/src/types.ts:236-263`：

```ts
export interface SubagentResult {
  readonly output: readonly ContentBlock[]      // 最后一条非空 assistant 消息；空则累计文本流，再空则 []
  readonly structured?: unknown                 // 请求了 outputSchema 且 provider 校验通过才有
  readonly diagnostic?: string                  // provider 写的原因说明；禁含工具入参/文件内容/环境值/凭据；≤4096 UTF-8 字节
  readonly stopReason: SubagentStopReason
}
```

停止原因词表（`types.ts:217-231`）：`completed | aborted | error | max-tokens | refusal`，且类型是「可被后端扩展的 map 交并」，未知原因按「异常结束」呈现而不是当成成功（`continuation-messages.ts:124-131`）。

### 8.2 模型可见的呈现（谁消费、怎么拼）

`packages/subagent/subagent/src/continuation-messages.ts:132-176` 的 `createSettlementMessage` 是唯一组装点，顺序固定：

1. `summary`（由 `stopReason` + 是否可继续生成的一句话，如 `Background subagent reviewer finished and will do no further work unless you send it more.`）；
2. closing message：非空取 `output` 里的 `text` 块，前面加 `Its closing message:`；空则 `It left no closing message.`；「子会话临收尾前刚给父发过消息」时替换为 `It sent you a message just before finishing, so its closing message is omitted.`；
3. `Structured result: <JSON>`（仅 `structured !== undefined`）；
4. `diagnostic`（仅存在时，单独一块，不与正文混排）。

`.content` 的 `source.kind` 是 `'subagent-settled'`、`form: 'notice'`，并带 `stopReason` 与 `senderSessionId`——**结构化的元信息与模型可见的正文分开**，正文里只是把结构化结果序列化成一行文本。

### 8.3 工具回执与结果投递是两件事

`packages/subagent/tool-subagent/README.md`：

- 调用**立即**返回 `started subagent <name>`，不等待子会话；
- 顶层调用的结果展示元数据持久化为 `{ kind: 'activation', name }`（嵌套 Code 派发放在 `tool/ptc-dispatch` 事件的 `meta` 里）；
- 结果由**完成通知**（user-role notice）送达父会话，`delivery: 'caller'` 时不给父发通知、由调用方自己消费结果。

`README.md:201-213`：通知在 settlement 之后发、一次结算一条、离线父不恢复；historical notices 可以没有 `stopReason`，读取方**不得从英文摘要反推**。

### 8.4 与 mini 的映射

| DSH | mini（本 change） |
| --- | --- |
| `SubagentResult.output` | `SubagentOutcome.final_text`（已存在） |
| `SubagentResult.stopReason` | `SubagentOutcome.stop_reason`（已存在，词表不同：mini 用 `completed/aborted/max_steps/...`） |
| `SubagentResult.diagnostic` | `SubagentOutcome.detail`（已脱敏） |
| `SubagentResult.structured` | **无**（无 `outputSchema` 入参，deferred） |
| 通知的 `source.{kind,stopReason,senderSessionId}` | **本 change 新增**：`tool/result.subagent` 的 `{receipt, child_session_id, stop_reason, ...}` |
| 工具立即返回 `started ...` | **不做**（mini 同步 await，动回合主循环超范围） |
| 通知正文四段 | 本 change 落到 `content` 三段（摘要 / 最终文本 / 诊断），不引入 `Structured result:` 段（没有 `structured`） |

