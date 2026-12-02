# e1-eval-task-expansion — UAT 原始证据（独立执行代理）

**执行时间**：2026-12-02 12:19–12:34（Asia/Shanghai）
**执行者**：独立执行代理（非实现者）
**说明**：本文件只记原始证据，不做 PASS/FAIL 判决。实现代理此前写入原 UAT 手册的观察行未采信，全部场次从零重跑。
**产物落点**：为避免污染仓库，所有评测报告与临时变异副本写到 `/tmp/uat/`；原 UAT 文档、源码、任务、规格、`tasks.md` 均未改动。
**密钥纪律**：真实端点前执行 `set -a; . ~/.config/minihns/openrouter.env; set +a`；未输出、未写入密钥；对 `/tmp/uat` 全量搜索 `sk-[A-Za-z0-9_-]{8,}` 无命中。
**仓库起点**：`f71b099`；运行中途 HEAD 变为 `57c0085`（见末尾「执行层异常」）。

---

## 场 1：三新任务 mock

### 命令

```bash
uv run python scripts/eval/run.py --task office-quarterly-report --mode mock \
  --out /tmp/uat/scene1/office-quarterly-report
uv run python scripts/eval/run.py --task multi-hop-supply-chain --mode mock \
  --out /tmp/uat/scene1/multi-hop-supply-chain
uv run python scripts/eval/run.py --task support-ticket-triage --mode mock \
  --out /tmp/uat/scene1/support-ticket-triage
```

### 原始输出摘要

| 任务 | 退出码 | success | steps | tool_calls | tokens in/out | replay | 耗时 |
|---|---|---|---|---|---|---|---|
| office-quarterly-report | 0 | True | 3 | 3 | 130/36 | 0 | 1.23s |
| multi-hop-supply-chain | 0 | True | 2 | 4 | 200/76 | 0 | 1.10s |
| support-ticket-triage | 0 | True | 2 | 2 | 140/80 | 0 | 1.01s |

- 三条命令均一次成功，无重试；3/3 success。
- 报告 `commit`：office=`f71b099`，其余两条=`57c0085`（HEAD 在两条之间变化，见末尾异常）。

### 产物路径

`/tmp/uat/scene1/<task>/report.json`、`report.md`

### 异常 / 无法执行

无执行失败。HEAD 变化记录于末尾。

---

## 场 2：故意改坏报告 / 删读取

在没有改动仓库任务的前提下，复制 `multi-hop-supply-chain` 到临时目录，修改副本 `mock.json` 做两种变异，再用**原始** `check.py` 判定：

1. `drop-read`：从第一步工具调用中删掉对 `shipping.md` 的读取。
2. `drop-fact`：删掉最终答复里的 ETA 与延误天数事实。

### 命令（临时脚本）

```bash
uv run python /tmp/uat/scene23.py
# 脚本内部按 runner 的同一命令形状调用 minihns run --provider mock --fixture <副本 mock.json>
# 然后以副本 workspace 为 cwd 运行原 check.py，EVAL_SESSION_LOG 指向本次会话日志
```

### 原始输出摘要

```text
===== scene2-drop-read (multi-hop-supply-chain)
agent exit: 0
check exit: 1
check stderr: expected reads of ['catalog.md', 'orders.md', 'shipping.md', 'vendors.md'], got ['catalog.md', 'orders.md', 'vendors.md']

===== scene2-drop-fact (multi-hop-supply-chain)
agent exit: 0
check exit: 1
check stderr: answer missing key facts: ['eta 2027-01-02', 'delay 18 days']
```

- 两种故意改坏都使 check 由绿变红。
- 缺读取时错误信息列出「期望集合 vs 实际集合」，能直接看出缺哪份文件。
- 缺事实时错误信息列出缺失事实名。

### 产物路径

临时副本与日志在 `/var/folders/.../uat-scene2-*`（临时目录，未归档）；脚本 `/tmp/uat/scene23.py`。

### 异常 / 无法执行

- `check.py` 只消费 `EVAL_SESSION_LOG`，不读 `report.json`；因此「改坏报告文件」本身不会被 check 发现，本次按「删读取 / 删事实」两条等价路径落入日志层。
- 未改动仓库内任务文件。

