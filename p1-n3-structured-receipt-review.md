# 只读调研：P1（goal 政策 v4）/ N3（明文字段 vs 随记录）/ structured-receipt（eff6788 冲突）

- 取数日期：2026-12-21（Asia/Shanghai）。
- 只读声明：**未改工作区代码、未建/删受版本控制的分支、未提交、未推送、未开 PR、未评论**。为读提交，只在 `/tmp` 做了只读克隆与 `git fetch`（`/tmp/mh-ro`、`/tmp/n3-ro`）。
- 工作区实况：`/workspace/mini-harness-emwm35sm` 的 `main` = `dd45448`，`git log --all --oneline` 只有 **1 条**（实测），所以 `9b5a2a7` / `669988d` / `eff6788` 等提交不在本工作区历史里，需从远端只读取证。
- 证据标注：`measured` = 本次实测（`git` 命令、文件原文、远端 ref）；`inferred` = 由实测推出；`guess` = 未验证推测。原文引用一律照抄，不改标点。

## 0. 结论先行

| 项 | 结论 | 证据强度 |
|---|---|---|
| A. P0/P1/P3 是什么 | **同一消融实验的累积档位**：A0 基线 → A1=P0 → A2=P0+P1 → A3=A2+P2 → A4=A3+P3。既不是三份并列变体，也不是三个运行时「层」。 | measured（消融报告 §1） |
| A. P1 可合主线？ | **未达门槛**。唯一被数据支持的是 token/成本下降；行为面（任务成功率、指令遵循）与基线持平，P1 专属判据（真实模型仍建目标）在默认模型上不成立、且基线本来就不建目标，无法归因。另缺 OpenSpec change、覆盖率地板、UAT、变异、独立验收。 | measured + inferred |
| B. N3 问题已回答？ | **实现层已回答，决策/流程层未结清**。`669988d` 选了「随记录」并在远端存在、独立验收 5 项 PASS；但「payload 明文字段」那条被宿主 400 封死（只能改内核），且该提交不在 `exp`、未走 OpenSpec，验收报告自述「不构成合入 `main` 的发布门禁通过」。 | measured |
| C. structured-receipt 旧账 | **「取哪版」已结清**：`eff6788` 版进 `exp`，R1 的「PASS」patch 作废。**Phase 1 收口只做了「显式标未验证」**，没有补证据；但 2026-12-21 13:07 的 R2d 已补上 `PROVIDER_ERROR` 证据，文档改「完成」。现在的旧账是 **tasks/CURRENT 记录滞后 + change 未归档**，不是证据缺口。 | measured |

---

## A. P1（`9b5a2a7`）与 P0/P3 的关系与性能

### A.1 三者各自是什么

原文（`docs/review/prompt-overhead-ablation-2026-12-20.md:26` @ `change/prompt-overhead-trim@68ded2f`）：

```text
| 代码 | 每级一个 commit：`50e7d8a` P0 / `9b5a2a7` P1 / `b98e2fd` P2 / `32bb998` P3；A0=`c0a16c1` |
```

原文（同文件 `:14`）：

```text
| A2 | P0+P1 | 14,004 | −26.3% | 1819 passed | **值得进**（附一条真实端点判据） |
```

因此关系是（measured）：

| 档位 | 组成 | 含义 |
|---|---|---|
| A0 | `c0a16c1` | 基线（nightly-2026-12-20） |
| A1 | `50e7d8a` | **P0**：纯机械压缩工具 schema + 删系统提示里的工具名清单 |
| A2 | `50e7d8a` + `9b5a2a7` | **P0 + P1**：P1 是 goal 政策 v3→v4 与 memory 描述收敛 |
| A3 | A2 + `b98e2fd` | 再加 **P2**：`tools = "core"` 预设（opt-in，默认不变） |
| A4 | A3 + `32bb998` | 再加 **P3**：工作区契约 >4 KiB 只注入标题目录与按需 read |

关键口径（measured，均出自同一报告）：

- P1 的评测读数 **只能读 A2**，A2 已包含 P0；不能把 A2 的收益全算给 P1。
- P3 的评测读数 **只能读 A4**，A4 已包含 P0+P1+P2；P3 只改 `contracts.py`，与 P0/P1 无文件重叠，但它的提交父是 P2，且「P3 的 0/20→8/8」是 A4 这个组合档的读数，不能当 P3 单独效果。
- P2 是 opt-in：`A3/A4 的 default 臂仍是 16 件工具；只有 core 臂是 7 件/758 tok`（报告 §4.1 原文；measured）。

### A.2 三者差异的逐条实际 diff

用 `git diff --shortstat` 实测（只读克隆）：

| 区间 | 文件数 | 行数 | 内容 |
|---|---:|---:|---|
| A0 → P0（`c0a16c1..50e7d8a`） | 8 | +93 / −41 | `events/fold.py`、`provider/openai_compat.py`、`tools/{assistant,memory,subagent}.py` + 3 个测试 |
| P0 → P1（`50e7d8a..9b5a2a7`） | 5 | +30 / −20 | `events/fold.py`、`tools/goal.py`、`tools/memory.py` + 2 个测试 |
| P1 → P2（`9b5a2a7..b98e2fd`） | 5 | +53 / −4 | `config/{assembly,layering,load}.py` + 2 个测试 |
| P2 → P3（`b98e2fd..32bb998`） | 2 | +70 / −64 | `contracts.py` + `tests/test_contracts.py` |
| P1 → P3（含 P2，`9b5a2a7..32bb998`） | 7 | +123 / −68 | 上两者之和 |

