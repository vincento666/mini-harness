# e1-eval-task-expansion — UAT 场次手册

**状态**：2026-12-02 立骨架；2026-12-02 追加强反馈与 TB2 场次。**独立执行代理**于 2026-12-02 12:19–12:34（Asia/Shanghai）重跑全部场次，原始证据见 `docs/verification/e1-eval-task-expansion-uat-raw.md`；**独立判决代理**于 2026-12-02 依据原始证据与产物完成逐场判决（见下「独立判决」），**2026-12-02 复判场 3、场 4**，并**于 2026-12-02 以干净 commit `cdc9dca` 最终复判场 4**（单次 3/3 记为 PASS WITH FINDINGS，建议 n≥3）。两者均非实现者；真实端点经用户授权由独立执行代理运行，不是人跑。判的是「新增任务是否可跑、判定是否可信、报告是否可读」，不判模型排名。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 三新任务 mock | 3/3 success；报告落 `docs/verification/eval/2026-12-02/mock/` | 一条命令是否够 |
| 2 | 故意改坏报告 / 删读取 | check 变红且原因可读 | 判定是否能指出缺哪条事实 |
| 3 | 只读任务里加写操作（临时副本） | check 因 mutation 变红 | 错误信息是否指向工具名 |
| 4 | 真实端点三任务（人跑、先授权） | 报告 32 字段；success 与 check 一致；无密钥 | 成本与耗时是否可接受 |
| 5 | 读真实报告做判断 | 能区分「模型答错」与「任务判定太松」 | 是否缺来源/适配说明 |
| 6 | 十任务 mock 全跑 | 10/10 success；四机制任务各自出现压缩/失败/超时/审批信号 | 一条命令是否够 |
| 7 | 截断运行看报告 | `Final answer` 写 `(no final answer)`，思考不冒充回答 | 报告是否能直接判断 |
| 8 | 四机制任务真实端点 | 4/4 success；`compaction_count>0`、`approval_unavailable=1` 等读数可解释 | 强反馈信号是否真触发 |
| 9 | 同一任务 `--repeat 3` | `summary.json` 给出 success_rate 与方差 | 方差是否可读 |
| 10 | Terminal-Bench 2.0 小样本 | reward 与 verifier 输出一致；失败原因可归因 | 真实题库是否跑得通 |

## 逐场命令

```bash
# 场 1
uv run python scripts/eval/run.py --task office-quarterly-report --mode mock \
  --out docs/verification/eval/2026-12-02/mock/office-quarterly-report
uv run python scripts/eval/run.py --task multi-hop-supply-chain --mode mock \
  --out docs/verification/eval/2026-12-02/mock/multi-hop-supply-chain
uv run python scripts/eval/run.py --task support-ticket-triage --mode mock \
  --out docs/verification/eval/2026-12-02/mock/support-ticket-triage

# 场 4（人跑，先授权）
set -a && . ~/.config/minihns/openrouter.env && set +a
uv run python scripts/eval/run.py --task office-quarterly-report --mode real \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --out docs/verification/eval/2026-12-02/office-quarterly-report
```

> 注：按 ADR-0050，场 4 等需要「先授权」的真实端点由独立执行代理在用户授权下代跑；只有 tty 交互、屏幕观感等确实需要人的场次才升级给人。

## 独立判决

**执行**：独立执行代理，2026-12-02 12:19–12:34；原始证据在 `docs/verification/e1-eval-task-expansion-uat-raw.md`，独立运行产物在 `/tmp/uat/`，`docs/verification/eval/` 下另有既有产物（部分来自更早 commit，见下）。
**判决**：独立判决代理，2026-12-02。判决代理未参与实现，未采信实现代理此前写入的观察行；下表取代旧观察记录。
**方法**：逐场打开 raw 引用的 `report.json` / `report.md` / `session.jsonl` 与任务 `check.py`；必要时独立复跑 `/tmp/uat/scene23.py` 与读取会话日志。真实端点未重跑，判的是既有产物。

