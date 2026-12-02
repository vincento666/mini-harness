# e1-failure-attribution — DSH 对齐复核

**日期**：2026-12-02　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`
  - [`BENCHMARK.md`](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/BENCHMARK.md)
  - 仓库树检索：`git/trees/841f76d…?recursive=1`，按 `failure|attribution|taxonomy|judge|kappa` 过滤
- 结论沿用 `docs/verification/e1-eval-runner-dsh-review.md`：DSH 没有 eval runner，也没有失败分类 / judge 校准实现。

## 对照结论

| 项 | DSH 一手 | 本 change | 结论 |
|---|---|---|---|
| 形状 | 无 `failure_tags` / judge 字段 | 报告加 `failure_tags`、`judge_failure_tags`、`judge_reason` | `deferred`（无对照；mini 自有） |
| 机制 | 无规则标注器 | `scripts/eval/attribute.py` 从 JSONL 派生 5 类标签 | `deferred`（无对照） |
| 语义 | 无 κ 门槛 | judge 默认关闭；κ≥0.7 且样本 ≥50 才可能入报告 | `deferred`（无对照） |
| 不变量 | 无评测归因不变量 | 只读 JSONL，不碰 A–F | `deferred` |

## 明确不声称对齐 DSH 的部分

1. 五类规则是 MAST-lite 的文献口径（见 proposal 引用），不是 DSH 实现；阈值与优先级是 mini 自定。
2. judge 只做校准门槛与字段占位，默认不调用任何模型；未校准时字段 null 并写原因。
3. 「异常族里不显眼的成员」用 `TOOL_ARGS_INVALID` 这类非 `ERROR` 的结果词做测试，防止规则只匹配显眼字符串。