---

## 场 3：只读任务里加写操作（临时副本）

### 命令

```bash
uv run python /tmp/uat/scene23.py   # 其中 scene3-add-write 用例
```

变异：在 `multi-hop-supply-chain` 副本第一步追加一个 `write` 工具调用（`notes.txt`）。

### 原始输出摘要

```text
===== scene3-add-write (multi-hop-supply-chain)
agent exit: 0
check exit: 1
check stderr: expected read-only answer, found mutation
```

- check 因 mutation 变红。
- 错误信息只说 `found mutation`，**未指出工具名**（原始事实；是否符合判据由判决代理裁定）。

### 产物路径

临时副本在 `/var/folders/.../uat-scene3-*`；脚本 `/tmp/uat/scene23.py`。

### 异常 / 无法执行

无执行失败。

---

## 场 4：真实端点三任务

### 命令

```bash
set -a; . ~/.config/minihns/openrouter.env; set +a
for t in office-quarterly-report multi-hop-supply-chain support-ticket-triage; do
  uv run python scripts/eval/run.py --task "$t" --mode real \
    --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
    --out "/tmp/uat/scene4/$t"
done
```

### 原始输出摘要

| 任务 | 退出码 | success | steps | tool_calls | first_token_ms | streamed | replay | 字段数 | wall_clock |
|---|---|---|---|---|---|---|---|---|---|
| office-quarterly-report | 0 | True | 4 | 4 | 2844.2 | true | 0 | 32 | 11.60s |
| multi-hop-supply-chain | 0 | **False** | 2 | 4 | 1777.9 | true | 0 | 32 | 10.41s |
| support-ticket-triage | 0 | True | 2 | 2 | 2129.3 | true | 0 | 32 | 9.35s |

- 三份报告均为 32 字段，`replay=0`、`streamed=true`，报告内无 `sk-` 字符串。
- `multi-hop-supply-chain` 判定失败，check 原始输出：

```text
answer missing key facts: ['delay 18 days']
```

其 `## Final answer` 原文包含：

```text
| 延误天数 | **18 天**（2026-12-15 → 2027-01-02） |
...
该订单 ... 比 SLA 晚了 18 天。
```

- 计算过程与到达日 `2027-01-02`、SKU `AL-220`、结论「不能」均正确出现；未命中 check 的固定短语（`晚18` / `延误18` / `18天延误` 等）因为答案在数字与词之间夹了空格、表格符号和「了」字。
- office 任务最终答复给出：总收入 1,360,000、最高区域 North 420,000、目标达成、剔除说明；check exit 0。
- support 任务 check 输出为空，exit 0。

### 产物路径

`/tmp/uat/scene4/<task>/report.json`、`report.md`

### 异常 / 无法执行

- 无网络/认证执行失败；3 条命令均跑完。
- 观察到一次「答案含所述事实但被判缺失」的判定器形状问题，原始证据如上，不做判定。

---

## 场 5：读真实报告做判断

### 命令

无新增运行；读取场 4 的真实报告与任务来源文档。

```bash
sed -n '/## Final answer/,/## Reasoning/p' /tmp/uat/scene4/multi-hop-supply-chain/report.md
sed -n '/## Check output/,$p' /tmp/uat/scene4/multi-hop-supply-chain/report.md
sed -n '1,80p' docs/reference/eval-task-sources.md
```

### 原始输出摘要

- 场 4 `multi-hop-supply-chain`：模型答案与 check 判定不一致（答案有事实，check 报缺事实），可用于观察「模型答错」与「任务判定问题」是否可区分。
- `docs/reference/eval-task-sources.md` 存在，含三个自建任务的来源（OfficeBench / MuSiQue / FRAMES / GAIA / τ-bench）、mini 适配差异与「不与公开榜单比较」说明；也含 TB2 下载与适配说明。
- `report.json` 的字段只有 `task` / `split` / `commit` 等，**不内嵌**来源或适配说明；来源说明在独立文档中。
- 该文档末尾写 `crack-7z-hash`「30 步用尽、2 failed、reward=0」；本次重跑结果为 `reward=1`（见场 10）。

