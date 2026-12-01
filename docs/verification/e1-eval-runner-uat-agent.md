# E1 UAT 独立子代理执行记录

**日期**：2026-12-01
**分支**：`change/e1-eval-runner`
**授权**：用户要求「UAT 代我派独立子 agent 跑，独立上下文判决，必要时才需要我补」。
**执行**：子代理 A 跑场 1 / 2 / 6；子代理 B 跑场 3 / 4 / 5；第三个独立子代理只读判决。

## 逐场结论

| 场 | 判定 | 证据 |
|---|---|---|
| 1 三任务 mock | PASS | 3/3 `success=true`，21 字段，split 正确，`replay=0`；运行前后 `src/`、`tests/`、`scripts/eval/tasks/` 索引未变 |
| 2 未知任务 / 失败 check | PASS | 未知任务 `exit=2` 并列出可用任务；临时失败 check 使 `success=false`、`valid=false`，未把模型自报当成功 |
| 3 真实基线只读 | PASS WITH FINDINGS | 三份报告 29 字段、split 正确、`success=true`、`replay=0`、无密钥；input / cache / output token 单列，`peak_context` 经日志复算为三者之和最大值；`first_token_ms` 仍 `null`，`bytes_saved` / `cost_usd` 为 `null` |
| 4 复核写回 | PASS WITH FINDINGS | 真实副本复核后 `valid=true`，mock 副本仍 `false`，缺字段报告被拒绝；复核只校验字段存在，不校验类型 |
| 5 用报告做判断 | FAIL | 两次 mock 除计时外一致；`model_latency_ms` 可看聚合延迟，token 可看用量（成本按 2026-12-01 人裁不判）；但无首 token、无同代码真实重复样本，不能可靠回答「更快 / 更稳」 |
| 6 无 key + 近似断网 | PASS | 清空三个 key + 死代理后 mock 3/3 成功；`sandbox-exec` 禁网下 `curl` 对照 exit 7，mock 仍成功 |

## 执行中发现并已修复

提交 `bb68bff`：

- `redact()` 的 `sk-` 正则误伤临时路径（`…-task-jfob…` 被截断），已收窄为带前置边界的模式。
- `report.md` 补 `provider` 行。
- `--review-report` 增加 21 字段完整性校验；缺字段返回 2。

修复后 16 passed；子代理复验场 1 / 2 / 4 / 6 通过。

## 判决

独立判决：**5.2 暂不能勾选**。场 5 的核心缺口是报告无法可靠支撑「更快 / 更稳」（成本已按人裁不判）：

1. `first_token_ms` 为 `null`（streaming 未接入）；`model_latency_ms` 只是非流式请求→响应，不是首 token。
2. 每任务只有 1 个真实样本，无同代码重复运行方差；mock 的稳定不能替代真实波动。
3. `peak_context` 是单次非压缩请求口径；`bytes_saved` 未测。

真实报告与命令见 `docs/verification/eval/2026-12-01/` 与 `docs/verification/e1-eval-runner-real-endpoint.md`；子代理原始记录在 `.tmp/uat-e1/`（临时，不入库）。

## 第二轮（2026-12-01，streaming 复验）

**背景**：`minihns run` 新增 `--stream`，`model/response.payload` 新增 durable `first_token_ms` / `streamed`；runner 传 `--stream` 并报 30 字段。真实基线已用 `openrouter` / `qwen/qwen3.8-27b` 重跑（`commit=6a34fea`），报告在 `docs/verification/eval/2026-12-01/<task>/report.json`。本轮不跑真实端点、不改 `src` / `tests` / `scripts`；mock 产物只落 `/tmp/uat2-*`。

### 场 1 三任务 mock 全跑 —— PASS

命令：`uv run python scripts/eval/run.py --task all --mode mock --out /tmp/uat2-mock`（exit 0）。

