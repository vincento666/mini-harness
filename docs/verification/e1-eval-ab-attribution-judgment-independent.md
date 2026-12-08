# e1-eval-ab-attribution — 独立判决

> **独立判决代理，未参与实现与执行。** 本判决只依据场次手册、验证契约、规格与已提交的原始证据；未运行任何被测命令，未修改代码，未重新生成证据。证据所在分支 `change/e1-eval-ab-attribution`，证据提交 `7c6226e`；各报告内 `commit` 为 `d3285a9`。

判决口径：**PASS** = 判据满足且无影响判读的缺口；**PASS WITH FINDINGS** = 判据满足但存在需记录的缺口或混杂；**FAIL** = 判据不满足。

## 场 1 — 同一任务 mock 两配置各跑一次

**引用证据**

- `docs/verification/e1-eval-ab-attribution-evidence-independent/scene1/a/report.json`：`config.label="A"`、`config.run_args=[]`；`success=true`、`steps=3`、`tool_calls=2`、`input_tokens=45`、`output_tokens=15`、`model_latency_ms=5.7`。
- `docs/verification/e1-eval-ab-attribution-evidence-independent/scene1/b/report.json`：`config.label="B"`、`config.run_args=["--max-steps=4"]`；`success=true`、`steps=3`、`tool_calls=2`、`input_tokens=45`、`output_tokens=15`、`model_latency_ms=5.8`。
- `scene1/a.exit`、`scene1/b.exit` 均为 `0`；两侧 `.stderr.log` 均为 0 字节；`scene1/a/report.md`、`scene1/b/report.md` 均在头部列出 `config` 行。

**观察**

两份报告的 `config` 可区分，`success` 与计数均可读，满足判据。mock 仅 3 步，`--max-steps=4` 未改变读数，属于 mock 的预期局限，不影响“配置身份写入报告”的判据；标签 A/B 可辨但不含语义描述，手册示例本身即用 A/B。

**判决：PASS**

## 场 2 — `--compare A B`（mock）

**引用证据**

- `scene2/compare.exit` 为 `0`；`scene2/compare.stdout.log` 为 `compare: .../scene2/compare.json`；`scene2/compare.stderr.log` 为 0 字节。
- `scene2/compare.json`：`samples_per_side=1`；`attribution.faster={metric:"model_latency_ms", a:5.7, b:5.8, delta:0.1, pct:1.8, winner:"a"}`；`attribution.cheaper={metric:"total_tokens", a:60, b:60, delta:0, winner:"tie"}`；`attribution.stabler={winner:"insufficient", reason:"success 相同，单次运行不足以判断稳定性"}`；`note="描述性差异，非统计显著；每侧仅 1 次运行。"`
- `scene2/compare.md` 同步呈现 `samples per side: 1`、三项 attribution 与同一 `note`。

**观察**

`compare.json` / `compare.md` 均产出，三项归因齐全，`samples_per_side=1`。`cheaper` 的 `total_tokens=60` 等于 `input+cache_read+cache_write+output`（45+0+0+15），口径符合契约；`faster` 方向与数值一致。mock 两侧行为相同，0.1 ms 的 winner 不具真实区分度，但产物已用 `note` 声明描述性，属于形状验证的预期。

**判决：PASS**

## 场 3 — 不可比拒绝

**引用证据**

- `scene3/small-refactor/report.json`：`task="small-refactor"`、`split="held-out"`、`mode="mock"`；对照 `scene1/a/report.json` 的 `task="fix-tests"`、`split="held-in"`、`mode="mock"`。
- `scene3/compare.exit` 为 `2`；`scene3/compare.stderr.log` 原文为 `reports not comparable: task differs (fix-tests vs small-refactor)`；`scene3/compare.stdout.log` 为空。
- `scene3/compare-attempt.ls.log` 原文：`ls: docs/verification/e1-eval-ab-attribution-evidence-independent/scene3/compare-attempt: No such file or directory`，`ls exit: 1`，确认未生成 compare 产物目录。
- 生成报告的 `scene3/run.exit` 为 `0`。

**观察**

非 0 退出、错误信息点名不一致项，且 `compare-attempt/` 不存在，判据满足。补充观察：两侧 `split` 也不同（`held-in` vs `held-out`），错误只报了 `task`；拒绝本身正确，但诊断只覆盖首个不一致项。

**判决：PASS**

## 场 4 — 真实 A/B（OpenRouter qwen/qwen3.8-27b）

**引用证据**