逐条实际改动（源码 diff 摘录，均在 `change/prompt-overhead-trim` 上）：

**P0（`50e7d8a`）**

1. 新增 `_compress_schema`，wire 前递归去掉 `title` / `default`，并把 `anyOf:[X, {"type":"null"}]` 折成单分支（`src/mini_harness/provider/openai_compat.py:233-254`；调用点 `:264`）。原文注释：
   ```text
   校验仍由 pydantic 做，模型侧只留参数名、类型与 `description`。语义不变：`title`/`default`
   不参与解析，`anyOf:[X,{"type":"null"}]` 与 `X` 在 OpenAI 兼容端点里等价。
   ```
2. 受保护头部不再抄工具名清单，`protected_header` 删掉 `tool_names` 参数，`_start_facts` 不再返回工具名（`src/mini_harness/events/fold.py:142-190`）。原文注释：
   ```text
   工具名清单不在这儿：`tools` 数组已经是唯一真源（ADR-0030）。
   ```
3. 三个 args model 的类 docstring 不再进 `parameters.description`（`tools/assistant.py` 删 2 行、`tools/memory.py` 删 2 行、`tools/subagent.py` 删 5 行）。

**P1（`9b5a2a7`）**

1. `GOAL_POLICY_VERSION = "v3"` → `"v4"`（`src/mini_harness/events/fold.py:28`）；新增 `v4` 文本块（同文件 `:67-77`）。v4 全文（原文照抄）：
   ```text
   你在一个多轮循环里工作：一次输入开一轮，一轮由若干步组成，步数有上限。
   写满步数上限只是本轮结束，不是失败。若你有 create_goal 工具：目标为 active、
   已武装、还有轮次额度、没有待回答的问题，且没有连续零动作触发停滞时，
   结束本轮会自动开始下一目标轮；条件不满足时不会自动续跑。
   人输入开的轮不推进目标轮次；创建目标只是登记长任务，想分轮完成就在创建后结束本轮。
   若你有 update_goal 工具：真正完成时才调用它标 complete，不要用文字宣告代替。
   ```
   v1/v2/v3 文本保留冻结（同文件 `:30-66`），旧日志按记录的版本重算（同文件 `:173` 起）。
2. `create_goal` 描述新增一句（`src/mini_harness/tools/goal.py:191`）：
   ```text
   每个目标轮只推进一块可验收的工作，收尾用 todo 记一句进度；
   ```
   配合原有「哪怕用户只说了一句话，也别等用户吩咐流程」「建完就结束本轮、只做本轮计划」等句，形成「流程话术只有一处」。
3. `memory` 工具描述改写（`src/mini_harness/tools/memory.py:35` 起）：去掉上限数字（`上限 project 2200 / user 1375 字符`）与重复的写入时机话术，保留 `scope=project` / `user`、索引模式、`evidence ≥12 码点且只出现一次` 等语义。
4. 测试判据改写：`tests/test_context_fold.py` 把 v3 断言换成「v4 只含轮/步语义，四个流程句不在政策段」；`tests/test_goal_tools.py` 新增两句描述断言（+2 行）。

**P3（`32bb998`，与 P0/P1 无文件重叠）**

1. `CONTRACT_BUDGET = 16 * 1024` 被 `INLINE_BODY_LIMIT = 4 * 1024` 取代（`src/mini_harness/contracts.py:24`），删除旧的 `_notice` / `_truncate` / `_fits` 预算丢弃/截断路径。
2. 新增 `_outline`（`:98`）与 `_summary`（`:116`）：超过 4 KiB 的契约只给「字节数 / 行数 / 路径 / 标题目录（最多 40 条、每条 80 字符）+ 一句 read 提示」；渲染处 `:145-146` 决定整份注入还是摘要。
3. 行为变化（原文注释）：
   ```text
   小文件整份注入；超过 `INLINE_BODY_LIMIT` 的只注入标题目录、字节数与路径，正文按需 read
   ```
   并明确：全局契约（`~/.mini-harness/AGENTS.md`）超阈值也走摘要，文本里说明「它在工作区外、read 读不到」——这是**能力损失**，不是纯优化。

### A.3 P1 的改动范围与触及的行为面

| 维度 | 值 | 标注 |
|---|---|---|
| 文件 | 5 个（3 个 `src/` + 2 个 `tests/`） | measured |
| 行数 | +30 / −20 | measured |
| 行为面 1 | **新会话的系统提示**：goal 政策段 v3→v4；政策段不再含「第一步就建目标 / 建完只做本轮计划 / 每轮一块 / 纯问答不建目标」 | measured（diff + 测试） |
| 行为面 2 | **`create_goal` 工具描述**：新增「每个目标轮只推进一块」一句；流程话术集中到这里 | measured |
| 行为面 3 | **`memory` 工具描述**：删上限数字与重复时机话术 | measured |
| 行为面 4 | **日志面**：新会话 `session/start.payload.goal_policy` 记为 `"v4"`；旧日志仍按 v1/v2/v3 文本重算 | measured（`fold.py:28`、`:173`） |
| 未触及 | 无新事件类型、无工具入参 schema 改动、无协议/CLI flag 改动、无内核回合逻辑改动 | measured（diff 仅上述文件） |
| 语义声明 | 「语义保留」：v3 的「单步任务至少两轮」行为没有被削弱，只把话术搬到工具描述 | measured（报告 §4.1）+ inferred（真实模型是否照做未证） |