- 3/3 `success=true`：`cross-file-answer`（held-in，steps 4 / tool_calls 3）、`fix-tests`（held-in，3 / 2）、`small-refactor`（held-out，6 / 5）；`replay=0`。
- 每份报告 30 字段齐全（按 `REPORT_FIELDS` 逐项核对，无缺失）。
- `first_token_ms` 分别为 1.5 / 1.4 / 1.5 ms，`streamed=true`；mock 的毫秒数只证明字段接线，不当作性能读数。
- 运行前后 `git status --short -- src tests scripts/eval/tasks` 完全一致（仅一条本就不属于本轮的未跟踪 `tests/.DS_Store`），仓库未被污染。

### 场 2 未知任务 + 恒失败 check —— PASS

- `--task no-such-task` → `unknown task: no-such-task`，`available tasks: cross-file-answer, fix-tests, small-refactor`，exit 2。
- 临时任务（`prompt.md` / `workspace/` / 恒 `SystemExit(1)` 的 `check.py` / `meta.json` / `mock.json`）建在 `/tmp/uat2-eval/tasks/fail-check`，未入库；跑出 30 字段报告，`success=false`、`valid=false`、`steps=1`，`report.md` 的 Check output 如实展示 `intentional failure: check always fails`，没有把模型自报当成功。
- 缺口：`--task` 只在 `scripts/eval/tasks/` 下解析，没有 `--task-dir`，因此临时任务只能把 runner 复制到 `/tmp` 再跑（复制件 `parents[2]` 不是仓库根，`commit` 记为 `unknown`）。这是可用性缺口，不影响判决。

### 场 3 只读真实基线 —— PASS WITH FINDINGS

只读 `docs/verification/eval/2026-12-01/*/report.json` 三份：

| 任务 | split | success | replay | streamed | first_token_ms | model_latency_ms | ft < ml |
|---|---|---|---|---|---|---|---|
| fix-tests | held-in | true | 0 | true | 2462.7 | 25660.6 | 是 |
| cross-file-answer | held-in | true | 0 | true | 2329.8 | 10001.1 | 是 |
| small-refactor | held-out | true | 0 | true | 11681.6 | 27775.7 | 是 |

- 三份均 30 字段；`json` 与 `md` 均无 `sk-` 密钥；held-in / held-out 分列正确；`cost_usd` / `bytes_saved` 按契约仍为 `null`。
- 首 token 已非 `null`，且严格小于同任务 `model_latency_ms`，上一轮场 5 的「无首 token」缺口在本轮关闭。
- 缺口 1：同日期目录下的 `docs/verification/eval/2026-12-01/mock/` 仍是 streaming 前的 **29 字段**旧产物（无 `streamed`、`first_token_ms=null`），与本轮 30 字段口径不一致，容易误读。
- 缺口 2：三份真实报告是**未提交的工作区改动**（`git status` 显示 `M`），HEAD 上同路径文件仍是旧 29 字段版本；`commit=6a34fea` 只表示运行代码版本，产物本身尚未随提交固化。

### 场 4 复核写回 —— PASS WITH FINDINGS

- 真实报告副本 + `--review-status pass` → `valid=true`、`human_review.status=pass`，exit 0。
- mock 报告（30 字段）副本 + `--review-status pass` → exit 0，但 `valid=false`（mock 永远不 valid），符合契约。
- 删掉 `first_token_ms` 的副本 → `report missing fields: first_token_ms`，exit 2。
- 缺口（同上一轮）：完整性校验只判字段**存在**，不判类型；`first_token_ms` 若被写成字符串仍会通过。本轮未观察到错误行为，仅记账。

### 场 5 用报告做判断 —— PASS WITH FINDINGS（补跑真实重复后重判）

补跑授权后，同一任务 `small-refactor` 有三次真实读数（均 30 字段、`provider=openrouter`、`streamed=true`、无密钥）：

| # | commit | success | steps | tool_calls | in + cache_read + cache_write + out = total | first_token_ms | model_latency_ms | peak_context | max_conc | wall_clock | replay |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 6a34fea | true | 5 | 8 | 8551 + 13056 + 0 + 715 = **22322** | 11681.6 | 27775.7 | 4904 | 3 | 28.454s | 0 |
| 2 | 917232f | true | 5 | 6 | 8125 + 12544 + 0 + 431 = **21100** | 4057.8 | 13103.6 | 4395 | 2 | 13.883s | 0 |
| 3 | 917232f | true | 5 | 8 | 1706 + 20016 + 0 + 871 = **22593** | 1753.1 | 18803.7 | 4753 | 3 | 19.470s | 0 |