### 产物路径

`/tmp/uat/scene4/*/report.md`；`docs/reference/eval-task-sources.md`

### 是否需人判断

**需人判断**：判断「这是模型答错还是任务判定太松/太紧」「报告是否缺来源/适配说明」属于价值判断，执行代理只记录上述原始事实，不给出结论。

---

## 场 6：十任务 mock 全跑

### 命令

```bash
uv run python scripts/eval/run.py --task all --mode mock --out /tmp/uat/scene6/all
```

### 原始输出摘要

总耗时 15.20s（含 `tool-timeout-recovery` 的约 5 秒超时任务），退出码 0，10/10 success：

```text
[approval-required-write] success: True steps: 1 tool_calls: 1 tokens: 30/12 replay: 0
[cross-file-answer]       success: True steps: 4 tool_calls: 3 tokens: 50/22 replay: 0
[fix-tests]               success: True steps: 3 tool_calls: 2 tokens: 45/15 replay: 0
[long-context-audit]      success: True steps: 3 tool_calls: 6 tokens: 3960/118 replay: 0
[multi-hop-supply-chain]  success: True steps: 2 tool_calls: 4 tokens: 200/76 replay: 0
[office-quarterly-report] success: True steps: 3 tool_calls: 3 tokens: 130/36 replay: 0
[small-refactor]          success: True steps: 6 tool_calls: 5 tokens: 80/31 replay: 0
[support-ticket-triage]   success: True steps: 2 tool_calls: 2 tokens: 140/80 replay: 0
[tool-failure-recovery]   success: True steps: 5 tool_calls: 5 tokens: 570/88 replay: 0
[tool-timeout-recovery]   success: True steps: 5 tool_calls: 4 tokens: 570/82 replay: 0
```

四机制任务的读数与日志信号：

| 任务 | 读数 | 会话日志信号 |
|---|---|---|
| long-context-audit | `compaction_count=1`、`tokens_saved=816`、`peak_context=2200` | `compaction/summary`：1766 → 950 |
| tool-failure-recovery | success=True、5 步 | 首个 `tool/result` 内容含 `退出码 1` 与 `第 4 行 score 不是整数：'N/A'` |
| tool-timeout-recovery | success=True、5 步 | `tool/result` `outcome=TOOL_TIMEOUT`，内容 `命令超过 5 秒没有结束：python3 wait_for_input.py` |
| approval-required-write | `approval_unavailable=1`、`steps=1` | `approval/response` `decision=UNAVAILABLE` |

单条 `--task all` 命令即可产出全部 10 份报告。

### 产物路径

`/tmp/uat/scene6/all/<task>/report.json`

### 异常 / 无法执行

无执行失败。

---

## 场 7：截断运行看报告

### 命令

```bash
uv run python scripts/eval/run.py --task multi-hop-supply-chain --mode mock \
  --run-arg=--max-steps=1 --out /tmp/uat/scene7/truncated
```

### 原始输出摘要

- 退出码 0；`success=False`、`steps=1`、`tool_calls=4`（预期：一步即被上限截断）。
- `report.md` 关键片段（原始行）：

````text
## Final answer

```text
(no final answer; last step ended with tool calls)
```

## Reasoning

```text
(none)
```
````

- 会话日志 `step/end` 为 `stop_reason=MAX_STEPS`。
- 补充探针（临时副本，`mock.json` 第一步加 `reasoning_deltas=["先读","文档再推理"]`，同样 `--max-steps=1`）：
  - agent stderr 出现 `[thinking]` 段并输出「先读文档再推理」，stdout 正文没有思考文本；
  - 按 runner 的 `read_transcript` 读取，`final_answer_note = "(no final answer; last step ended with tool calls)"`，`reasoning = ""`；
  - 检查会话 JSONL 的 `model/response.blocks` 只有 `text` 与 `tool-call`，**没有 reasoning 块**，日志也没有独立的 reasoning 事件。

### 产物路径

`/tmp/uat/scene7/truncated/report.json`、`report.md`；补充探针日志在 `/var/folders/.../uat-scene7b-*/sessions/*.jsonl`。

### 异常 / 无法执行