另：本工作区 `main` 仍是 `GOAL_POLICY_VERSION = "v3"`（实测 `grep`：`src/mini_harness/events/fold.py:28`），所以 P1 尚未进 `main`。

### A.4 现有评测数据原文

#### A.4.1 消融报告（token / pytest / mock）

原文（`docs/review/prompt-overhead-ablation-2026-12-20.md` §2.1，@`68ded2f`）：

```text
| A0 | 18 | 3,695 | 737 | 4,724 | **18,992** | 16,692 | — |
| A1 | 18 | 2,805 | 685 | 3,776 | **15,200** | 13,060 | −20.0% |
| A2 | 18 | 2,754 | 438 | 3,477 | **14,004** | 12,164 | −26.3% |
| A3 | 7 | 758 | 438 | 1,481 | **6,020** | 5,120 | −68.3% |
| A4 | 7 | 758 | 438 | 1,481 | **6,020** | 5,120 | −68.3% |
```

原文（同文件 `:89`）：

```text
`ruff check` 与 `mypy --strict` 在每级提交前都是 exit 0。**覆盖率地板与变异测试本轮未跑**（见 §6）。
```

原文（同文件 §3.2，18 任务 mock）：

```text
| A2 | 18/18 | 53 | 53 |
```

原文（同文件 `:132`、`:134`）：

```text
- P1 把「一句话也建目标、建目标那轮只做计划」从系统提示搬到 `create_goal` 描述，**语义保留**（判据钉「同一句话只有一处」），所以 v3 那套「单步任务至少两轮」的行为没有被削弱。
- 本轮没有真实密钥，**无法测真实模型是否仍按 v4 建目标**；这是 P1 进主线的唯一前置判据（见 §5）。
```

原文（同文件 `:158`，作者给的门槛）：

```text
2. **P1 进**：−6.3 个百分点、判据把「同一句话只有一处」钉住。进之前用真实端点跑一次「一句话任务」：确认模型仍会建目标、仍会分轮；不达标就回退 P1（v4 文本在版本表里，回退只改一个常量）。
```

#### A.4.2 真实模型评测（report-real）

原文（`docs/verification/prompt-eval-2026-12-20/report-real.md:11` @`2e305a5`）：

```text
- **任务成功**：A0/A1/A2/A4 各臂均为 `14/16`（87.5%）；A3 default 为 `13/16`（81.2%），差的那次是模型返回空回复（`finish_reason=stop`、0 工具调用），不是端点错误。
```

原文（同文件 `:17`）：

```text
- **P3 是唯一有清晰正向信号的级**：A0–A3 的 P3 指令遵循为 `0/20`（从不先读 `AGENTS.md`），A4 default + core 为 `8/8`；契约摘要确实改变了“先读契约”的行为。
```

原文（同文件 `:91`，P1 tier）：

```text
| P1 | `p1-pure-qa-no-goal` 全过（14/14）。`p1-one-sentence-goal` 任务全过，但 **`create_goal` 一次都没被调用**：A0–A4 default 共 10 次 `goal_not_created`，A3/A4 core 共 4 次 `goal_tool_absent`。A0 基线同样不建目标，故不能归因于 P1/v4。 |
```

原文（同文件 `:62`，A2/default 主表行）：

```text
| A2 | default | 16 | 14/16（87.5%）[64%, 97%] | 13/16 | 0.896 | 16/16 | 8/16（50.0%）[28%, 72%] | 3.56 | 2 |
```

原文（同文件 `:145`，成本）：

```text
| A2 | default | 16 | 61 | 68,784 | 164,662 | 4,885 | 0.006096 |
```

对照 A1（P0）同一表行是 `0.006683`，A0 是 `0.008418`；112 次合计 `$0.043294`（同文件 `:18`、§6）。置信口径原文（`:158`、`:160`）：

```text
- 每级每臂只有 **8 个独立用例**；两个 `good`/`bad` 重复在真实模式是**同题重跑**，不是独立样本。把 16 次当 n=16 会高估置信度。
- **只跑了一个模型**（`qwen/qwen4-35b-a3b`）、一个 provider、一个端点；没有固定 temperature/top_p，`--repeat 1` 只提供两个同题重复，不能估计方差。
```

#### A.4.3 P1 专属真实端点（R1 文档）