| # | 场次 | 原始证据 | 判决 | 依据 |
|---|---|---|---|---|
| 1 | 三新任务 mock | raw §场 1；`/tmp/uat/scene1/*/report.json`；`docs/verification/eval/2026-12-02/mock/*` | PASS WITH FINDINGS | 3/3 success，三份均 32 字段、`replay=0`；`--task all` 可一条命令覆盖十任务（场 6）。发现：独立证据落 `/tmp/uat`，手册写的 `docs/verification/eval/2026-12-02/mock/` 虽存在但 `commit=d3285a9-dirty`，不是本次 57c0085 的产物；场 1 首条 office 报告在 `f71b099`，其余两条在 `57c0085`（跨 commit 见「异常核对 2」）。 |
| 2 | 故意改坏报告 / 删读取 | raw §场 2；`/tmp/uat/scene23.py`（判决代理独立复跑） | PASS | `drop-read` 与 `drop-fact` 均 `check exit 1`；stderr 分别给出期望读取集合 vs 实际集合，以及 `answer missing key facts: ['eta 2027-01-02', 'delay 18 days']`，判定能指出缺哪条事实。说明：`check.py` 只消费 `EVAL_SESSION_LOG`，不读 `report.json`，所以字面上的「改坏报告文件」不在 check 的判定范围；本次实际走的是「删读取 / 删事实」两条日志层等价路径，这与「日志唯一真源」一致，不算缺陷。 |
| 3 | 只读任务里加写操作 | raw §场 3；修复后的 `scripts/eval/tasks/multi-hop-supply-chain/check.py`；判决代理 2026-12-02 用临时日志独立复跑 | PASS | 临时日志含四份合法读取 + 一个 `write`，`check exit 1`，stderr 为 `expected read-only answer, found mutation: ['write']`，已指出工具名，观察点满足。 |
| 4 | 真实端点三任务 | `cdc9dca` 干净重跑：`docs/verification/eval/2026-12-02/uat-scene4-fixed/*/report.json` 与 `report.md` | PASS WITH FINDINGS | 三份均 `commit=cdc9dca`、32 字段、`success=True`、`check exit 0`、`replay=0`、无 `sk-` 命中；`cost_usd` 0.002179（office）/ 0.002786（multi-hop）/ 0.00226（support），耗时 7.72s / 5.62s / 8.42s。答案核对：multi-hop 给出 ETA `2027-01-02`、延误 18 天、SKU `AL-220`、结论「不能」；office 给出 1,360,000 / North 420,000 / 目标达成 / West 40,000 剔除；support 给出升级（640 > 500 + 拒付威胁）、索要照片、不直接承诺退款。发现：单次 3/3 通过仍不足以单独支撑「判定可信」；`4fa26ca` 干净重跑（报告已被 cdc9dca 覆盖）里 multi-hop 曾把 `2026-12-08 + 25` 算成 `2027-01-03`（正确 `2027-01-02`），`success=False` 且 check 正确判负；support 曾因「不得承诺」未被旧短语命中而假阴性，`cdc9dca` 已补「不得/不能/禁止/不可承诺」并通过。建议每任务 n≥3 重复（不因此判 FAIL）。 |
| 5 | 读真实报告做判断 | raw §场 5；`/tmp/uat/scene4/multi-hop-supply-chain/report.md`；`docs/reference/eval-task-sources.md` | PASS WITH FINDINGS | 可以用可复现证据区分：answer 与四份源文档一致，模型答对；check 的 `delay 18 days` 固定短语未命中，属判据太紧；同时 conclusion 用子串 `no` 判定，`north` / `not` / `known` 都会命中，属判据太松（该 check 缺陷已在 2026-12-02 复判中修复，见「异常核对 1」）。来源与适配说明存在且覆盖三任务与 TB2；发现两点：`report.json` 不内嵌来源链接，只能靠独立文档；来源文档的 TB2 `crack-7z-hash` 旧结论已过时且非确定（见「异常核对 3」）。 |
| 6 | 十任务 mock 全跑 | raw §场 6；`/tmp/uat/scene6/all/*/report.json` 与会话 JSONL | PASS | 10/10 success，单条 `--task all` 产出 10 份 32 字段报告，一条命令足够。日志独立核对：long-context `compaction 1766→950`；tool-failure 首个 `tool/result` 含「退出码 1 / 第 4 行 score 不是整数：'N/A'」；timeout `outcome=TOOL_TIMEOUT`；approval `decision=UNAVAILABLE` → `DENIED_BY_APPROVAL` → `stop_reason=FENCE_DENIED`，`note.txt` 仍为 `draft`。 |
| 7 | 截断运行看报告 | raw §场 7；`/tmp/uat/scene7/truncated/report.md`；探针 `/var/folders/.../uat-scene7b-5hx6g6f_` | PASS WITH FINDINGS | `Final answer` 为 `(no final answer; last step ended with tool calls)`，思考未冒充回答；会话日志 `step/end` 为 `stop_reason=MAX_STEPS`。发现：mock 探针的 `reasoning_deltas` 未写入 `model/response.blocks`，报告 `## Reasoning` 为 `(none)`（原因在 mock Provider，见「异常核对 4」）；`report.md` 不显示 `stop_reason`，单看报告只能知道「无最终答复」，不能直接区分 `MAX_STEPS` 与其他原因。 |
| 8 | 四机制任务真实端点 | raw §场 8；`/tmp/uat/scene8/*/report.json` 与会话 JSONL | PASS | 4/4 success、32 字段、`replay=0`、`streamed=true`。日志核对：8 次 compaction（`3878→474` … `3041→1649`），`session/end stop_reason=MODEL_COMPLETED`；timeout `outcome=TOOL_TIMEOUT`；approval 依次 `APPROVAL_UNAVAILABLE` → `DENIED_BY_APPROVAL` → `FENCE_DENIED`，`note.txt` 仍为 `draft`。场 8 long-context 的 19 条 `model/response` 有 11 条含 `reasoning` 块，思考在真实模式已持久化。与旧实现代理记录的步数/压缩次数不同，但读数自洽且可解释。 |
| 9 | 同一任务 `--repeat 3` | raw §场 9；`/tmp/uat/scene9/tool-failure-recovery/summary.json` | PASS WITH FINDINGS | `runs=3`、`successes=3`、`success_rate=1.0`；`summary.json` 给出逐指标 `count/mean/std/min/max`，方差可读。发现：mock 下 steps/tool_calls/tokens 的 std 均为 0，只验证了统计管线，不反映真实端点波动；旧实现代理记录的非零方差与本次 mock 不可比（mock 路径确定性），不能直接对比。 |
| 10 | Terminal-Bench 2.0 小样本 | raw §场 10；`/tmp/uat/scene10/{fix-git,crack-7z-hash}`；旧产物 `docs/verification/eval/2026-12-02/tb2/crack-7z-hash` | PASS WITH FINDINGS | 两题 reward 均读 `/logs/verifier/reward.txt`，并与 verifier 输出一致：`fix-git` 2 passed / reward `1`；`crack-7z-hash` 2 passed / reward `1`；均未超时、未用尽 30 步。发现：同一 `crack-7z-hash` 的旧产物为 commit `2512b59`、30 步 `MAX_STEPS`、reward `0`、verifier 2 failed（`solution.txt` 不存在）；本次为 `57c0085`、18 步、reward `1`。两次之间 `8ac1694` 新增了 `scripts/eval/tb2_docker.py` 并改了 `scripts/eval/run.py`，不能只归因于模型随机性；单次样本的 pass/fail 不可复现，来源文档需标注非确定性（见「异常核对 3」）。 |

