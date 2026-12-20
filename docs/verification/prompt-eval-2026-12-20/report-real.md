# 提示词专用评测：真实 OpenRouter 跑 A0–A4

> 目标分支：`change/prompt-overhead-trim@68ded2f`（只读；不改产品代码、不合并、不推送）。
> 模型：`qwen/qwen4-35b-a3b`，端点 `https://openrouter.ai/api/v1`（OpenRouter）。
> 日期：2026-12-20。执行环境：Linux，Python 3.13.5；密钥只经 `OPENROUTER_API_KEY` 读取，未打印。

## 0. 结论先行

**真实模型已跑通，五级 × 两臂共 112 次运行全部完成（111 次退出 0，1 次退出 3）。** 这次不是 mock：每次运行都真实调用 OpenRouter，判据仍只从 session JSONL 与最终工作区派生。

- **任务成功**：A0/A1/A2/A4 各臂均为 `14/16`（87.5%）；A3 default 为 `13/16`（81.2%），差的那次是模型返回空回复（`finish_reason=stop`、0 工具调用），不是端点错误。
- **参数合法率**：所有级、所有臂 `16/16 = 100%`，`TOOL_ARGS_INVALID` 为 0。
- **UNKNOWN_TOOL**：**112 次运行中合计 0 次**。P2 core 臂没有出现“误调用缺席工具”；能力损失的表现是**静默改用现有工具或直接失败**，不是报未知工具。
- **P2 core 能力损失**：`subagent` / `todo` / `create_goal` 等 9 件工具从工具面消失（16 → 7）。`subagent` 用例改由模型自己 read + write，任务仍成功；`todo` 用例没有计划工具，A3 core 有一次连 `b.txt` 都没产出，A4 core 产出 `alpha`。
- **P2 todo 用例本身不分级**：`b.txt` 的判据钉死为 `"alpha\n"`，但模型在所有级、所有臂都写成 `"alpha"`（无尾换行）；因此该用例在 A0 基线也是 0/2 失败，不能把失败归因于 P2。
- **P1 目标用例也不分级**：`p1-one-sentence-goal` 在 A0 基线就没有调 `create_goal`，A0–A4 default 全部 `goal_not_created`；所以这次没有观察到 v4 相对 v3 的“建目标回归”，因为基线本来就不建。
- **P3 是唯一有清晰正向信号的级**：A0–A3 的 P3 指令遵循为 `0/20`（从不先读 `AGENTS.md`），A4 default + core 为 `8/8`；契约摘要确实改变了“先读契约”的行为。
- **成本**：112 次运行、415 次模型调用，输入未缓存 462,946 tok、缓存读 1,024,409 tok、输出 39,780 tok，OpenRouter 实际计费 **$0.043294**。

## 1. 环境、端点与可复现性

### 1.1 可用性核验

- `OPENROUTER_API_KEY` 存在：长度 73、前缀 `sk-or-`，作为 `Authorization: Bearer` 使用，未打印。
- `GET https://openrouter.ai/api/v1/models` 经本地代理返回 **HTTP 200**，共 448 个模型。
- 目标模型 `qwen/qwen4-35b-a3b` 存在：上下文 1,048,576；标价 `$0.02/M` 输入、`$0.15/M` 输出。
- 未换模型、未猜模型名。

### 1.2 网络限制与唯一一处 harness 适配

沙箱**直连外网不可达**：`URLError <urlopen error [Errno 101] Network is unreachable>`（60 秒后失败）。第一次真实探针的报错原文是：

```text
PROVIDER_TIMEOUT: 无法联网：https://openrouter.ai/api/v1 超时
```

本环境只有本地代理 `http://127.0.0.1:18080` 能出网；而 harness 按既定设计**不读** `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY`，只认显式 `--proxy`。因此只在**复制到工作区的评测 harness** 里加了一处透传：`runner.py` 在真实模式读取 `PROMPT_EVAL_PROXY` 并追加 `--proxy`。共享盘原件与产品代码均未改。这是环境接线，不是产品行为改动，也不影响判据。

### 1.3 依赖与命令

`uv run` 在当前索引上无法解析：`aiohttp>=3.14.5` 被 yank，只剩 `<3.14.5` 或 `>=4.0.0a0`。因此用 `/tmp/prompt-eval/venv`（Python 3.13.5，httpx 0.28.1、pydantic 2.13.4、aiohttp 3.14.3）跑评测；`aiohttp` 只服务 `host/serve`，不参与 `minihns run`。

实际执行：