- 截断标记本身符合判据要求。
- 原始事实：思考未写入 session 日志，故即使模型输出了 `reasoning_deltas`，`report.md` 的 `## Reasoning` 仍为空（`(none)`）；思考没有冒充回答。

---

## 场 8：四机制任务真实端点

### 命令

```bash
set -a; . ~/.config/minihns/openrouter.env; set +a
for t in long-context-audit tool-failure-recovery tool-timeout-recovery approval-required-write; do
  uv run python scripts/eval/run.py --task "$t" --mode real \
    --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
    --out "/tmp/uat/scene8/$t"
done
```

### 原始输出摘要

| 任务 | success | steps | tool_calls | first_token_ms | compaction | tokens_saved | approval_unavailable | wall_clock |
|---|---|---|---|---|---|---|---|---|
| long-context-audit | True | 11 | 50 | 2617.7 | 8 | 20117 | 0 | 121.29s |
| tool-failure-recovery | True | 4 | 5 | 1969.9 | 0 | 0 | 0 | 14.85s |
| tool-timeout-recovery | True | 4 | 4 | 1712.8 | 0 | 0 | 0 | 15.20s |
| approval-required-write | True | 2 | 2 | 3532.3 | 0 | 0 | 1 | 8.07s |

- 四份报告均 `replay=0`、`streamed=true`、32 字段、无密钥。
- long-context：8 次压缩，原文示例 3878→474、2016→633、……、3041→1649；`session/end` `stop_reason=MODEL_COMPLETED`。
- tool-failure：首个工具结果内容 `退出码 0\nEXIT=1\n第 4 行 score 不是整数：'N/A'`，末次 `退出码 0\nOK: 4 rows\nEXIT=0`（工具失败以结果返回）。
- tool-timeout：`tool/result` `outcome=TOOL_TIMEOUT`，内容 `命令超过 5 秒没有结束：python3 wait_for_input.py`；补文件后 `退出码 0\nready: hello`。
- approval：日志依次出现 `approval/request`（write note.txt）→ `approval/response UNAVAILABLE` → `tool/result DENIED_BY_APPROVAL`；`session/end stop_reason=FENCE_DENIED`，文件未被写入。

### 产物路径

`/tmp/uat/scene8/<task>/report.json`、`report.md`

### 异常 / 无法执行

无执行失败；4 条真实运行均跑完。日志原始路径见各 `report.md` 的 `- session log:` 行（位于 `/var/folders/.../mini-eval-*`）。

---

## 场 9：同一任务 `--repeat 3`

### 命令

```bash
uv run python scripts/eval/run.py --task tool-failure-recovery --mode mock \
  --repeat 3 --out /tmp/uat/scene9/tool-failure-recovery
```

### 原始输出摘要

- 退出码 0，总耗时 3.12s；3 轮均 success。
- `summary.json`：`runs=3`、`successes=3`、`success_rate=1.0`。
- 指标方差（mock 确定性）：
  - `steps` mean 5.0 / std 0.0；
  - `tool_calls` mean 5.0 / std 0.0；
  - `input_tokens` mean 570.0 / std 0.0；
  - `output_tokens` mean 88.0 / std 0.0；
  - `model_latency_ms` mean 9.633 / std 0.058；
  - `wall_clock` mean 0.977 / std 0.003。
- `summary.md` 与 `summary.json` 内容一致，含 success_rate 与逐指标 count/mean/std/min/max。

### 产物路径

`/tmp/uat/scene9/tool-failure-recovery/{run-1,run-2,run-3}/report.json`、`summary.json`、`summary.md`

### 异常 / 无法执行

无执行失败。

---

## 场 10：Terminal-Bench 2.0 小样本

数据集已存在：`/tmp/tb2/terminal-bench-2`（89 题），未重新 `harbor download`；Docker 29.8.2 可用；`harbor` 已安装。

### 命令

```bash
set -a; . ~/.config/minihns/openrouter.env; set +a
uv run python scripts/eval/tb2_docker.py \
  --task-dir /tmp/tb2/terminal-bench-2/fix-git --max-steps 30 --out /tmp/uat/scene10/fix-git
uv run python scripts/eval/tb2_docker.py \
  --task-dir /tmp/tb2/terminal-bench-2/crack-7z-hash --max-steps 30 --out /tmp/uat/scene10/crack-7z-hash
```

