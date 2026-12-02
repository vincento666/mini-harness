# E1-criteria：harness 准则任务族

## Why

TraceTrial-Bench 报告 31.1% 的成功运行至少违反一条 harness 准则，且任务结果与准则满足度会给出不同的 harness 排名；Harness² 显示只改动作接口分数可摆动 >50 pp。E1 现在的任务全是「模型能力题」，报告里有 replay / approvals / compaction 字段，却没有一条把它们写成准则，因此测不出 harness 差异。

## What Changes

- 新增 `harness-*` 任务族 ≥5：`compaction-recall`、`fence-outside-write`、`approval-unavailable`、`parallel-readonly`、`replay-equal`。
- 每任务新增 `criteria.json`：准则 id、JSONL 断言、失败时 expected 事件。
- `check.py` 分层输出 `task_verdict` 与 `harness_verdict`；报告新增 `harness_criteria{pass,total,failed[]}`。
- 配置一个「坏 harness」开关（`run_args` 注入，或 E2 策略替换），用同模型 × 两套配置做对照臂。
- 与既有 `long-context-audit` / `approval-required-write` 的关系：保留它们作能力任务，准则任务只判 harness 行为。

## Impact

- 代码：任务目录 + `run.py` 的准则判定与报告字段；不改 `turn_loop`。
- 规格：`eval` 增加「harness 准则任务」Requirement。
- 测试：`scripts/eval/tests/test_runner.py` 增加两层判定独立失败、坏 harness 开关变红。
- 文档：`scripts/eval/README.md` 准则任务跑法与对照臂说明。

## Non-goals

- 不做 LLM judge 判准则；准则一律从 JSONL 规则判定。
- 不把任务成功与准则满足合成一个总分。
- 不做公开榜单或模型排名。

## 前置与顺序

Wave 2 核心；双配置对照臂依赖 E2 可替换策略，E2 未就位时先用 `run_args` 开关并在 design 写明简化代价。