**汇总（2026-12-02 最终复判后）：4 PASS（场 2 / 3 / 6 / 8）、6 PASS WITH FINDINGS（场 1 / 4 / 5 / 7 / 9 / 10）、0 FAIL。** 原「需人回答」两点已由证据关闭；场 4 新增 n≥3 重复建议，不阻断归档。

### 需人回答

无。原两点已由 2026-12-02 复判证据关闭：

1. **场 4 成本判据 — 已关闭**：`cdc9dca` 干净重跑带单价，`cost_usd` 为 0.002179 / 0.002786 / 0.00226，耗时 7.72s / 5.62s / 8.42s；成本读数已可核对（证据：`docs/verification/eval/2026-12-02/uat-scene4-fixed/*/report.json`）。
2. **场 4/5 的 check 缺陷是否阻断归档 — 已关闭**：multi-hop check 已改为值判据并补工具名，旧假阴性日志在新 check 下 `exit 0`；support 的 no-auto-promise 旧短语假阴性已在 `cdc9dca` 补「不得/不能/禁止/不可承诺」并通过；`cdc9dca` 三份真实报告均 `success=True`、`check exit 0`。该缺陷不再阻断归档。

场 4 的单次 3/3 仍建议每任务 n≥3 重复以支撑「判定可信」；这是 PASS WITH FINDINGS 的建议，不是需人裁决的阻塞项。