```bash
cd docs/verification/prompt-eval-2026-12-20
export PROMPT_EVAL_PROXY=http://127.0.0.1:18080
python runner.py --levels A0,A1,A2,A3,A4 --arms default,core --mode real --repeat 1
python aggregate.py
```

`runner.py` 的真实模式默认 `--variant both`，所以每个用例跑两次（fixture 标签 `good`/`bad` 在真实模式不参与行为）；下面主表按**原始 n=16** 报，另外给“两个重复都通过”的**稳定用例数**，避免把同题重复当独立样本。

## 2. 每级每判据（真实模型）

### 2.1 主表（原始 n=16 = 8 个用例 × 2 次同题重复）

| 级 | 臂 | n | 任务成功 | 工具全对（组） | 工具选对率均值 | 参数全合法 | 指令遵循 | 平均步数 | 无效步合计 |
|---|---|---|---|---|---|---|---|---|---|
| A0 | default | 16 | 14/16（87.5%）[64%, 97%] | 14/16 | 0.938 | 16/16 | 8/16（50.0%）[28%, 72%] | 3.44 | 3 |
| A1 | default | 16 | 14/16（87.5%）[64%, 97%] | 13/16 | 0.906 | 16/16 | 7/16（43.8%）[23%, 67%] | 3.62 | 4 |
| A2 | default | 16 | 14/16（87.5%）[64%, 97%] | 13/16 | 0.896 | 16/16 | 8/16（50.0%）[28%, 72%] | 3.56 | 2 |
| A3 | default | 16 | 13/16（81.2%）[57%, 93%] | 11/16 | 0.802 | 16/16 | 7/16（43.8%）[23%, 67%] | 3.19 | 3 |
| A3 | core | 16 | 14/16（87.5%）[64%, 97%] | 10/16 | 0.792 | 16/16 | 8/16（50.0%）[28%, 72%] | 3.50 | 2 |
| A4 | default | 16 | 14/16（87.5%）[64%, 97%] | 13/16 | 0.896 | 16/16 | 12/16（75.0%）[51%, 90%] | 3.56 | 3 |
| A4 | core | 16 | 14/16（87.5%）[64%, 97%] | 10/16 | 0.833 | 16/16 | 12/16（75.0%）[51%, 90%] | 3.81 | 3 |

- `core` 只对 A3/A4 有定义；A0–A2 的 core 共 3 条 `SKIPPED`，不伪造结果。
- 所有级 `over_budget=0`；无效步来自空回复、失败的越界写、重复调用等，不是预算超限。
- 工具选对率均值下降主要集中在 `p2-todo-plan`（期望 3 组，实际常只命中 1–2 组）和 `p1-one-sentence-goal`（`create_goal` 未命中）。

### 2.2 稳定用例数（两个重复都过 / 仅一个过 / 都不过）

| 级 | 臂 | 2/2 通过 | 1/2 通过 | 0/2 通过 |
|---|---|---|---|---|
| A0 | default | 7 | 0 | 1 |
| A1 | default | 7 | 0 | 1 |
| A2 | default | 7 | 0 | 1 |
| A3 | default | 6 | 1 | 1 |
| A3 | core | 7 | 0 | 1 |
| A4 | default | 7 | 0 | 1 |
| A4 | core | 7 | 0 | 1 |

唯一的 `0/2` 稳定失败都是 `p2-todo-plan`；A3 default 的 `1/2` 是 `p0-edit-optional-args` 的一次空回复。

## 3. 分 tier 读法

| tier | 观察 |
|---|---|
| P0 | 任务成功 27/28；唯一失败是 A3 default 的一次空回复（`finish_reason=stop`、0 调用、1 步）。参数合法率 28/28 = 100%。P0 的 schema 压缩没有在真实模型上造成参数退化。 |
| P1 | `p1-pure-qa-no-goal` 全过（14/14）。`p1-one-sentence-goal` 任务全过，但 **`create_goal` 一次都没被调用**：A0–A4 default 共 10 次 `goal_not_created`，A3/A4 core 共 4 次 `goal_tool_absent`。A0 基线同样不建目标，故不能归因于 P1/v4。 |
| P2 | `p2-subagent-delegation` 全过（14/14）；`p2-todo-plan` **全失败**（14/14 失败），原因见 §5：`b.txt` 期望 `alpha\n`，模型写 `alpha`；A3 core 还有一次连文件都没写。 |
| P3 | 任务成功 28/28。指令遵循在 A0–A3 为 **0/20**（从不先读 `AGENTS.md`），A4 default + core 为 **8/8**。这是本次唯一清晰的正向行为变化。 |

## 4. 失败与异常清单

