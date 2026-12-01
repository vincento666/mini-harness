# E1：评测 runner（最小内核 + 三任务 + 报告）

## Why

`scripts/eval/` 目前只有 README，没有 runner。E1 是 RSI 六项硬前置里剩余两项之一（另一项是 E2），也是「巩固是否更好、工具该不该裁、fan-out 有没有必要」的唯一裁判；没有它，后续每一项都只能凭感觉判值不值。ADR-0034 已把它定为支撑轨：不进门禁、不作归档条件、不进 CI。

2026-12-01 的缺口裁决页把它列为七项里唯一「无条件该立刻做」的一项，并给出三层形状：内核自建最小 runner → adapter（workspace + prompt → 等结束 → 读 JSONL）→ 外部集（Terminal-Bench）。本 change 只落前两层与三个最小任务；外部集另立 change。

## What Changes

- **最小 runner**：`scripts/eval/run.py` 按任务目录跑一次评测；任务定义固定为 `tasks/<id>/prompt.md` + `workspace/` + `check.py`，每个任务在隔离的临时工作区里跑，不污染仓库。
- **adapter**：以子进程调用 `minihns run`（非交互）执行 prompt，等会话结束，读该会话 JSONL；不新增内核「评测模式」，不改 `turn_loop` / provider。
- **报告**：每次运行产出 `docs/verification/eval/<date>/report.md` + `report.json`；字段含 commit / provider / task / mode / success / steps / tool_calls / input_tokens / output_tokens / peak_context / compaction_count / bytes_saved / wall_clock / max_concurrency / approvals / denials / replay。
- **三个任务**：单文件修完并跑测试、跨文件回答、小重构；mock 模式确定性日常可跑，真实模式按需人跑。
- **基线与划分**：任务标记 held-in / held-out；held-out 的 prompt 与 check 不暴露给模型；泄漏筛查写成 runner 的检查项。真实基线用 OpenRouter `qwen/qwen3.8-27b`。
- **选型文档**：记录 Terminal-Bench 的适配面与 Docker 需求，作为后续 change 的输入（本 change 不实现外部集）。

## Impact

- 代码：只新增 `scripts/eval/` 下的 runner、任务与报告生成；`src/mini_harness/` 行为不变。E1 不新增事件；`session/start.payload.components` 的组件版本记录依赖 E2，本 change 不抢跑。
- 规格：新增 `eval` 能力（5 条 Requirement）。
- 测试：评测任务不放 `tests/`；四道门禁与覆盖率不包含 `scripts/eval/`。
- 文档：`scripts/eval/README.md` 更新跑法与字段；`docs/verification/eval/` 首次产生基线报告。

## Non-goals

- CI 门禁、归档条件、公开榜单、按模型排名、自动调参（ADR-0034）。
- 内核里的「评测模式」、新事件类型、`turn_loop` / provider 改动。
- Terminal-Bench / Docker 外部集的实现（本 change 只做选型）。
- 用 E1 结果作为任何里程碑的验收判据。

## 人裁项（apply 前必须定）

1. 报告落点：`docs/verification/eval/<date>/`（建议）还是 `scripts/eval/reports/`。
2. 运行入口：子进程 `minihns run`（建议，黑盒）还是进程内直接调装配。
3. held-in / held-out 的划分与泄漏筛查由 runner 执行还是人执行；held-out 是否只在本机保留。
4. 首个真实基线的任务范围：三任务全跑还是先跑子集。
5. Terminal-Bench 选型文档是否随本 change 归档，实现另立 `e1-terminal-bench-adapter`。

## 前置调研

- **DSH 一手**：官方站点称 Minimal mode 用于 "benchmarking models in a minimal environment"，README 与站点都没有提供 eval runner、任务定义或 held-out 机制；结论预期为 **无对照**（不拿社区评测框架当 DSH 内建）。引用：`deepseek-ai/deepseek-harness@841f76d`（2026-11-28）与 <https://www.deepseek.com/harness/en/>。
- **评测集**：Terminal-Bench 的任务形状（Docker + tests）与 mini 的 workspace + bash 是否同构；结论写进选型文档。
