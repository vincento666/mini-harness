# E1 DSH 正式复核

**change**：`e1-eval-runner`　**日期**：2026-12-01　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`（2026-11-28，dsh 0.2.3-alpha.3）
  - [`BENCHMARK.md`](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/BENCHMARK.md)
  - [`docs/user/guide/python-sdk.md`](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/docs/user/guide/python-sdk.md)
  - 仓库树检索：`git/trees/841f76d…?recursive=1`，按 `eval|evals|evaluation|benchmark|bench` 过滤
- 官方站点：<https://www.deepseek.com/harness/en/>（Minimal mode 与 "Every run is traceable" 两节）
- `docs/dsh-reference/` 只作索引，未用于结论。

## 十项对照

| # | 项 | DSH 一手 | mini E1 | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 无 eval 任务格式 / 报告 schema；`BENCHMARK.md` 只给「用 Python SDK 的 minimal variant，separate workspaces / session IDs」 | `tasks/<id>/{prompt.md,workspace,check.py}` + `report.json` | `deferred`（无对照：任务与报告形状是 mini 自有） |
| 2 | 机制 | 一个任务 = 一次 SDK `run(prompt, session_id)`，独立 workspace 与 DSH home | 子进程 `minihns run` + 临时工作区，读会话 JSONL | `simplified`（隔离原则同，接口从 SDK 换成 CLI） |
| 3 | 语义 | 未定义 eval 的默认值 / 错误词 / 兼容规则 | mock 默认、未知任务非 0、报告字段固定 | `deferred`（无对照） |
| 4 | 不变量 | 会话日志只追加；DSH 没有 eval 专用的不变量 | E1 只读日志 + 写报告，不碰 A–F | `aligned`（不变量不被 E1 触碰） |
| 5 | 面 | Web Trajectory 看日志；SDK 返回 final response | `report.md` / `report.json` + replay 结论 | `simplified`（同一份 JSONL，投影不同） |
| 6 | 失败与降级 | SDK 启动、profile / 插件缺失在启动期失败 | 未知任务 / 缺字段非 0；mock 不访问网络 | `simplified`（失败面更窄，都是显式失败） |
| 7 | 组合与扩展 | 评测通过 `sdk-minimal` profile / patches 组合；无 eval 插件 | E1 是 `scripts/eval/` 支撑轨，不进内核 | `simplified`（DSH 用 profile 组合，mini 用脚本） |
| 8 | 资源与约束 | minimal profile 的 shell 300 s、自动压缩；无 eval 预算 | 任务级 workspace + 报告字段；无全局预算 | `deferred`（无对照；E1 预算待真实基线再定） |
| 9 | 信任与授权 | `sdk-minimal` 固定 `danger-full-access`，文档要求 disposable checkout / container | mock 无网络；real 走既有 provider / 围栏，不新增授权面 | `simplified`（E1 不新增信任边界；真实模式仍受既有围栏） |
| 10 | 回放与确定性 | 官方站点：append-only log，resume / fork / search / replay 同一事件流 | 报告记录 `replay` 退出 0；指标来自 JSONL | `aligned`（日志是唯一真源） |

## 逐项结论

1. **官方没有 eval runner**。仓库树里没有 `eval/` / `evals/` 目录；唯一相关的是 `BENCHMARK.md` 与 `packages/extensions/plugin-recommendations/evaluation`（后者是插件推荐意图用例，不是 agent 评测）。E1 的 runner / 任务定义 / `check.py` / `report.json` 均为 mini 自有：`deferred`（无对照）。
2. **benchmark 的官方形状是「SDK + 独立 workspace / session」**。`BENCHMARK.md` 要求按 Python SDK 的 minimal variant 跑，并给每个任务独立 workspace 与 session id；`python-sdk.md` 要求 disposable workspace + 独立 DSH home，日志落在 `<dsh_home>/sessions` 的未压缩 JSONL。mini 用子进程 `minihns run` + 临时工作区，机制同构、接口不同：`simplified`。
3. **官方没有 held-out / 泄漏筛查 / mock 模式 / 报告 schema**。这些是 E1 自建，不能写成「对齐 DSH」；`deferred`（无对照），触发条件是 E1 需要与外部评测集对齐时再补 adapter。
4. **官方明确的只有「日志是唯一真源」**。官网 "Every run is traceable" 与 append-only session log，和 E1 从 JSONL 派生指标、记录 replay 的做法一致：`aligned`。
5. **Terminal-Bench / Docker**：一手资料没有提及。E1 把它列为选型、另立 change 是正确的；不要在本 change 声称 DSH 对照。

## 对 E1 文档的处置

- proposal 的「结论预期为无对照」成立，不需要改。
- spec / contract 不新增「DSH 对齐」措辞；E1 是 ADR-0034 支撑轨，不是 DSH parity 项。
- `deferred` 的触发条件：需要 SDK 级 adapter、外部评测集或 held-out 机制时另立 change；当前不阻塞。

## 结论

**E1 不是 DSH 对齐项**：官方只有「用 SDK 的 minimal variant + 独立 workspace / session」的 benchmark 指引，没有 runner、任务格式、报告、held-out 或 mock。E1 的可用对照只有两条——日志是真源（`aligned`）、隔离原则（`simplified`）；其余记 `deferred`，不当作 DSH 已对齐。