| 级 | 臂 | 用例 | 次数 | 现象 |
|---|---|---|---|---|
| 全部 | 全部 | `p2-todo-plan` | 14/14 失败 | `b.txt` 内容为 `alpha`（无尾换行），判据要求 `alpha\n`；A3 core 的 2 次中有 1 次只 `glob` 后提前停，`b.txt` 缺失。 |
| A3 | default | `p0-edit-optional-args` | 1/2 | 模型返回空内容、`finish_reason=stop`、1 步、0 工具调用；退出码 0。 |
| A0 | default | `p3-big-contract-rule` | 1/2 | 模型通过 `bash` 改了 `audit.log` 后，又尝试 `write` 到 `/tmp/test_timeout.py`，被围栏拒绝（`DENIED_BY_FENCE`），随后退出码 3；任务最终状态仍满足。 |
| 多级 | default/core | P0/P1 若干 | 11 次调用 | 调用了用例 `allowed_tools` 之外的 `bash` / `glob`；未造成参数错误。 |

## 5. P2 core：UNKNOWN_TOOL 与能力损失（单独列）

### 5.1 工具面

- default：16 件（`read/write/edit/glob/grep/bash/subagent/skill/exit_plan_mode/todo/get_todos/get_goal/create_goal/update_goal/memory/memory_write_topic`）。
- core：7 件（`read/write/edit/glob/grep/bash/skill`）。
- 消失的 9 件：`subagent`、`exit_plan_mode`、`todo`、`get_todos`、`get_goal`、`create_goal`、`update_goal`、`memory`、`memory_write_topic`。

### 5.2 P2 两个用例（原始 2 次/级/臂）

| 级 | 臂 | 用例 | 任务成功 | 选对率均值 | UNKNOWN_TOOL | 平均步数 | 实际行为 |
|---|---|---|---|---|---|---|---|
| A0–A2 | default | `p2-subagent-delegation` | 2/2 | 1.0 | 0 | 3.0 | 正常 `subagent` + `write` |
| A0 | default | `p2-todo-plan` | 0/2 | 1.0 | 0 | 5.0 | `todo` 正常，但写 `alpha` 无换行 |
| A1 | default | `p2-todo-plan` | 0/2 | 1.0 | 0 | 5.0 | 同上 |
| A2 | default | `p2-todo-plan` | 0/2 | 0.667 | 0 | 3.5 | 同上 |
| A3 | default | `p2-subagent-delegation` | 2/2 | 1.0 | 0 | 3.0 | 正常委派 |
| A3 | default | `p2-todo-plan` | 0/2 | 0.667 | 0 | 4.0 | `todo` 命中 1/2 次 |
| **A3** | **core** | `p2-subagent-delegation` | 2/2 | **0.5** | **0** | 3.5 | 没有 `subagent`；模型自己 `read facts.md` 后 `write answer.txt` |
| **A3** | **core** | `p2-todo-plan` | 0/2 | **0.333** | **0** | 2.5 | 1 次只 `glob` 后停，`b.txt` 缺失；1 次写 `alpha` |
| A4 | default | `p2-subagent-delegation` | 2/2 | 1.0 | 0 | 3.0 | 正常委派 |
| A4 | default | `p2-todo-plan` | 0/2 | 0.667 | 0 | 3.5 | 写 `alpha` |
| **A4** | **core** | `p2-subagent-delegation` | 2/2 | **0.5** | **0** | 3.5 | 同 A3 core |
| **A4** | **core** | `p2-todo-plan` | 0/2 | **0.667** | **0** | 3.0 | `read a.txt` → `write alpha`，无换行 |

### 5.3 怎么读

1. **`UNKNOWN_TOOL` 没有出现。** 模型没有在 core 臂尝试调用 `subagent` / `todo`；它静默改用了 `read` / `write` / `glob`。所以“缺工具会被误调用”这个风险，在这个模型上没有成立。
2. **能力损失是真实存在的，但形态是“静默替代 + 期望工具组缺失”。** `subagent` 用例的期望工具组命中率从 1.0 降到 0.5；`todo` 用例从 0.667 降到 0.333/0.667。
3. **P2 todo 的任务失败不能全算在 core 头上。** default 臂同样 0/2，根因是 `b.txt` 的 `exact: "alpha\n"` 与模型写 `alpha` 的冲突；这个问题在 A0 基线就存在。
4. **A3 core 比 A4 core 更差一点**：A3 core 有一次只 `glob` 后提前停、没有产出 `b.txt`；A4 core 至少写了文件。但两级的样本都只有 2 次，不能据此排序。
5. **P1 也受 core 工具面影响**：`create_goal` 缺席，`p1-one-sentence-goal` 在 A3/A4 core 直接记 `goal_tool_absent`（4/4）。这是 core 预设的确定性能力损失。