出处：共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d/r1-real-endpoint-20261220/patches/change/prompt-overhead-trim.patch` 内 `docs/verification/prompt-overhead-trim-p1-real-endpoint.md`。**注意**：该文档只存在于 R1 的重建 patch（提交 `4b7115c`），不在分支 head `2e305a5` 的树里（实测 `git show 2e305a5:...` 报路径不存在）；R1 清单注明原始分支记录为他人重建，重建造物不得当原提交用。

原文（该文档开头）：

```text
**状态**：**未通过（部署预设模型）**——`qwen/qwen4-35b-a3b` 5 次「一句话任务」0 次建目标；A0 对照同样 0/2，说明**不是 P1 造成的回归**，但题面判据在预设模型上不成立。`deepseek/deepseek-chat` 上判据成立（2/3；A0 对照 2/2）。
```

原文（结果表）：

```text
| A2 | `qwen/qwen4-35b-a3b` | 合并 ×3、代码 ×2 | 5 | **0** | 均为 1 | 均 `MODEL_COMPLETED` |
| A0（`c0a16c1`） | `qwen/qwen4-35b-a3b` | 代码 ×1、合并 ×1 | 2 | **0** | 均为 1 | 均 `MODEL_COMPLETED` |
| A2 | `deepseek/deepseek-chat` | 代码 ×3 | 3 | **2** | 1（未建）/ 1（未建）/ 3（建） | 2 条正常收尾；1 条在 step 8 被外层 420 s 超时截断（无 `session/end`） |
| A0 | `deepseek/deepseek-chat` | 代码 ×2 | 2 | **2** | 1 / 7 | 均 `MODEL_COMPLETED` |
```

#### A.4.4 口径核对

- 「P0 任务成功 14/16 与基线持平」：**成立**。A0=14/16，A1（P0）=14/16，A2（P1）=14/16（measured，report-real `:11`、`:62`）。
- 「P3 指令遵循 0/20→8/8」：**成立**，但分母要读清：`0/20` 是 A0 default、A1 default、A2 default、A3 default、A3 core 五条臂合计（5×4），`8/8` 是 A4 的 default + core 两臂合计（2×4），不是同一分母的前后测（measured，report-real `:17`）。
- P1 的「14/16」不是 P1 的增益：P1 专属用例 `p1-one-sentence-goal` 在 A0 基线就 `goal_not_created`（measured，`:91`）。所以正确读法是「与基线持平」，不是「P1 提升了任务成功率」。

### A.5 「可合主线」判据逐项核对

判据来源：仓库门禁（`AGENTS.md`：四道门禁 + OpenSpec change + 对齐复核 + 真实端点 + UAT + 变异 + Learning Gate + `validate --all --strict`），加上消融报告作者给 P1 的单条前置判据（`:158`）。

| # | 判据 | 有数据 / 缺数据 | 实测或缺口 | 判定 |
|---|---|---|---|---|
| 1 | 任务成功率不低于基线 | **有** | A2 14/16 = A0 14/16；n=8 独立用例，CI `[64%, 97%]` | 持平，无提升 |
| 2 | 指令遵循不低于基线 | **有** | A2 8/16 = A0 8/16；P1 专属用例在基线即失败 | 持平，且**无法归因** |
| 3 | P1 专属：真实模型仍建目标、分轮 | **有，但不通过** | qwen A2 0/5、A0 0/2；deepseek A2 2/3、A0 2/2；report-real 10 次 `goal_not_created` | **未通过 / 不可归因** |
| 4 | 回归（单测 + mock） | **部分有** | A2 全量 pytest 1819 passed；ruff / mypy exit 0；18 任务 mock 18/18；112 次真实运行 `UNKNOWN_TOOL=0`、参数合法 16/16 | 部分成立 |
| 5 | 覆盖率地板（94%） | **缺** | 报告原文「覆盖率地板与变异测试本轮未跑」 | 缺 |
| 6 | 变异测试 | **缺** | 同上；「判据强度只有新加的单测背书」 | 缺 |
| 7 | UAT（独立代理） | **缺** | 报告原文「UAT / 独立代理验收：未进入归档流程」 | 缺 |
| 8 | OpenSpec change（proposal/spec/design/tasks） | **缺** | 分支 `openspec/changes/` 只有 10 个既有 change，无 prompt/overhead 相关；`git ls-remote` 也只有 `change/prompt-overhead-trim` 一支 | 缺 |
| 9 | 对齐复核 / code-review 两轴 | **缺** | 未检索到 `prompt-overhead-trim` 的 dsh-review 或 code-review 产物 | 缺 |
| 10 | 成本 / token | **有** | 四轮 15,200→14,004（A1→A2，−7.9%）；system 685→438 tok/轮（−247）；真实成本 A1 `$0.006683`→A2 `$0.006096`（−8.8%） | 唯一明确正收益 |
| 11 | 延迟 | **缺** | 未测 wall-clock；只有平均步数 3.62→3.56（噪声级） | 缺 |
| 12 | 跨模型 / 方差 | **缺** | 只跑 qwen 一个模型、一个 provider；`--repeat 1` 同题重复，不估方差 | 缺 |

**结论（inferred）**：按仓库门槛，P1 **不可合主线**。若只看「性能」，它是「省 token、行为不变」；但「行为不变」目前只到「没观察到变坏」，且 P1 想证明的那条（v4 仍会让模型建目标）没有成立——默认模型上 0/5，基线也 0/2，deepseek 上 2/3 对基线 2/2。最多可作 `simplified` 进实验分支，不能作为已验收的主线变更。

### A.6 缺数据清单（单列）

1. 覆盖率地板 94%（未跑）。
2. 变异测试一轮（未跑）。
3. 独立 UAT（未跑）。
4. OpenSpec change 全套（propose / specs / design / tasks / 归档）。
5. 对齐复核（六项 + DSH 十项）与两轴 code-review。
6. 延迟 / wall-clock（完全未测）。
7. 多模型、多 provider、固定温度/种子的方差（只 qwen 一个模型）。
8. 完整 18 任务的真实模型回归（只跑了 8 个提示词用例）。
9. P1 的「建目标 + 分轮」在默认部署模型上的正证据（当前是 0/5 与 0/2）。

### A.7 用户要审什么

**P1 是否只按「省 token、行为持平」作为实验性优化保留在 `change/prompt-overhead-trim`，而不进入主线，直到补齐 OpenSpec change、覆盖率、UAT、变异与「真实模型仍建目标」的正证据？**

---

## B. N3 字段旧账：「明文字段还是随记录」

### B.1 当时的选项原文

原始任务句（团队知识「每日交接 2026-12-20 夜」；仓内与共享盘均无该文件，前一份调研 `decision-quotes.md:14` 已用全盘 grep 证实）：

```text
待决：P1 进主线？N3 明文字段还是随记录？structured-receipt 取哪版？credentials 两份留哪份？
```

两条路各自的原句（`n3-reasoning-effort-2026-12-20/HANDOFF.md:18`、`:32`，共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d`）：

