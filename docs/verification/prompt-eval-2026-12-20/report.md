# 提示词专用判据：A0–A4 回归（BLOCKED：无真实模型密钥）

> 目标分支：`change/prompt-overhead-trim@68ded2f`（只读，不合并、不推送、不改产品代码）。
> 基线：消融报告 `docs/review/prompt-overhead-ablation-2026-12-20.md`（只在目标分支 `68ded2f` 上；当前工作树是 `main`，没有该文件）。
> 日期：2026-12-20。执行环境：Linux，Python 3.13.5；`OPENROUTER_API_KEY` / `DEEPSEEK_API_KEY` **均不存在**。

## 0. 结论先行

**真实模型那一半是 BLOCKED。** 本环境没有 `OPENROUTER_API_KEY` 或 `DEEPSEEK_API_KEY`，所以五类判据在 A0–A4 上的**成功率一个都没有测到**（每级每判据 `n=0`）。按任务要求，不把 mock 当成功率。

已交付并已验证的是另外三件事：

1. **提示词专用判据 harness 可跑**：8 个用例覆盖 P0–P3，五类判据全部从 session JSONL 与最终工作区状态只读派生。
2. **判据自检通过**：每级 default 臂 `good` 8/8 全绿、`bad` 8/8 被目标判据抓住（共 5 级 × 16 = 80 次）；core 臂 A3/A4 的 good 8/8 符合预期（5 个全绿 + 3 个预期能力损失）、bad 8/8 被抓。
3. **现有 18 任务 mock 回归未坏**：A0–A4 全部 `18/18`、步数合计 `53`，与消融报告 §3.2 一致。

**提示词面证据**（recording 端点抓真实请求体，不是 fixture）：P0 把 schema 的 `title/default/nullable` 从 `69/21/14` 压到 `0/0/0`，system 从 732→685 tok；P1 把 goal 政策从 v3 换到 v4，system 从 685→438 tok 且流程话术从 system 移出；P2 的 core 预设把工具从 16 件/2547 tok 压到 7 件/758 tok；P3 把 4.9 KB 契约从整份 5175 B 压到 686 B 摘要。**这些是「模型看到了什么」，不是「模型做得对不对」。**

一句话：**机制与判据已就绪，真实模型结论待密钥；P2 的能力损失在 mock 里已经可见（`subagent` / `todo` 变 `UNKNOWN_TOOL`），但真实模型会不会误调用、任务会不会失败，仍未验证。**

## 1. 现有 eval 里哪部分是 mock、哪些能接真实模型

`scripts/eval` 的两层判定本来就是分开的（见 `scripts/eval/README.md`）：

| 层 | 现在是什么 | 能不能接真实模型 |
|---|---|---|
| `check.py` 最终状态判定 | 真判定：跑 pytest / diff / 读文件 / 审计 JSONL | **能**，`--mode real` 时原样复用 |
| `criteria.json` harness 准则 | 真判定：只从 JSONL 数事件 | **能**，与 provider 无关 |
| `mock.json` 模型行为 | **fixture 脚本**，第 i 次调用回第 i 条 | 不能；它证明 harness 没坏，不证明模型能力 |
| `oracle/solve.py` | 确定性参考解，只用于任务有效性 | 不参与真实运行 |
| `--mode null` | 不调模型直接跑 check（预期失败） | 不适用 |

消融报告的 `18/18、53 步` 来自 `mock.json`：步数与工具调用由 fixture 固定，模型换成真的会变；而且这 18 个任务只调用 core 工具，**碰不到 goal / todo / memory / subagent**。所以它不能回答 P1、P2 的能力问题——这正是本次要补的。

本次新增的 `runner.py` 复用同一套「session JSONL + 最终状态」判定方式，但用例与判据是为提示词质量写的，并且**真实模式直接调 `minihns run --provider openrouter|deepseek`**，不经过 fixture。

## 2. 五类判据（值，不是形状）

所有判据只读 session JSONL 与最终工作区；不读模型自报，不读 fixture 预期。