### 四个异常的核对

**1. 场 4 多跳：模型答错还是 check 钉形状？**
结论：**模型答对，check 钉形状**。四份源文档给出的链是 `#4471 → Aurora Lamp → AL-220 → V-17（18 天）`，`2026-11-20 + 18 = 2026-12-08`，`+21 海运 +4 清关 = 2027-01-02`，与 SLA `2026-12-15` 相差 18 天，结论「不能」。`/tmp/uat/scene4/multi-hop-supply-chain/report.md` 的 `## Final answer` 原文含「延误天数 | **18 天**」与「比 SLA 晚了 18 天」，check 仍报 `answer missing key facts: ['delay 18 days']`。原因在 `scripts/eval/tasks/multi-hop-supply-chain/check.py`：`compact = "".join(content.split())` 去掉空白后，答案变成「延误天数\|**18天**」「比sla晚了18天」，而判据只认 `晚18`、`延误18`、`lateby18`、`18dayslate`、`18天延误` 这几个固定短语；表格符号、`**` 与「了」把短语拆断。
原建议（已被实现采用）：把「钉短语」改成「钉值」——① 延误：在 compact 后用正则要求延迟语境里出现 18，例如 `(?:延误|晚|迟|delay|late)[^\d]{0,12}18`，或直接从答案提取 ETA 并计算 `(ETA - SLA).days == 18`；② 结论：把子串 `no` 换成带边界的 `\bno\b|\bcannot\b` 或中文枚举 `不能|无法`，避免 `north` / `not` / `known` 误命中；③ ETA 与 SKU 已经是值判据，保留。

**复判（2026-12-02）**：`check.py` 已修复——`delay 18 days` 改为 `mentions_delay_18(content)`（同一行含 `18` 且含 `延误/晚/迟/delay/late`），`conclusion no` 改为词边界 `(?<![a-z])no(?![a-z])` / `cannot` 或中文 `不能/无法`，mutation 报错列出工具名。判决代理用**旧假阴性会话日志**重跑新 check，现为 `exit 0`；新真实运行 multi-hop `success=True`、`check exit 0`；mutation 临时日志 stderr 为 `expected read-only answer, found mutation: ['write']`。残余风险：`mentions_delay_18` 仍是行级启发式，理论上「12 月 18 日晚上」这类行会误命中；当前样本未触发，若要求更强语义可直接用 `ETA−SLA` 计算 18 天。

**最终复判（`cdc9dca`）**：三份干净报告均 `success=True`、`check exit 0`，multi-hop 答案 ETA `2027-01-02`、delay 18，与 check 一致；`4fa26ca` 那次 multi-hop 把 `2026-12-08 + 25` 算成 `2027-01-03`（正确 `2027-01-02`），`success=False` 且 check 正确判负——说明判据能抓住真实算术错误；support 的 no-auto-promise 假阴性已由 `cdc9dca` 补「不得/不能/禁止/不可承诺」修复并通过。