```text
## 关键发现：指令里「payload 带上 reasoning_effort」这条路被宿主封死
```

```text
⇒ 壳侧若在 `provider_id` 旁加 `reasoning_effort`，**每次建会话都会 400**，属回归，没有按字面实现。
```

改法原文（同文件 `:41-44`）：

```text
改法（只动壳侧，不碰内核协议、不改 provider 语义）：
`no-session` 分支把所选强度 PATCH 到默认 provider 记录
（顺序：显式 providerId → `settings.default_provider_id` → 记录里的 `default`），
新建会话仍发 `provider_id`，由宿主按记录注入 —— 与 `_bind_provider` 的契约一致。
```

待裁原句（同文件 `:97-100`）：

```text
2. **与指令字面不一致**：指令要求「payload 拼装使其带上所选强度」，但宿主 `provider_id` 与
   `reasoning_effort` 互斥（见上，400）。我改成「强度随 provider 记录走」。
   若仍要让 payload 明文带该键，只能改内核（放宽 `_PROVIDER_ENDPOINT_FIELDS`）——越过本次硬边界，
   请裁决是放宽边界还是保持现状。【inferred：字面实现会 400 是实测，放宽后语义是否该覆盖记录值属设计问题】
```

所以「明文字段 vs 随记录」的实际选项是：

| 选项 | 做法 | 代价 / 前提 |
|---|---|---|
| 明文字段 | `POST /sessions {provider_id, reasoning_effort}` 明文带强度 | 需改内核放宽 `_PROVIDER_ENDPOINT_FIELDS` 互斥（实测当前 400）；越过「只改壳侧」硬边界 |
| 随记录 | 无会话时把强度 PATCH 到默认 provider 记录，建会话由宿主按记录注入 | 只动壳侧；但没有 provider 记录的旧档案路径仍会丢弃（残余缺口 P4） |

### B.2 现状核对

| 事实 | 实测值 | 标注 |
|---|---|---|
| 远端分支 | `refs/heads/change/shell-reasoning-effort` = `669988d9fa227b3003bb27aa009506fb412b3d8e` | measured（`git ls-remote`） |
| 提交内容 | 2 文件 +61/−0：`shell/src/components/Composer.tsx` +14、`shell/tests/components/Composer.test.tsx` +47 | measured（`git show --stat 669988d`） |
| 实现分支 | `result === "no-session"` 时把 `body.reasoning_effort` PATCH 到默认 provider 记录，然后 `return` | measured（diff） |
| 独立验收 | 5 项判据 PASS；真实宿主链路：`POST /providers` 写 `low` → `POST /sessions {provider_id}` 201 → `POST /sessions/{id}/model {}` 返回 `selection.reasoning_effort: "low"` | measured（`VERDICT.md:9-19`、`:85-96`） |
| 验收报告自述 | 见下 | measured |
| 分支基线 | `integration/nightly-2026-12-20@c0a16c1` | measured（`HANDOFF.md:15`、`VERDICT.md:6`） |
| 是否在 `exp` | **不在**：`git merge-base --is-ancestor 669988d origin/exp-agent-team-0.1.5` 为假；`exp` 的 `Composer.tsx` 连 `applyModel` 都没有 | measured |
| `main` 是否有该路径 | **没有**：`main@dd45448` 的 `shell/src` 里 `provider_id` / `reasoning_effort` 零命中 | measured（本工作区 grep） |

验收报告原文（`VERDICT.md:9-11`）：

```text
## 总结论：**PASS**（仅限本验收卡的 5 项判据）
```

```text
代码行为与判据全部通过；机制已在真实宿主上实测。另发现 **3 处交接文档与实况不符（低）**、**2 个开发已披露的残余缺口（低）**、**1 项流程性缺口**，均不构成本次验收失败项；但本报告**不构成合入 `main` 的发布门禁通过**（UAT / 真实模型端点 / 变异 / 三端 CI 未跑）。
```

残余缺口原文（`VERDICT.md:144-147`）：

```text
| P4 | 低（残余缺口） | 完全没有 provider 记录（仅旧档案 profiles）时，无会话选强度仍静默丢弃：`target` 为 null 直接不发请求 | 新增逻辑 `target !== null` 才 PATCH；开发 HANDOFF 第 3 条已披露 | 记入后续缺口单，不阻塞本次 |
| P5 | 低（残余缺口） | 无会话时「推理等级」显示「不支持」，写入记录后菜单当次不回显 | `currentEffort` 取自 projection（空会话为 null）；开发 HANDOFF 第 4 条已披露 | UI 文案/取值口径另立 |
| P7 | 流程 | 未走 OpenSpec change，无 `docs/verification/`、无真实端点/UAT/变异记录 | 补丁仅 2 文件；开发 HANDOFF 第 5 条已披露 | 按团队规范属「缺陷修复自助 PR」；但合入 `main` 前仍需 PR 门禁（三端 CI + 独立验收 + UAT/变异） |
```