- `scene4/a/report.json`：`task="fix-tests"`、`split="held-in"`、`mode="real"`、`success=true`、`steps=5`、`tool_calls=5`、`input_tokens=9013`、`cache_read_tokens=12480`、`output_tokens=475`、`model_latency_ms=13804.9`、`wall_clock=15.092`、`cost_usd=null`、`config.label="default"`；`scene4/a/report.md` 记录 `check exit=0`。
- `scene4/b/report.json`：同样 `task="fix-tests"`、`split="held-in"`、`mode="real"`，但 `success=false`、`steps=4`、`tool_calls=6`、`input_tokens=4587`、`cache_read_tokens=11904`、`output_tokens=359`、`model_latency_ms=10087.9`、`wall_clock=11.201`、`cost_usd=null`、`config.label="max-steps-4"`；`scene4/b/report.md` 记录 `check exit=1`，失败为 `test_mul` 的 `assert 7 == 12`。
- `scene4/a.exit`、`scene4/b.exit` 均为 `0`，两侧 `.stderr.log` 为 0 字节；`scene4/compare/compare.exit` 为 `0`，`compare.json` 顶层 `task/split/mode` 与两侧报告一致。
- 密钥扫描：对证据目录全文检查 `sk-`、`Bearer`、`OPENROUTER_API_KEY=...` 及 `api_key` 赋值形态，未发现密钥值；两份 session JSONL 仅见 `"api_key_env": "OPENROUTER_API_KEY"` 与 `https://openrouter.ai/api/v1`，未见密钥本身。

**观察**

两侧 `task/split/mode` 相同，`success`、token、`model_latency_ms`、`wall_clock` 均可比较；无密钥泄漏。B 的 `success=false` 有明确机制解释：`--max-steps=4` 在修复完成前截断，`check exit=1`。`cost_usd` 两侧均为 `null`（未传价格参数），**费用可接受一项：未核实**，按任务规则不据此判 FAIL。另记两项非技术判据缺口：证据 README 标注为独立执行代理采集，而手册要求真实 A/B 场由人跑且先授权，现有证据未见授权记录；两侧 `valid=false`、`human_review=null`，尚未做 review-report。

**判决：PASS WITH FINDINGS**

## 场 5 — 用对比做一次真实判断

**引用证据**

- `scene4/compare/compare.md`：头部列出 A/B 的 `config`、`samples per side: 1` 与 `note: 描述性差异，非统计显著；每侧仅 1 次运行。`；指标表含 `success True / False`；归因段为 `faster: winner b (model_latency_ms 13804.9 → 10087.9, -26.9%)`、`cheaper: winner b (total_tokens 21968 → 16850, -23.3%)`、`stabler: winner a, reason "success differs"`。
- `scene4/compare/compare.json` 的 `attribution` 与 `note` 与之一致，`samples_per_side=1`。

**观察**

一页 `compare.md` 可在 1 分钟内回答：更快 B（-26.9%）、更省 B（-23.3% token）、更稳 A（`success` 不同）；指标表同时暴露 B 的 `success=False`。对单次样本的诚实性：`samples_per_side=1` 与 `note` 明确写了“描述性、非统计显著、每侧仅 1 次运行”，未使用因果措辞，这一点达标。更稳一项按契约“`success` 不同则选边”给出 `winner a`，并用全局 `note` 声明样本不足，符合任务给定的允许形态；但 `stabler.reason` 仅写 `success differs`，未在归因条目内重复“单次样本不足”。主要缺口是混杂未显式警告：B 的更快/更省伴随任务失败（`--max-steps=4` 截断，`check exit=1`，`test_mul` 失败），`compare.md` 只在指标表展示 `success` 差异，未提示“B 的优势以未完成任务为代价”；同时 `cost_usd=null`，更省仅是 token 口径，不是费用口径。因此可读、基本诚实，但不足以支持“B 更快/更省即更优”的行动结论。

**判决：PASS WITH FINDINGS**

## 总计

**3 PASS / 2 PWF / 0 FAIL**（PWF = PASS WITH FINDINGS；场 1、2、3 PASS；场 4、5 PWF）

## 缺口与待确认项

1. **场 4 费用**：两侧 `cost_usd=null`，未传价格参数，费用可接受性**未核实**。
2. **场 4/5 混杂**：B 的 `success=false` 由 `--max-steps=4` 截断造成，`faster/cheaper` 归因未显式警告“以任务失败为代价”；对比产物应结合 `success` 行阅读。
3. **场 4 执行合规**：证据 README 标注由独立执行代理采集，手册要求真实 A/B 场人跑且先授权；证据中无授权/执行人记录，需主线程确认后填表。
4. **场 4 有效性**：两侧 `valid=false`、`human_review=null`，尚未做 `--review-report`。
5. **场 3 诊断**：`task` 与 `split` 同时不同，错误只点名 `task`；拒绝正确，但诊断未列全部不一致项。
6. **场 2 区分度**：mock 两侧行为相同，`faster` 的 0.1 ms 差值无真实区分度；`note` 已声明描述性，仅验证产物形状。
7. 本判决基于已提交证据，不替代人坐终端完成的 UAT 场次；观察表由主线程据此填写。
