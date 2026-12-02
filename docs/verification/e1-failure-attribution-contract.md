# e1-failure-attribution 验证契约

**状态**：2026-12-02 实现前冻结。
**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「`scripts/eval/tests/` 契约测试 + 真实端点 + 独立代理 UAT」三半。

## 1. 规则标注（`scripts/eval/attribute.py`）

输入是会话 JSONL 的记录列表与 `success`；**只对失败运行打标签**，成功运行返回空列表。

五类规则的操作定义：

| 类 | 判据 |
|---|---|
| `premature_termination` | 失败，且最后一条 `model/response` 的 `tool_calls` 为空（模型提前收尾），或最后一条 `step/end` 的 `stop_reason == "MAX_STEPS"`（步数预算截断） |
| `no_verification` | 失败，且至少有一次写工具调用（`write` / `edit`），最后一次写之后没有 `read` / `grep` / `glob` 调用；写的结果词不影响本判据（含 `TOOL_ARGS_INVALID` 这类非 `ERROR` 成员） |
| `loss_of_context` | 失败，且存在 `compaction/summary`；最早一次压缩之后有 `read`，其 `arguments.file_path` 在压缩之前也被读过 |
| `step_repetition` | 失败，且同一 `(工具名, 规范化 arguments)` 出现 ≥3 次，或连续出现 2 次 |
| `reasoning_action_mismatch` | 失败，且存在**非最后**一条 `model/response`：`content` 命中行动声明正则（`我会|我将|I will|I'll|going to|let me|准备`）但 `tool_calls` 为空 |

优先级固定为：`premature_termination` → `no_verification` → `loss_of_context` → `step_repetition` → `reasoning_action_mismatch`。`failure_tags[]` 按此顺序输出全部命中的类，第一个是主因；没有命中为空列表。

## 2. judge（可选，默认关闭）

- `cohen_kappa(predictions, labels)` 用标准 Cohen's κ。
- 校准产物默认 `scripts/eval/judge-calibration.json`，形状 `{"kappa": float, "samples": int}`。
- 报告永远写 `judge_failure_tags` 与 `judge_reason`：
  - 产物缺失 → `null` + `"未校准（无校准产物）"`
  - `samples < 50` → `null` + `"未校准（人标样本 N<50）"`
  - `kappa < 0.7` → `null` + `"未校准（κ=… < 0.7）"`
  - 达标 → 仍 `null` + `"已校准但 judge 默认关闭"`
- 不调用任何模型；judge 与规则并列，不替代规则。

## 3. 报告字段

`report.json` 从 40 字段增至 **43**：`failure_tags`、`judge_failure_tags`、`judge_reason`。成功运行 `failure_tags=[]`。

## 4. compare

两份 report 或两份 summary 的 `compare.json` 增加 `"failure"`：联合标签集上每类的 `{a,b,delta}` 计数差；`delta` 为 B − A。summary 额外记 `failure_counts`（各标签的汇总计数）。

必须回答「差异来自哪类失败」：若 stabler 方向为 B 更差，`failure` 中 delta 最大的标签即主要差异来源。

## 5. 必须成立的验收判据

1. 五类 fixture 轨迹逐类精确命中；未命中类不误报。
2. 异常族里不显眼的成员（`TOOL_ARGS_INVALID`）也能触发 `no_verification`。
3. κ 计算：完全一致 = 1.0，随机一致 ≈ 0；`samples<50` 或 `κ<0.7` 时 judge 字段 null 且原因可读。
4. compare 能指出差异来自哪类失败（report 与 summary 两条路径）。
5. 真实端点至少 1 例失败轨迹被正确归类。
6. 普通成功任务 `failure_tags=[]`，三字段存在。

## 6. 变异（收尾）

- `no_verification` 只看 `ERROR` 结果词、`loss_of_context` 不比较压缩前后路径、`step_repetition` 阈值改成 ≥99、κ 门槛失效——每个至少被一条测试杀死。

## 7. 不验证什么

- 不做全自动根因，不判断「真实原因」；标签是可观测启发式。
- 不接 judge 模型调用；不把 judge 输出当结论。
- 不改 JSONL 写入格式，不新增前端。
