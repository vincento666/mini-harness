# 验证契约：MEM3 离线巩固

## 目标（一句话）

模型可以在一次 `memory(action="consolidate")` 里，用当前会话中真实出现过的原文摘录为每条整理提供依据，整批要么原子生效并留下审计行，要么完全不动记忆。

## 可观察行为

1. **成功巩固**：合法 batch 改对记忆正文，并在 `$MINIHNS_HOME/consolidations/<session_id>.jsonl` 追加恰一行，`before_digest` / `after_digest` / `sources` / `operations` 与文件变化一致（seam ②）。
2. **证据不成立整批拒绝**：摘录在日志里 0 次、多次、少于 12 码点、只出现在 `model/response` 或 compaction 摘要，或日志缺失 / 含坏行时，记忆字节不变、审计目录不新增（seam ②）。
3. **操作失败整批不写**：重复 add、replace 0 次 / 多次、remove 0 次 / 多次、超预算（非净变短）都不得留下前序操作的效果；参数互斥 / `operations` 越界 / 无变化 / 审计写失败各自返回约定结果（seam ②）。
4. **默认路径零副作用**：逐条 add / replace / remove 不读会话日志、不创建 `consolidations/`，结果与事件序列不变（seam ②）。
5. **围栏三态一致**：`consolidate` 在 read-only / ask / 计划模式下分别得到 `DENIED_BY_FENCE` / 先问人 / `DENIED_BY_PLAN`（seam ②）。

## 判据

| 行为 | 判据 | 证据 |
|---|---|---|
| 1 | 记忆正文等于期望值；审计恰一行且字段齐全；日志事件数不变；`replay` 上下文逐点相同 | `tests/test_memory_consolidation.py` 成功用例 |
| 2 | 结果为 `MEMORY_CONSOLIDATION_REJECTED`（日志坏行除外，为 `TOOL_IO_FAILED`）；文件字节与会话日志字节不变；无审计文件 | 伪造 / 过短 / 重复命中 / compaction / 坏行用例 |
| 3 | 结果分别为 `MEMORY_CONSOLIDATION_REJECTED` / `MEMORY_FULL`；文件字节不变；无审计文件 | 第 2 项失败与超预算用例 |
| 4 | 审计目录不存在；只读动作路径不触发日志读取；结果与既有用例一致 | 默认路径回归用例 |
| 5 | 三种档位的既有围栏结果词与审批事件 | 围栏用例 |

## 坏法清单（变异种子）

- 只检查 `evidence` 非空，不与日志正文比对。
- 与整条 JSON 行比对而非 `content` 字段，导致 `tool_call_id` 等也能被引用。
- 把 `model/response` 放进证据池，允许模型先复述再引用。
- 第 2 项失败后仍把第 1 项写入（非原子）。
- 审计行的 `before_digest` / `after_digest` 取自同一份正文（无法证明变化）。
- 逐条动作也创建 `consolidations/` 或读取日志。
- 把 `purpose == "compaction"` 的摘要当原始流水。

## 不验什么

- 不验模型整理得「好不好」、是否选对矛盾条目——只验证据真实与整批原子。
- 不验跨会话引用、MERGE / SPLIT、自动触发、定时巩固、lint、CLI。
- 不验并发写与 CAS（沿用现有「最后写入者为准」语义）。
- 不验审计文件轮转、保留期与性能上限。
- 不验语义相关性或来源真实性：证据只证明原文在本会话的**用户消息或工具结果**里出现过，不证明它与整理内容相关，也不对抗恶意模型用 `bash` 伪造工具输出。
- 不验提示词对弱模型的实际引导效果（属真实端点与 UAT 观察，不进 CI）。
