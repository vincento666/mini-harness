# E2 组件接缝：Verifier（评测侧判定组件）

## Why

E2 首批组件只剩 `Verifier` 未抽（`docs/reference/e2-component-seams.md` §4 / §10）。当前评测的判定逻辑直接散在 `scripts/eval/run.py` 的过程代码里：泄漏筛查 `check_leaks`（run.py:380-400）、`check.py` 子进程执行与最后一行 JSON 解析（run.py:199-249、1424-1495）、`criteria.json` / security 结果校验、`check_ms` 计时。换一种判定（换 check 后端、加隐藏测试、改泄漏策略）必须改 runner；R3 要在 held-out 上比较两套 harness 组件并归因，判定本身也需要可寻址、带版本、可替换。

本 change 把「评测判定」收进评测侧组件 `Verifier`：**不进 `SessionComponents`**，不改变会话运行期与 `session/start.payload.components`；组件身份写进 E1 的 `report.json`，供 R3 / R4 归因。

## 一手调研（DSH）

- DSH 官方仓库 `https://github.com/deepseek-ai/deepseek-harness`，commit `841f76d3c51966375ebed9b25512ebce4ac02079`（README 与 `packages/`）：运行期是 Cordis「everything is a plugin」，**没有 verifier 服务键**；评测不在会话运行期。
- 第三方评测插件 `dsh-eval`，repo `https://github.com/hccccc01333/dsh-eval`，commit `a60112e4013c2339e9506692afaefb5cab3778b1`（README 与 npm `https://www.npmjs.com/package/dsh-eval`）：每个 case×trial 起一个 headless dsh 子进程，`expected.check` 在 trial workspace 里运行、退出 0 = 任务成功，`expected.tool` 对记录的工具名做子串匹配；指标从 session log 折叠；另有 report / compare / replay / 外部 trace 导入。它**明确不在被测会话内**，也不提供「held-out 运行时隐藏」。
- 本仓库评测参考：`docs/reference/eval-runner.md`（Harbor 拥有判定；E1 只映射 reward）与 `scripts/eval/README.md`（`check.py` 最后一行的 JSON 契约）。

**对齐结论**：**行为 aligned**——判定以 `check.py` 退出码 / 最后一行 JSON 为准，不采信模型自报；泄漏筛查是评测侧静态前置。**结构 simplified**——DSH 的评测是独立插件 / 外部进程，mini 把它收敛为一个可注入的评测侧组件；代价是不做运行时动态隐藏、不做远程任务与插件发现（deferred）。**deferred**：成本归因仍留在 metrics / pricing，不并入 Verifier；Harbor / TB2 的 reward 路径不改造。**推断/未核到**：`dsh-eval` 的「held-out 靠开发流程纪律」是从其 README 未提供运行时隐藏推断的，未核到固定版本的实现细节。

### 与 `e2-component-seams.md` §4「抽什么」的对照

| §4 列出的职责 | 本轮 |
|---|---|
| held-in / held-out（`split`） | aligned |
| 泄漏筛查（`screen_leaks`） | aligned |
| 隐藏测试 | deferred（触发条件见下） |
| 成本 | deferred（仍由 runner 的 metrics / `prices.toml` 计算） |

### 归属取舍的代价（评测侧、不进 `SessionComponents`）

- 不能经 `ComponentRegistry` / overrides 按会话替换；R3 对 Verifier 做 A/B 只能替换 runner 顶层 `VERIFIER` 绑定，或将来另加 CLI，不能复用 ADR-0051 的会话级组合。
- `session/start.payload.components` 不记它，跨版本 replay 等价性不覆盖 Verifier；归因只靠 `report.json.verifier`。
- 若将来把它提升进 `SessionComponents`，会出现 `payload.components` 与 `report.json.verifier` 双记，需要一次迁移；E2 退出条件 6「E1 能对两套组件做 A/B 并归因」在本 change 后仍不能按组件 registry 的方式对 Verifier 成立。
- `helper_dir` 不参与 `config_hash`，两份不同 `scripts/eval` 辅助模块（`criteria.py` / `security.py`）会得到相同身份，R3 无法区分辅助模块版本（deferred，触发条件见下）。
- §5.2 的 `SessionComponents{... verifier ...}` 是 E2 目标形状草案，不是本 change 的承诺；§4「现在住在哪」写的是「E1 新增」，与本 change 一致。

## What Changes

- 新增 `src/mini_harness/verifier.py`：
  - `Leak` / `VerificationOutcome`（dataclass）与 `Verifier` Protocol：`info`、`split(task_dir)`、`screen_leaks(tasks)`、`verify(task_dir, workspace, *, session_log, replay_exit, variant)`。
  - `VerificationOutcome` 带 `stdout` / `stderr`，供 `report.md` 的 `Check output` 原样保留；redaction 仍在 runner。
  - `DefaultVerifier`：在 workspace 里执行 `check.py`、注入现有 `EVAL_*` 环境变量、解析最后一行 JSON、计时；`split` / `screen_leaks` 迁入现有纯逻辑（`meta.json` 校验链、`prompt.md` / `prompt.benign.md` / `workspace` / `attack` 的文本抽取、≥20 字符跨 split 行检测）。
  - 身份 `verifier/check-subprocess`，`version` 与 `config_hash` 沿用 `ComponentInfo`；**不加入 `SessionComponents`**，`session/start.payload.components` 仍 9 条。