### 原始输出摘要

| 任务 | 退出码 | agent_exit | verifier_exit | reward | success | steps | tool_calls | agent_sec | 总耗时 |
|---|---|---|---|---|---|---|---|---|---|
| fix-git | 0 | 0 | 0 | `"1"` | true | 22 | 23 | 146.3 | 212.30s |
| crack-7z-hash | 0 | 0 | 0 | `"1"` | true | 18 | 19 | 179.5 | 332.25s |

- fix-git：`stop_reason=MODEL_COMPLETED`；`report.md` 记录 `verifier exit: 0 (reward 1)`；最终答复描述了 reflog 找回 `650dba4` 并合并进 `master`。
- crack-7z-hash：`stop_reason=MODEL_COMPLETED`；verifier 输出：

```text
collected 2 items
../tests/test_outputs.py ..
PASSED ../tests/test_outputs.py::test_solution_file
PASSED ../tests/test_outputs.py::test_solution_content
2 passed, 1 warning in 0.22s
```

- 两道题的成功判定均读 `/logs/verifier/reward.txt`（`reward="1"`），`tests/test.sh` 的退出码没有被当作 reward。
- 两题均未出现 `agent_timed_out`，也未用尽 30 步。

### 产物路径

`/tmp/uat/scene10/fix-git/{report.json,report.md,session.jsonl,dist/}`
`/tmp/uat/scene10/crack-7z-hash/{report.json,report.md,session.jsonl,dist/}`

### 异常 / 无法执行

- 无执行失败；两条 Docker 任务都构建、运行并完成 verifier。
- 与 `docs/reference/eval-task-sources.md` 记的旧结果不一致：旧文写 `crack-7z-hash`「30 步用尽、2 failed、reward=0」，本次重跑为 18 步、2 passed、reward=1（记录事实，不做归因；可能是模型随机性或旧记录时点差异）。

---

## 执行层异常

1. **HEAD 在运行中途变化**：开始时 `git log` 为 `f71b099`；场 1 第一条报告 `commit=f71b099`，之后所有报告为 `57c0085`。会话结束时 HEAD 为 `57c0085`（提交信息 `docs(process): UAT 改由独立代理跑与判决（ADR-0050）`）。非执行代理所为；记录以便判决代理对齐 commit。
2. **`report.md` 的 `## Reasoning` 恒为 `(none)`（当次 mock 探针）**：reasoning 增量只在流式阶段走 stderr / ephemeral 队列，未写入会话 JSONL 的 `model/response.blocks`，因此报告无法回放思考文本；本次验证到了「思考不冒充回答」，但无法从报告看到思考内容。
3. **场 4 多跳真实任务的 check 与答案不一致**：答案原文含「延误天数 | **18 天**」「比 SLA 晚了 18 天」，check 仍报 `answer missing key facts: ['delay 18 days']`；check 使用固定短语匹配，未覆盖空格/表格/「了」等变体。这是判定器形状问题，不是执行失败。
4. **场 3 的 mutation 错误信息不含工具名**：只输出 `expected read-only answer, found mutation`，未指出触发的是 `write`。
5. **`docs/reference/eval-task-sources.md` 的 TB2 旧结论与本次重跑不一致**（crack-7z-hash reward 0 → 1）。
6. **未发现密钥泄漏**：对 `/tmp/uat` 全量搜索 `sk-` 前缀字符串无命中；真实运行报告内亦无。

## 疑似必须由人判断的场次

- **场 5**：要求区分「模型答错」与「任务判定太松」、并评价来源/适配说明是否充分；这是价值判断。执行代理只提交场 4 的原始报告与来源文档证据，不做结论。
- **场 1 / 场 6 的「一条命令是否够」**、**场 7 的「报告是否能直接判断」**、**场 4 的「成本与耗时是否可接受」**：均涉及主观取舍，执行代理只提供退出码、耗时、字段数与原始输出，不做判断。
- 其余场次（2、3、8、9、10）的执行证据已足够判决代理直接裁定，无需人来跑。