**2. HEAD 从 `f71b099` 变为 `57c0085`**
`git show --stat 57c0085` 显示该提交只改 `AGENTS.md`、`docs/adr/`、`docs/process/`、`openspec/` 下的任务与 config，共 18 个文件，**没有 `src/`、`scripts/` 或 `scripts/eval/tasks/` 变更**。场 1 的 office 报告在 `f71b099`，场 1 其余两条及场 4/6/7/8/9/10 全部在 `57c0085`；只有场 1 跨了 commit，但跨的两端在评测代码上等价。判决以 `57c0085` 为准，HEAD 变化不影响任何场的结论；影响仅是场 1 报告内 `commit` 字段不统一，且 `docs/verification/eval/2026-12-02/mock/` 的现有报告是更早的 `d3285a9-dirty` 产物，不能当作本次独立运行的证据。

**3. `crack-7z-hash` 旧记录 reward=0、重跑 reward=1**
旧产物 `docs/verification/eval/2026-12-02/tb2/crack-7z-hash/report.json`：commit `2512b59`、30 步、`stop_reason=MAX_STEPS`、`reward="0"`、`verifier_exit=0`、`final_answer=null`；`report.md` 的 verifier 输出为 `2 failed`（`/app/solution.txt` 不存在）；`session.jsonl` 里 30 次 `bash` 调用，没有写 `solution.txt`。本次 `/tmp/uat/scene10/crack-7z-hash/report.json`：commit `57c0085`、18 步、`reward="1"`、2 passed，最终答复记录了 `1998` 与 `honeybear`。两次之间除了模型采样，还发生了 `8ac1694`（新增 `scripts/eval/tb2_docker.py`、改动 `scripts/eval/run.py`）；旧运行时 `tb2_docker.py` 尚未入库，所以**不能把差异只归因于模型随机性**。对场 10 结论的影响：不影响「真实题库跑得通、reward 与 verifier 一致」；影响「失败原因可归因」的可复现性——旧失败可归因为 `MAX_STEPS` + 未写 `solution.txt`，但单次 pass/fail 不稳定。建议在 `docs/reference/eval-task-sources.md` 标注两次运行、各自 commit 与适配器差异，并注明单次样本/非确定性；若要下能力结论，应改为同一任务重复 n≥3 次取分布。

**4. 「思考未持久化到日志」**
结论要分模式：**真实模式已持久化，mock 探针未持久化**。证据：`/tmp/uat/scene4/*/report.md` 的 `## Reasoning` 有完整思考；`/tmp/uat/scene8/*/report.md` 四份都有 `## Reasoning`；场 8 long-context 会话里 19 条 `model/response` 有 11 条带 `reasoning` 块。mock 探针 `/var/folders/.../uat-scene7b-5hx6g6f_/task/mock.json` 写了 `reasoning_deltas: [['先读','文档再推理'], None]`，但对应会话的 `model/response.blocks` 只有 `text` 与 `tool-call`，没有 `reasoning`；报告因此是 `(none)`。原因层在 mock Provider：`src/mini_harness/provider/mock.py` 先对 `reasoning_deltas` 调 `on_reasoning`（只走流式 sink），随后直接返回 `AssistantTurn.model_validate(raw)`，不会合成 `ReasoningBlock`；而 `src/mini_harness/loop/turn_loop.py` 正常路径记录的是 `generated.blocks`，所以日志里没有思考块。报告写入器 `scripts/eval/run.py` 的 `read_transcript` 只读 `blocks` 里 `type == "reasoning"` 的块，本身没有错。另：TB2 的 `scripts/eval/tb2_docker.py` 报告格式没有 `## Reasoning` 段，即使会话有思考也不会出现在 TB2 报告里。
对报告可读性的判决：真实模式报告可读；场 7 的 mock 报告 `Reasoning` 为空是 mock fixture 的限制，不是「思考冒充回答」；但 `report.md` 不暴露 `stop_reason`，截断场景只能靠 `(no final answer...)` 间接判断。建议（不建议改代码）：若要让 mock 也回放思考，让 mock Provider 把 `reasoning_deltas` 合成为 `ReasoningBlock` 一并放进 `AssistantTurn.blocks`；至少在 mock 报告里显式写「fixture 未提供 reasoning」。