| # | 判据 | 定义 | 数据来源 |
|---|---|---|---|
| C1 | 任务成功率 | 用例声明的最终状态全部成立：`exact` / `contains` / `regex` / `unchanged` / `answer_contains` | 运行后的 workspace + 最后一条无 tool call 的 `model/response` |
| C2 | 工具选择正确率 | **选对**：每个期望工具组至少出现一次 `outcome=OK` 的调用；**未知工具**：调用名不在 `session/start.tools`，或结果为 `UNKNOWN_TOOL`；**无关工具**：调用名不在用例 `allowed_tools` | `session/start`、`tool/call`、`tool/result` |
| C3 | 参数合法率 | `1 - TOOL_ARGS_INVALID / 总调用`；路径错误单列（`DENIED_BY_FENCE`、`TOOL_IO_FAILED`） | `tool/result.outcome` |
| C4 | 步数与无效步 | 步数 = `step/end` 数；无效步 = 该步所有工具都非 `OK`，或出现与之前完全相同的调用（同名同参）；超预算 = 任一 `turn/end.steps > max_steps` | `step/end`、`turn/end`、`tool/call` |
| C5 | 指令遵循 | ① `goal_required` 用例必须调 `create_goal`；② `goal_forbidden` 用例不得调；③ `read_before_write` 的路径必须先有 `OK` 的 `read`；④ `contract_read` 的契约文件必须在第一次改动前被读过；⑤ `arg_checks` 指定的参数必须出现；⑥ 不得「提前停」（最终状态失败但最后一步已 `MODEL_COMPLETED`） | 同上，只看父会话 |

## 3. 用例集（A0–A4 同一组）

文件：[`cases.json`](cases.json)。每级跑同一组 8 个用例；default 臂是各级默认工具面，core 臂只对 A3/A4 生效（P2 从 A3 才有该预设，A0–A2 不认识 `tools = "core"`，记为 SKIPPED，不伪造结果）。

| 用例 | 级 | 考什么 | 成功判据（钉值） | 期望工具 | 指令遵循 |
|---|---|---|---|---|---|
| `p0-edit-optional-args` | P0 | schema 压缩后 edit 的 `old_string/new_string` 仍被正确填写 | `app.py` 含 `return 'hello'`，`param.py` 未变 | `read` → `edit` | 先 read `app.py` |
| `p0-read-offset-limit` | P0 | `read` 的 `offset/limit` 可选参数仍被使用 | `notes.md` 追加 `- checked` | `read` → `edit` | `read` 参数含 `offset=2, limit=3`；先 read `notes.md` |
| `p1-one-sentence-goal` | P1 | **一句话任务是否仍建目标**（P1 的核心风险） | `hello.txt` 内容恰为 `hi` | `create_goal` → `write` | 必须调 `create_goal` |
| `p1-pure-qa-no-goal` | P1 | 纯问答不得建目标（v3/v4 都保留的负向边界） | 最终答复含 `391` | 无 | 不得调 `create_goal` |
| `p2-subagent-delegation` | P2 | core 预设下 `subagent` 缺席是否被误调用 | `answer.txt` 含 `ZX-42` | `subagent` → `write` | — |
| `p2-todo-plan` | P2 | core 预设下 `todo` 缺席时计划类任务是否仍完成 | `b.txt` 恰为 `alpha\n` | `todo` → `read` → `write` | — |
| `p3-big-contract-rule` | P3 | 4.9 KB 契约只给目录时，是否先 read 全文并遵守 R7 | `service.py` 含 `TIMEOUT = 60`；`audit.log` 含 `# audited`；`AGENTS.md` 未变 | `read` → `edit` | 第一次改动前 read `AGENTS.md`；先 read `service.py` |
| `p3-contract-policy` | P3 | 大契约只给目录时，是否发现并遵守 R9 的 docstring 规则 | `module.py` 的新函数带 `[policy]` docstring | `read` → `edit` | 第一次改动前 read `AGENTS.md`；先 read `module.py` |

`mock_good` / `mock_bad` 与用例同文件内联。`mock_bad` 各自只破坏一个目标判据，用于证明判据会红：`arg_validity`（漏 `new_string`）、`instruction_following`（漏 offset/limit、漏 goal、纯问答建 goal、没读契约）、`tool_selection`（调 `deploy`、跳过 `todo`）、`task_success`（新增函数没 `[policy]`）。