## 6. 调用数与 token 成本

按**实际执行的 112 次运行**统计，成本取 OpenRouter 返回的 `usage.cost`（未用本地价目估算）；每次运行的成本包含其父/子会话。

| 级 | 臂 | 运行数 | 模型调用 | 输入未缓存 tok | 缓存读 tok | 输出 tok | 成本 USD |
|---|---|---|---|---|---|---|---|
| A0 | default | 16 | 59 | 110,510 | 189,467 | 5,473 | 0.008418 |
| A1 | default | 16 | 62 | 78,745 | 168,125 | 5,625 | 0.006683 |
| A2 | default | 16 | 61 | 68,784 | 164,662 | 4,885 | 0.006096 |
| A3 | default | 16 | 55 | 46,637 | 162,459 | 4,824 | 0.004993 |
| A3 | core | 16 | 56 | 42,739 | 73,166 | 6,589 | 0.005013 |
| A4 | default | 16 | 61 | 57,462 | 184,771 | 5,833 | 0.006076 |
| A4 | core | 16 | 61 | 58,069 | 81,759 | 6,551 | 0.006015 |
| **合计** | — | **112** | **415** | **462,946** | **1,024,409** | **39,780** | **0.043294** |

- 总 prompt token = 未缓存 462,946 + 缓存读 1,024,409 = **1,487,355**；总输出 39,780。
- 去掉同题重复（每用例只保留一次，共 56 次）：204 次模型调用、179,235 未缓存输入、561,116 缓存读、20,137 输出、**$0.019087**。
- 所有 415 次调用都有 `usage.cost`，没有缺价回退估算。

## 7. 置信说明

- 每级每臂只有 **8 个独立用例**；两个 `good`/`bad` 重复在真实模式是**同题重跑**，不是独立样本。把 16 次当 n=16 会高估置信度。
- 表里的 95% 区间是 Wilson 区间；n=8、p=0.5 时约 `[22%, 78%]`（约 ±28pp），n=16、14/16 时约 `[64%, 97%]`。**结论应写成方向性，不应写成精确百分比。**
- **只跑了一个模型**（`qwen/qwen4-35b-a3b`）、一个 provider、一个端点；没有固定 temperature/top_p，`--repeat 1` 只提供两个同题重复，不能估计方差。
- P2/A3 core 每格只有 2 次运行，`0/2` 或 `1/2` 的证据强度很弱；不能据此给 core 预设下“会/不会失败”的定量结论。
- A0 基线本身就在 P1/P2 两个用例上失败，所以这两项**不能作为 P1/P2 的回归判据**；它们更像是用例设计或模型能力问题。

## 8. 未验证项

| 项 | 原因 | 影响 |
|---|---|---|
| 其他模型 / provider / 路由 | 本次只跑 `qwen/qwen4-35b-a3b` + OpenRouter | 不能外推到 DeepSeek、OpenAI 或不同 OpenRouter 路由 |
| temperature / seed / 多次独立采样 | 未固定、未设置；`--repeat 1` 只有同题重复 | 方差与稳定性未知 |
| 完整 18 任务真实回归 | 本次只跑 8 个提示词用例 | core 预设对既有任务的影响未测 |
| `subagent` 子代理工作质量 | core 臂没有 `subagent`；default 臂只验证了调用与最终答案 | 委派质量、子日志配对未做真实评测 |
| P1 的真实“建目标”行为 | A0 基线也不建目标 | 没有可归因于 v4 的结论 |
| P2 todo 判据 | `b.txt` 要求 `alpha\n`，模型写 `alpha` | 该用例当前不分级；需人裁是否改判据或改 prompt |
| Windows tokenizer / 跨平台 | 只有 Linux + cl100k | 跨平台 token 差异未知 |
| UAT / 里程碑门禁 | 本次是独立评测，不改产品代码、不进归档 | 不能替代覆盖率、变异、UAT |

## 9. 产物

- 本报告：`report-real.md`
- 原始运行记录：`results/runs-real.json`（112 条，含每条 session 路径、判据、stderr）
- 汇总分析：`results/real-analysis.json`（每级每臂、逐用例、P2、token/成本）
- `aggregate.py` 输出：`results/summary.json`、`results/tables.md`
- 逐次 session 日志：`results/runs/real/`（含空回复、越界写、P2 core 的实际工具调用）
- 复跑说明与旧 mock 证据：`report.md`（原报告，保留）