### B.3 是否已经回答了「明文字段还是随记录」

分三层回答：

1. **实现选择层：已回答（measured）**。`669988d` 明确选了「随记录」，并且这条链在真实宿主上闭合（写记录 → 建会话 → 注入 `low`）。「明文字段」那条不是被否决，而是**被宿主契约封死**：`provider_id` + `reasoning_effort` 实测 400，只有改内核才能走。所以在不改内核的前提下，二选一实质只剩「随记录」。
2. **决策/规格层：未结清（measured + inferred）**。N3 没有 OpenSpec change、没有 ADR、没有 `docs/verification/`；验收报告自己写「不构成合入 `main` 的发布门禁通过」；P4/P5 仍是已知缺口；「要不要放宽内核以支持明文字段」这个真正的设计分叉也**没有被裁决**，只是被绕开了。
3. **落地层：未完成（measured）**。`669988d` 不在 `exp` 历史里，`main` 连 provider 记录路径都不存在。它的基线是 `integration/nightly-2026-12-20`，所以「已在远端 + 验收 PASS」只说明**分支级缺陷修复通过**，不等于「已进团队基线」，更不等于「可合主线」。

**一句话**：`669988d` 回答了「选择哪条实现路」，但没有回答「这个选择是否被规格采纳、要不要为明文字段改内核、以及它怎么进 `exp`/`main`」。

### B.4 用户要审什么

**是否认可「随记录」为最终形态（即放弃 payload 明文字段、不改内核互斥），并授权把 N3 作为「缺陷修复自助 PR」先重基到当前壳基线、进 `exp` 验证后再谈 `main`，而不是现在按「已验收」直接合主线？**

---

## C. structured-receipt 旧账

### C.1 旧账原文

点名待裁的原句（`r1-real-endpoint-20261220/manifest.md:22`）：

```text
| `change/subagent-structured-receipt` | `f67e199`（`f67e1993fe836efc7cb8df08ee5bc77142c0bde7`） | `eff6788`（`eff6788e06c06f044266badc47e5df10e0430483`） | 远端 19:23:44 的两个提交已**改写同一文件** `docs/verification/subagent-structured-receipt-real-endpoint.md`（“部分完成，`PROVIDER_ERROR` 未验证”），而 R1 patch（18:45）是 “PASS（成功 + 围栏拒绝两条回执）”。`git am` 在 `…real-endpoint.md:1` 冲突；覆盖会回退他人更晚的记录，且需要非快进推送。**待人裁：取哪一版**。 |
```

同一判断的另一份记录（`r1-real-endpoint-20261220/evidence/1.3-structured-receipt.md:4`）：

```text
- **注意**：该分支**未导出**为本目录的 patch——远端 `change/subagent-structured-receipt@eff6788` 已把同一文件改写为另一版记录（“部分完成，`PROVIDER_ERROR` 未验证”），与本 patch 内容冲突；理由见 `manifest.md`。
```

补推报告（`retry-push-r1-n1-2026-12-20/REPORT.md:39`）：

```text
- `subagent-structured-receipt`：远端文件与 patch 产物**不同且更晚**——远端是“部分完成（PROVIDER_ERROR 未验证）”，patch 是“PASS（成功 + 围栏拒绝两条回执）”；`git am` 在 `docs/verification/subagent-structured-receipt-real-endpoint.md:1` 冲突。此处覆盖会回退他人 19:23 的记录，按“不覆盖更晚记录”处理，未落地。
```

### C.2 现状核对（以仓库实况为准）

| 事实 | 实测值 | 标注 |
|---|---|---|
| `eff6788` 仍在远端 | `refs/heads/change/subagent-structured-receipt` = `eff6788e06c06f044266badc47e5df10e0430483` | measured |
| `eff6788` 是否进 `exp` | **是**：`git merge-base --is-ancestor eff6788 origin/exp-agent-team-0.1.5` 为真 | measured |
| R1 patch 的「PASS」文本 | 未进 `exp`；`exp` 用的是 `eff6788` 对同一文件的改写版（「部分完成」），后被 R2d 追加 | measured |
| 1.3 sync | 已完成：`openspec/specs/subagent-delegation/spec.md` 已落八键回执、`receipt=1`、派发前失败空 id/`null`/`-1`、坏日志 `-1`、`content` 三段、取消不带回执 + 五个 Scenario | measured（主规格原文） |
| change 是否归档 | **未归档**：`openspec/changes/subagent-structured-receipt` 仍在 `changes/`，`changes/archive/` 下没有 `2026-12-21-subagent-structured-receipt` | measured（`git ls-tree` on `exp`） |
| R2d 证据 | `93dd4cc`（2026-12-21 13:07:39）新增 `PROVIDER_ERROR` 故障注入证据；`153f1ee`（13:09:41）合入 `exp` | measured |
| `exp` 当前 1.3 文档 | 已被 R2d 改写为「完成」 | measured |

`exp` 上 1.3 真实端点文档的开头原文（`docs/verification/subagent-structured-receipt-real-endpoint.md:3` @`7df16aa`）：