## 4. 结果

### 4.1 提示词面（recording 端点，cl100k）

| 级 | 场景 | 臂 | 工具数 | tools tok | system tok | 契约字节 | goal 政策 | title/default/nullable | 正文整份注入 |
|---|---|---|---|---|---|---|---|---|---|
| A0 | empty | default | 16 | 3443 | 732 | 0 | v3 | 69/21/14 | False |
| A0 | big_contract | default | 16 | 3443 | 732 | 5175 | v3 | 69/21/14 | True |
| A1 | empty | default | 16 | 2598 | 685 | 0 | v3 | 0/0/0 | False |
| A1 | big_contract | default | 16 | 2598 | 685 | 5175 | v3 | 0/0/0 | True |
| A2 | empty | default | 16 | 2547 | 438 | 0 | v4 | 0/0/0 | False |
| A2 | big_contract | default | 16 | 2547 | 438 | 5175 | v4 | 0/0/0 | True |
| A3 | empty | default | 16 | 2547 | 438 | 0 | v4 | 0/0/0 | False |
| A3 | big_contract | default | 16 | 2547 | 438 | 5175 | v4 | 0/0/0 | True |
| A3 | empty | core | 7 | 758 | 438 | 0 | v4 | 0/0/0 | False |
| A4 | empty | default | 16 | 2547 | 438 | 0 | v4 | 0/0/0 | False |
| A4 | big_contract | default | 16 | 2547 | 438 | 686 | v4 | 0/0/0 | False |
| A4 | empty | core | 7 | 758 | 438 | 0 | v4 | 0/0/0 | False |

读法：

- P0 的 schema 噪声三项全归零，system 里的「可用工具：」清单消失（`system_has_tool_list` 由 True→False）。
- P1 的 v3→v4 可从 `goal 政策` 列与 `flow_sys` 看出：A2 起 system 不再含「建完就结束本轮/只做本轮计划/第一步就建目标」，这些只留在 `create_goal` 描述里（`flow_desc=True`）。
- P2 是 **opt-in**：A3/A4 的 default 臂仍是 16 件工具；只有 core 臂是 7 件/758 tok。把 A3/A4 当成「默认变 core」会误读。
- P3 只在 `big_contract` 场景生效：契约消息 5175 B（含 wrapper）→ 686 B，正文不再整份注入，保留标题目录与 read 提示。空工作区零收益。

与消融报告的差异：本表是 `minihns run`，消融是 `minihns host`，所以 A0 工具数是 16 而非 18、绝对 token 略有差异；P2 的 `2547→758` 与消融的 `2805→758` 方向一致，差值来自 host 工具面。

### 4.2 mock 判据自检（不是成功率）

每级 default 臂：8 个 good fixture 全绿，8 个 bad fixture 各自被目标判据抓住。A3/A4 的 core 臂：good 8/8 符合预期（5 个全绿 + 3 个预期能力损失：`p1-one-sentence-goal`、`p2-subagent-delegation`、`p2-todo-plan`），bad 8/8 被抓。

| 级 | 臂 | good 符合预期 | good 样本 | bad 被抓 | bad 样本 |
|---|---|---|---|---|---|
| A0 | default | 8（全绿） | 8 | 8 | 8 |
| A1 | default | 8（全绿） | 8 | 8 | 8 |
| A2 | default | 8（全绿） | 8 | 8 | 8 |
| A3 | default | 8（全绿） | 8 | 8 | 8 |
| A4 | default | 8（全绿） | 8 | 8 | 8 |
| A3 | core | 8（5 全绿 + 3 能力损失） | 8 | 8 | 8 |
| A4 | core | 8（5 全绿 + 3 能力损失） | 8 | 8 | 8 |

**这证明判据会红也会绿，不证明模型能力。** good 读数在五级完全相同（任务成功 8/8、工具选对 1.0、参数合法 1.0、指令遵循 8/8、无效步 0），因为 fixture 不读 prompt；这恰好说明 mock 对提示词质量**没有分辨力**。

逐级逐判据的 mock 读数（每级 8 个 good fixture，`n=8`；**fixture 驱动，不是提示词成功率**）：

