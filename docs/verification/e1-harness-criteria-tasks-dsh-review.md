# e1-harness-criteria-tasks — DSH 对齐复核

**日期**：2026-12-02　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`
  - [`BENCHMARK.md`](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/BENCHMARK.md)
  - 仓库树检索：`git/trees/841f76d…?recursive=1`，按 `criteria|trajectory|harness|benchmark` 过滤
- 结论沿用 `docs/verification/e1-eval-runner-dsh-review.md`：DSH 没有 eval runner、没有 criteria 任务格式，也没有 task / harness 两层判定。

## 对照结论

| 项 | DSH 一手 | 本 change | 结论 |
|---|---|---|---|
| 形状 | 无 `criteria.json`、无 `task_verdict` / `harness_verdict` | 新增准则任务族与两层判定 | `deferred`（无对照；任务形状 mini 自有） |
| 机制 | 无 JSONL 规则判据引擎 | `scripts/eval/criteria.py` 读 JSONL 断言，不做 LLM judge | `deferred`（无对照） |
| 语义 | 无「坏 harness 开关」概念 | runner `--break-harness` + 任务 `bad_run_args` | `deferred`（无对照） |
| 不变量 | 无评测准则相关不变量 | 只读会话 JSONL，不碰 A–F | `deferred` |

## 明确不声称对齐 DSH 的部分

1. 准则任务族、`criteria.json` 断言格式、两层判定都是 E1 自建；不能写「对齐 DSH」。
2. 坏 harness 采用 **判据级故障注入**：`bad_run_args` 用现有配置制造真实坏行为；`parallel` / `replay` 由 runner 对日志副本或 replay 结果做受控注入。代价是「能证明判据可红」，但不等于「内核真的坏了」；E2 就位后可换成策略替换。
3. 准则只从 JSONL 规则判定，不读模型自报，不做 LLM judge。