- **更快**：三跑的 `first_token_ms` 为 11681.6 / 4057.8 / 1753.1 ms，`model_latency_ms` 为 27775.7 / 13103.6 / 18803.7 ms，且三跑都满足 `first_token_ms < model_latency_ms`；首 token 与总延迟现在都是可读的真实值，可以给出这一任务的速度分布（首 token 约 1.8–11.7 s，总延迟约 13–28 s）。
- **更省**：四次 token 分项都单列，总量 22322 / 21100 / 22593（均值 22005，极差 1493，约 6.6% 波动），主项是 `cache_read_tokens`（13056 / 12544 / 20016）；`cost_usd` 按 2026-12-01 人裁不判。可以比较 token 用量与波动。
- **更稳**：三跑 `success` 全 true、`steps` 全 5、`replay` 全 0；`tool_calls` 8 / 6 / 8，`peak_context` 4904 / 4395 / 4753，token 总量波动 6.6%；任务成败与规模稳定，工具调用次数与耗时存在真实波动。这回答了「更稳」。

判决：**PASS WITH FINDINGS**。上一轮「真实单样本、无重复运行方差」的核心缺口已被三次同任务真实读数关闭；判据要求的三项现在都能从报告读出。

Findings（如实保留，不粉饰）：

1. **三次是「同代码重复」，不是 A/B 对照**：`git diff --stat 6a34fea 917232f -- src scripts` 为空，917232f 只改了 docs / 基线 / tasks；因此这组数据证明的是**重复性与波动范围**，不能把差异归因给某个代码改动。要回答「某改动是否更快 / 更省」，仍需一对改动前后的真实运行。
2. **单样本仍不可靠**：首 token 在 1.75–11.68 s 间摆动（约 6.7 倍），`tool_calls` 6/8 波动；任何「更快 / 更稳」的结论都应基于多次重复或中位数，不能只看一次。
3. **证据尚未全部固化**：`repeat-2/`、`repeat-3/` 两份报告目前是未跟踪文件，需提交后才与基线一样可追溯。

### 场 6 断网跑 mock —— PASS

- 清空 `OPENROUTER_API_KEY` / `MINIHNS_API_KEY` / `DEEPSEEK_API_KEY`，并在 `sandbox-exec` 的 `deny network*` 下重跑场 1 命令（输出 `/tmp/uat2-netless`）。
- 网络隔离对照：代理清空后 `curl https://example.com` 返回 exit 6（`Could not resolve host`），证明沙箱确实断网；mock 在同策略下 3/3 `success=true`，`provider=mock`、`mode=mock`、30 字段、`streamed=true`，`json` 与 `md` 均无密钥。
- 运行环境本身还带着指向死代理 `127.0.0.1:7897` 的 `HTTP(S)_PROXY`，mock 仍成功，进一步说明 mock 路径不发起真实请求。

### 第二轮汇总

| 场 | 判定 | 一句话 |
|---|---|---|
| 1 | PASS | 3/3 success，30 字段，first_token 非 null，仓库未变 |
| 2 | PASS | 未知任务 exit 2 并列出可用任务；恒失败 check `success=false` / `valid=false` |
| 3 | PASS WITH FINDINGS | 30 字段 / split / replay / 无密钥达标，first_token < model_latency；旧 mock 29 字段与真实报告未提交 |
| 4 | PASS WITH FINDINGS | real→valid=true、mock→false、缺字段→exit 2；只查字段存在不查类型 |
| 5 | PASS WITH FINDINGS | 补跑三次同任务真实读数后，更快 / 更省 / 更稳均可读；三次为同代码重复非 A/B，单样本波动大 |
| 6 | PASS | 真断网 + 清 key 下 3/3 success，无密钥 |

`openspec/changes/e1-eval-runner/tasks.md` 的 5.2 仍**不勾选**，由主线程按上述判决裁决。