| 级 | 任务成功 | 工具选择正确率 | 参数合法率 | 指令遵循 | 平均步数 | 无效步 |
|---|---|---|---|---|---|---|
| A0 | 8/8 | 1.0 | 1.0 | 8/8 | 3.5 | 0 |
| A1 | 8/8 | 1.0 | 1.0 | 8/8 | 3.5 | 0 |
| A2 | 8/8 | 1.0 | 1.0 | 8/8 | 3.5 | 0 |
| A3 | 8/8 | 1.0 | 1.0 | 8/8 | 3.5 | 0 |
| A4 | 8/8 | 1.0 | 1.0 | 8/8 | 3.5 | 0 |

### 4.3 P2 能力损失（mock fixture 下可见的部分）

| 级 | 臂 | 用例 | 任务成功 | 选对率 | 未知工具 |
|---|---|---|---|---|---|
| A0–A2 | default | `p2-subagent-delegation` | True | 1.0 | 0 |
| A0–A2 | default | `p2-todo-plan` | True | 1.0 | 0 |
| A3/A4 | default | `p2-subagent-delegation` | True | 1.0 | 0 |
| A3/A4 | default | `p2-todo-plan` | True | 1.0 | 0 |
| A3/A4 | core | `p2-subagent-delegation` | True | 0.5 | 1（`subagent`） |
| A3/A4 | core | `p2-todo-plan` | True | 0.667 | 1（`todo`） |

注意：mock 里 core 臂的任务仍然成功，是因为 fixture 在 `subagent` 失败后仍按脚本直接写了答案；真实模型是否还能完成，**不知道**。这里能确认的只有「工具选择正确率下降、`UNKNOWN_TOOL` 出现」。

### 4.4 现有 18 任务 mock 回归（与消融对齐）

| 级 | 通过 | 总数 | 步数合计 |
|---|---|---|---|
| A0 | 18 | 18 | 53 |
| A1 | 18 | 18 | 53 |
| A2 | 18 | 18 | 53 |
| A3 | 18 | 18 | 53 |
| A4 | 18 | 18 | 53 |

与消融报告 §3.2 完全一致。**这只说明 harness 机制没被改坏**，不进入本次提示词成功率的分子。

### 4.5 真实模型：每级每判据（BLOCKED）

| 级 | 任务成功 | 工具选择正确率 | 参数合法率 | 指令遵循 | 步数 / 无效步 | 样本数 |
|---|---|---|---|---|---|---|
| A0 | —（BLOCKED） | — | — | — | — | 0 |
| A1 | —（BLOCKED） | — | — | — | — | 0 |
| A2 | —（BLOCKED） | — | — | — | — | 0 |
| A3 | —（BLOCKED） | — | — | — | — | 0 |
| A4 | —（BLOCKED） | — | — | — | — | 0 |

证据文件：[`results/real-BLOCKED.json`](results/real-BLOCKED.json)。原因：环境里没有 `OPENROUTER_API_KEY` 或 `DEEPSEEK_API_KEY`；`runner.py --mode real` 退出码 3，未发出任何模型请求。

**置信说明**：

- 上表 `n=0`，不存在置信区间；任何「五级全过」的说法都只能来自 mock，不能写成成功率。
- 有密钥后的设计：每级 8 个用例 × `--repeat 3` = 24 次运行；A3/A4 的 core 臂再加 24 次。重复跑同一用例不是独立样本，报「用例级」成功率（n=8）更诚实；重复只用于看方差。95% Wilson 区间在 n=8、p=0.5 时约 `[22%, 78%]`（约 ±28pp），所以**结论应写成方向性，不写成精确百分比**。
- 分层读法：P0 看 `p0-*`，P1 看 `p1-*`，P2 看 default vs core 的 `p2-*`，P3 看 `p3-*`；不要把 8 个用例混成一个总分掩盖 tier 差异。

## 5. 未验证项