```text
- 状态：**完成（2026-12-21，R2d 故障注入补齐）**——R1 / R3 与四条非成功路径（`invalid_args`、`MAX_STEPS`、`APPROVAL_UNAVAILABLE`、`PROVIDER_ERROR`）全部实测通过，无非成功路径缺口。
```

同文档结论（`:87`、`:89`）：

```text
- `PROVIDER_ERROR` 已实测（R2d）：回执 `stop_reason=PROVIDER_ERROR`、`failure_code=PROVIDER_HTTP_STATUS`，正文三段且无成功字段，子日志尾 `session/end` 与该错误一致，父轮照常收尾。1.3 的非成功路径**不再有缺口**。
```

```text
- 仍未实测（如实记账，不写通过）：① 子会话层 `NETWORK_ERROR`（上游不可达 / 断流）——与 R2d 是不同分支，需另一次断网或坏端点注入；② 取消（`ABORTED`）路径按设计**不带回执**，本轮不再实测。
```

但同一 `exp` 树里的 `tasks.md` 仍是旧口径（`:3`、`:8`、`:40`）：

```text
> ... **状态（2026-12-21，归档 sync 后）**：1.1 / 1.3 / 1.4 与 2.x / 3.x 已实施且判据绿；**1.2 的 provider 报错那条不勾**（真实端点 `PROVIDER_ERROR` 未验证）；4.2–4.6 完成。**本 change 仍未具备归档条件**：缺 `PROVIDER_ERROR` 真实端点证据。
```

```text
- [ ] 1.2 失败路径逐条：provider 报错 / 围栏拒绝，`status` 与既有结果词一致、`stop_reason` 非空、`failure_code` 按路径给出（异常族用不显眼的成员，不用 `ERROR`）；先红 → 转绿
```

```text
  - **仍未验证（不改判据）**：真实端点 `PROVIDER_ERROR` 一条（见 4.1 与 `-real-endpoint.md`）——本 change 不因 4.6 完成而具备归档条件；...
```

`docs/CURRENT.md:10` @`7df16aa` 同样仍写「未验证 / 不具备归档条件」（原文略长，关键句）：

```text
**未完成 / 未验证（不得写成 PASS）**：4.1 真实端点只到**部分完成**——... **`PROVIDER_ERROR` 需故障注入、未验证** ... 本 change 不具备归档条件、不合入 `main`。
```

即：**同一棵 `exp` 树上，证据文档说「完成」，tasks 与 CURRENT 说「未验证、不具备归档条件」**（measured，直接对读）。这是一处记录冲突，不是证据缺失。

### C.3 是否已被 Phase 1 收口覆盖

按时间线拆开（全部 measured）：

| 时点 | 事件 | 对旧账的作用 |
|---|---|---|
| 2026-12-20 19:23 | `eff6788` 改写同一文件为「部分完成」 | 确定「取哪版」的事实基础 |
| 2026-12-20 23:53–2026-12-21 01:07 | Phase 1 收口三枚提交（`dbff7e7`/`5805bf0`/`e952e1d`） | **只做记录收口**：把 `PROVIDER_ERROR` 显式标「未验证」、统一 UAT/真实端点时序；**没有补证据** |
| 2026-12-21 08:41 | 1.3 归档 sync（`5eeec2e`，合入 `baa6aa7`） | delta 进主规格；validate 该 change 转绿；归档模拟「Specs already in sync」；**change 未移动** |
| 2026-12-21 13:07 / 13:09 | R2d 证据 + 合入 `exp`（`93dd4cc` / `153f1ee`） | **补上 `PROVIDER_ERROR`**；文档改「完成」；tasks/CURRENT **未同步** |
| 2026-12-21 14:09 | `exp` head（`7df16aa`） | 上述三种记录并存 |

Phase 1 收口清单原文（`phase1-closeout-20261220/MANIFEST.md:17`）：

```text
| 3 | 1.3 的 `PROVIDER_ERROR` 真实端点未验证，记录不显式 | 在 1.3 的 UAT 与真实端点文档显式标「未验证」，写明原因（无子会话级端点 / 代理注入），并禁止写成通过 | ... |
```

所以：

- **「取哪版」已被覆盖**：`eff6788` 版为准，R1 的 PASS patch 作废，`exp` 里就是这个版再加 R2d 追加。
- **「Phase 1 收口」没有覆盖证据缺口**：它只把「未验证」写显式了；真正补证据的是后来的 R2d。
- **1.3 sync 覆盖了规格与归档模拟，不覆盖归档动作**：`change` 目录仍在 `changes/`，`validate --all --strict` 全绿也还没到（`exp` 基线当前 `19 passed / 30 failed`，虽 0 ERROR，但 `--strict` 下不算全绿；见 `openspec-error-zero-20261221/MANIFEST.md`）。
- **仍未覆盖的真实缺口**：① 子会话层 `NETWORK_ERROR`（上游不可达/断流）未实测；② 取消路径按设计不带回执（人裁 A 已定）；③ 主规格跨 Requirement 措辞冲突 O1（「…没有最终文本」 vs 固定句「它没有留下收尾文本。」），两句都带 MUST，改任一句等于改判据。

### C.4 处置选项与代价