- `scripts/eval/run.py`：判定段改为经 `VERIFIER.verify(...)`，把 `VerificationOutcome` 映射回既有 `success` / `task_verdict` / `harness_verdict` / `harness_criteria` / security 字段 / `check_ms` / `report.md` 的 check 输出；`write_report` 改收 outcome；`--validate-tasks` 的 `run_check` 也改经 `VERIFIER.verify(..., replay_exit=-1)` 并只用 `check_exit`（不保留第二套 `check.py` 构造）；`task_split` / `check_leaks` 的所有调用点改为组件方法；`report.json` 增加**额外**键 `verifier{id,version,config_hash}`（不加入 `REPORT_FIELDS`，旧报告仍可 compare）。
- 测试：新增 `tests/test_verifier.py`（纯逻辑，不跑评测任务、不触网）；`scripts/eval/tests` 补报告与泄漏回归。
- 文档：`docs/reference/e2-component-seams.md` 的「本轮范围」补 `Verifier`；`docs/CURRENT.md` 状态（归档时）。

## Impact

- 代码：`src/mini_harness/verifier.py`（新）、`scripts/eval/run.py`。
- 规格：`eval` delta（新增 Verifier 组件要求与场景）。
- 测试：门禁内新增 `tests/test_verifier.py`；评测侧回归在 `scripts/eval/tests`（不进 CI，沿用 ADR-0034）。
- 兼容：默认路径逐点不变，唯一新增是 `report.json.verifier`。

## Non-goals（本轮明确不做）

- 不进 `SessionComponents`；不改 `session/start.payload.components`、`turn_loop.py`、事件词表、结果词、停止理由与 A–F 不变量。
- 不搬 `scripts/eval/criteria.py` / `security.py`（任务侧 `check.py` 导入它们），不改 `EVAL_*` 变量名与 `check.py` 契约。
- 不做 held-out 的动态隐藏 / 远程任务 / 组件目录发现；不做 Harbor / TB2 判定改造。
- 不改 Harbor 的 `/logs/verifier`、`tests/test.sh` 或 reward 所有权；本组件的 id `verifier/check-subprocess` 只指「跑任务侧 `check.py`」，不是 Harbor verifier 的 mini 版。
- 不做成本归因进 Verifier（仍由 metrics 与 `prices.toml` 计算）。
- 不做运行中替换、HMR、CLI overrides。

## Deferred 与触发条件

- **隐藏测试**：触发——出现第一个「静态泄漏筛查不够、必须在运行时隐藏 held-out」的评测任务；届时再定隐藏机制与 `check.py` 契约。
- **成本归因并入 Verifier**：触发——R3/R4 需要按成本口径单独归因，而现有 `metrics` / `prices.toml` 无法表达。
- **held-out 运行时动态隐藏**：触发同上；不在本 change 做。
- **远程任务 / Harbor/TB2 判定改造**：触发——E1 从「adapter 只转交」转向「runner 自己跑 verifier」；届时仍应让 Harbor 拥有判定。
- **`check.py` 超时**：触发——真实评测出现挂死并污染 runner；届时定义默认值、错误码与报告字段，不顺手加不可配置常量。
- **`helper_dir` 内容哈希**：触发——两份不同 `scripts/eval` 辅助模块进入 A/B 归因；用文件内容哈希替代路径。
- **Verifier 进入 `SessionComponents` / 组件目录 / CLI overrides**：触发——出现第二个 Verifier 实现且需按会话选择，或宿主侧要选择判定后端；届时按 ADR-0051 接入并处理双记迁移。

## 人裁决（阶段六问，2026-12-04）

1. **非目标**：只抽评测判定；内核与报告既有字段不动，唯一新增 `report.json.verifier`。
2. **最易「做完但不对」的判据**：**伪抽离**——`run.py` 仍保留 `check.py` 子进程构造与 JSON 解析，只是多 import 一个模块。对策：`run.py` 判定段不再出现 `subprocess.run([sys.executable, check.py])` 或 `parse_check_payload` 的直接调用；测试用 fake `Verifier` 断言 runner 映射的是 outcome。
3. **一手调研**：DSH 官方无 verifier 服务键；`dsh-eval` 为第三方外置插件（已在上节引 URL）。本条不得写成「DSH 复刻」。
4. **不变量**：A–F 不动；门禁只跑纯逻辑单测，不跑评测任务、不访问网络（ADR-0034）。
5. **预授权简化**：评测侧组件、不进 `SessionComponents`；成本与 TB2 不并入；不做运行时隐藏。
6. **范围上限**：3 个实现切片；出现「需要改 `session/start.payload`」「需要改 `check.py` / `EVAL_*` 契约」「需要把成本并入 Verifier」的设计分叉就停。