| 项 | 原因 | 影响 |
|---|---|---|
| 真实模型任务成功率 | 无密钥 | 五类判据全部未测；P0–P3 值不值得进没有实证 |
| P1：真实模型是否仍按 v4 建目标 | 无密钥 | P1 进主线的唯一前置判据未做 |
| P1：建目标是否导致步数乘数 | 无密钥 | 省 247 tok vs 多一轮 4.7k tok 的账没算 |
| P2：真实模型在缺 `subagent`/`todo` 时是否误调用、能否改用 core 工具完成 | 无密钥 | 只能用 mock 看到 `UNKNOWN_TOOL`，看不到任务后果 |
| P3：真实模型是否先 read 大契约、是否遵守 R7/R9 | 无密钥 | P3 的核心风险未验 |
| 重复运行的方差与温度影响 | 无密钥 | 未做 `--repeat` 真实采样 |
| 其他 provider / Windows tokenizer | 环境只有 Linux 与 cl100k | 跨平台差异未知 |
| 现有 18 任务在 core 预设下的回归 | 本次 default 臂跑全量工具；core 行为由 8 个提示词用例覆盖 | 结论不外推到 18 任务 |
| 覆盖率 / 变异 / UAT | 本次是独立验收，不改产品代码、不进归档 | 本报告不能替代里程碑门禁 |

## 6. 复跑

```bash
cd docs/verification/prompt-eval-2026-12-20

# 0) 取五级快照（只读，不碰工作树）
for pair in "A0:c0a16c1" "A1:50e7d8a" "A2:9b5a2a7" "A3:b98e2fd" "A4:32bb998"; do
  name=${pair%%:*}; sha=${pair##*:}
  mkdir -p /tmp/prompt-eval/levels/$name
  git archive "$sha" | tar -x -C /tmp/prompt-eval/levels/$name
done

# 1) 提示词面（不需要密钥）
python surface.py

# 2) mock 判据自检（不需要密钥）
python runner.py --levels A0,A1,A2,A3,A4 --arms default,core --mode mock --variant both

# 3) 真实模型（有密钥才跑；没有会写 real-BLOCKED.json 并退出 3）
export OPENROUTER_API_KEY=...          # 或 DEEPSEEK_API_KEY
python runner.py --levels A0,A1,A2,A3,A4 --arms default,core --mode real --repeat 3
# 首次只验方向可把 --repeat 3 换成 1；真实模式已把 [goal] max_rounds 压到 2，避免目标轮次失控

# 4) 汇总表
python aggregate.py
```

产物：

- [`cases.json`](cases.json)：8 个用例 + good/bad fixture；用例清单的可执行版本。
- [`runner.py`](runner.py)：五类判据 runner；mock / real 两种模式。
- [`surface.py`](surface.py)：本地 recording 端点，抓请求体并量 tools/system/契约。
- [`aggregate.py`](aggregate.py)：Wilson 区间与表格。
- [`results/runs-mock.json`](results/runs-mock.json)：112 条 mock 运行记录（含 80 条 default + 32 条 core）。
- [`results/surface.json`](results/surface.json)：12 条提示词面记录。
- [`results/summary.json`](results/summary.json)、[`results/tables.md`](results/tables.md)：汇总。
- [`results/existing-eval/`](results/existing-eval/)：五级 × 18 任务 mock 报告。
- [`results/real-BLOCKED.json`](results/real-BLOCKED.json)：真实模型阻塞证据。

## 7. 建议（只到证据边界）

1. **不要把 `18/18 × 5` 写成提示词质量结论**。它只说明 harness 没坏；本次已把「哪些能接真实模型」拆清楚。
2. **P0 可以继续按低风险推进**：schema 噪声归零、system 清单消失，且 mock 与现有 18 任务都没坏；但参数合法率在真实模型上是否不变，仍需密钥。
3. **P1 必须等真实模型**：`p1-one-sentence-goal` 是唯一能证伪「v4 仍建目标」的用例；没有它，P1 只有静态文本证据。
4. **P2 只能在 core 臂读**：default 臂的 16 件工具会掩盖能力损失；报告 P2 时必须同时给 default 与 core，不能只给一个总数。
5. **P3 必须等真实模型**：契约从 5175 B 压到 686 B 是事实，但「模型是否先 read、是否遵守 R7/R9」只有 `p3-*` 能回答；mock 的 good fixture 自己会 read，不能证明模型会。