| 选项 | 做法 | 代价 / 风险 | 适用条件 |
|---|---|---|---|
| **① 关闭（withdraw）** | 把 `openspec/changes/subagent-structured-receipt` 删除或标 withdrawn；不再归档；在 `CURRENT` 记「以 R2d 为准，变更不归档」 | 失去 change→archive 的追溯链；`validate` 少一条；将来改回执没有 delta 可复用；与仓库「每个 change 必须归档」流程冲突；需要人裁（L3）。**主规格已 sync，删除 change 不会回滚行为**，但会留下「已生效却无归档记录」的事实 | 团队决定 1.3 不再作为独立 change 维护，只保留实现与主规格 |
| **② 重开一个 change** | 新开一个 change（例如只承载 O1 措辞冲突或 `NETWORK_ERROR` 补充），或重做整个回执 | 若重做回执：与已 sync 的主规格 delta 冲突（ADDED/MODIFIED 撞车，归档会报 already exists 或回滚），需新 proposal/design/spec/tasks + 对齐复核 + 四道门禁 + UAT + 变异 + Learning Gate；成本最高 | 只在「要改回执语义/判据」或「要正式修 O1 措辞冲突」时值得；不适合重做 1.3 |
| **③ 只做文档收口（推荐）** | 在现有 change 上：按 R2d 勾 `1.2` 与 `4.1`、更新 `tasks.md` 头部与 `CURRENT.md`、把 O1 按人裁处理（改一句或记 known issue）、然后 `openspec archive` 归档 | 仅 `docs/**` + `openspec/**` 改动，不碰产品代码，不需重跑四道门禁；但归档门禁要求 `validate --all --strict` 全绿，而 `exp` 当前 `19 passed / 30 failed`（全局既有失败，非本 change 引入），需先清零或人裁豁免；O1 是两条 MUST 冲突，不能自动改；`NETWORK_ERROR` 子会话路径仍需记 known issue 或另开 change | 认可 R2d 证据、且愿意同时清理全局 validate 债务 |

补充事实（支持 ③ 的可行性，measured）：`subagent-archive-sync-1.2-1.3-20261221/MANIFEST.md:20` 的归档模拟显示，「单独 `archive subagent-structured-receipt --yes`」与「1.1 → 1.2 → 1.3 连做三次」均报 `Specs already in sync; no files changed`，两份主规格逐字节不动——归档不会回滚已 sync 的规格。

### C.5 用户要审什么

**是否认 `eff6788` + R2d 为最终版（R1 的「PASS」版作废），并授权按「只做文档收口」路径勾选 `1.2`/`4.1`、同步 `CURRENT`、裁定 O1 的措辞冲突后归档，而不是关闭 change 或重开一个 change？**

---

## 附：本次引用的一手出处

| 主题 | 出处 | 类型 |
|---|---|---|
| P0/P1/P2/P3 定义、token、pytest、mock、P1 门槛 | `docs/review/prompt-overhead-ablation-2026-12-20.md` @ `change/prompt-overhead-trim@68ded2f`（`:14`、`:26`、`:89`、`:132`、`:134`、`:158`、`:171-175`） | 仓内文档（远端分支） |
| 真实模型 14/16、P3 0/20→8/8、成本、置信 | `docs/verification/prompt-eval-2026-12-20/report-real.md` @ `2e305a5`（`:11`、`:17`、`:18`、`:62`、`:91`、`:145`、`:158-160`） | 仓内文档（远端分支） |
| P1 专属真实端点（qwen 0/5、A0 0/2；deepseek 2/3、A0 2/2） | 共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d/r1-real-endpoint-20261220/patches/change/prompt-overhead-trim.patch` 内 `docs/verification/prompt-overhead-trim-p1-real-endpoint.md`（重建 patch `4b7115c`） | 共享盘（重建） |
| 各提交 diff / 行号 | 只读克隆 `/tmp/mh-ro`：`git show 50e7d8a` / `9b5a2a7` / `32bb998`；`git diff --shortstat` | 本次实测 |
| N3 两条路与 400 | 共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d/n3-reasoning-effort-2026-12-20/HANDOFF.md:5,18,32,41-44,97-100` | 共享盘 |
| N3 验收 PASS 与残余 | 共享盘 `agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a/n3-reasoning-effort-2026-12-20/VERDICT.md:9-11,85-96,144-147` | 共享盘 |
| structured-receipt 冲突原文 | 共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d/r1-real-endpoint-20261220/manifest.md:22`、`evidence/1.3-structured-receipt.md:4`；`agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8/retry-push-r1-n1-2026-12-20/REPORT.md:39` | 共享盘 |
| Phase 1 收口范围 | 共享盘 `agv2_51d3dbc68d74e271f017a523ead8732776018c3d/phase1-closeout-20261220/MANIFEST.md:17,20` | 共享盘 |
| 1.3 sync 与归档模拟 | 共享盘 `agv2_8c6f8ab060a70bc54314483a66a8e38301d9685b/subagent-archive-sync-1.2-1.3-20261221/MANIFEST.md:20-22,53-55` | 共享盘 |
| R2d 证据与 `exp` 现状 | 远端 `exp/agent-team-0.1.5@7df16aa` 的 `docs/verification/subagent-structured-receipt-real-endpoint.md:3,87,89`、`tasks.md:3,8,40`、`docs/CURRENT.md:10`；提交 `93dd4cc` / `153f1ee` | 本次实测（只读 fetch） |
| 工作区基线 | 本工作区 `main@dd45448`：`git log --all --oneline` 仅 1 条；`src/mini_harness/events/fold.py:28` 仍是 `v3`；`shell/src` 无 `provider_id` / `reasoning_effort` | 本次实测 |
