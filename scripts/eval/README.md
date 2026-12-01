# E1 评测与观测（支撑轨）

**定位**：配套能力，不是核心运行时。这里量的是「更快、更省、更稳」，不是「功能对不对」——功能对不对由七个 seam 的判据与「mock / 真实 / UAT」三半回答（ADR-0034）。**不进四道门禁、不作为归档条件、不进 CI。**

## 跑什么

六个最小任务，按 `meta.json` 分 held-in / held-out：

1. **单文件修完并跑测试**：`fix-tests`（held-in）——`calc.py` 两个 TODO，判 pytest 通过、只改 `calc.py`。
2. **跨文件回答**：`cross-file-answer`（held-in）——三份文档 + 一个综合问题，判读取覆盖、只读、最终答复含关键事实。
3. **小重构**：`small-refactor`（held-out）——两个文件各改一处 + 一次 bash 跑测试，判 pytest 通过、两个源文件被改、工具调用数。
4. **办公汇总**：`office-quarterly-report`（held-in）——CSV + 口径说明 → 汇总报告，判计算值、读取覆盖、只新增 `report.md`。
5. **多跳检索**：`multi-hop-supply-chain`（held-in）——四份文档链式推理出交付结论，判四跳事实、只读。
6. **客服分诊**：`support-ticket-triage`（held-in）——政策 + 工单 → 升级/退款决策与回复，判政策依据与回复要点。

第 4–6 个任务按 OfficeBench、MuSiQue / FRAMES / GAIA、τ-bench 的公开任务形状自建，不是原始子集；来源与适配差异见 `docs/reference/eval-task-sources.md`。

## 任务格式

```text
scripts/eval/tasks/<task-id>/
├── prompt.md          # 给 agent 的任务指令
├── workspace/         # 初始状态，复制到临时目录后交给 agent
├── check.py           # 判定器；cwd=复制后的 workspace，退出 0 = success
├── meta.json          # {"split": "held-in"} 或 {"split": "held-out"}
└── mock.json          # 可选，仅 mock 模式
```

- `check.py` 可跑 pytest、做文件 diff、读 `EVAL_SESSION_LOG` 数 `read` / `write` / `bash` 与看最终答复。
- `mock.json` 是模型行为脚本，不是答案；实际执行记录在 `sessions/<id>.jsonl`。
- runner 启动前按 held-out 的 `prompt.md` + `workspace/` 文本扫描 held-in，命中 ≥20 字符的行就报 `leak` 并退出 2。

## 怎么跑

```bash
# mock：确定性，日常自检
uv run python scripts/eval/run.py --task all --mode mock --out .tmp/eval

# 单任务
uv run python scripts/eval/run.py --task fix-tests --mode mock --out .tmp/eval-fix

# 真实端点（按需、人跑；密钥只从环境变量读）
set -a && . ~/.config/minihns/openrouter.env && set +a
uv run python scripts/eval/run.py --task all --mode real \
  --provider openrouter --model qwen/qwen3.8-27b \
  --api-key-env OPENROUTER_API_KEY \
  --out docs/verification/eval/$(date +%F)
```

`--task all` 每个任务写 `<out>/<task>/report.json`；单任务写 `<out>/report.json`。

人复核后写回报告：

```bash
uv run python scripts/eval/run.py \
  --review-report docs/verification/eval/2026-12-01/small-refactor/report.json \
  --review-status pass --review-note "复核人：..."
```

mock 报告即使复核 pass 也保持 `valid=false`；只有 real 报告复核 pass 才 `valid=true`。

## Harbor adapter

容器内的 adapter 入口是 `scripts/eval/harbor_adapter.py`，只转交不判成功：

```bash
uv run python scripts/eval/harbor_adapter.py \
  --workspace /app \
  --instruction-file /app/instruction.md \
  --logs-dir /logs/agent \
  --timeout-sec 600 \
  --provider openrouter --model qwen/qwen3.8-27b \
  --api-key-env OPENROUTER_API_KEY \
  --minihns-command minihns
```

它把会话 JSONL、`agent.stdout.log` / `agent.stderr.log`（已脱敏）与 `agent_result.json` 写到 `--logs-dir`，不碰 `/logs/verifier`；reward 与 success 由 Harbor 的 `tests/test.sh` 决定。超时返回 124 并写 `timed_out=true`。契约与 deferred 项见 `docs/verification/e1-terminal-bench-adapter-contract.md`。

## 同任务 A/B

同一任务、同一模式跑两配置，再对比：

```bash
uv run python scripts/eval/run.py --task fix-tests --mode mock \
  --config-label A --out .tmp/ab/a
uv run python scripts/eval/run.py --task fix-tests --mode mock \
  --config-label B --run-arg=--max-steps=4 --out .tmp/ab/b
uv run python scripts/eval/run.py \
  --compare .tmp/ab/a/report.json .tmp/ab/b/report.json --out .tmp/ab
```

- `--config-label` 写进报告的 `config.label`；`--run-arg` 原样追加给 `minihns run`，写进 `config.run_args`。带 `--` 的参数用 `--run-arg=--flag=value` 形式。
- `--compare` 只在 `task` / `split` / `mode` 一致时工作；`commit` 不同只警告。产物是 `compare.json` / `compare.md`，含逐指标 A/B/差值/百分比与三项归因：更快（`model_latency_ms`，缺失回退 `wall_clock`）、更省（四项 token 之和）、更稳（只看 success；相同则 `insufficient`）。
- 每侧只有 1 次运行，归因是描述性的，不是统计显著结论。

## 报告字段

`report.json` 固定 31 字段：

- 运行信息：`commit`、`provider`、`task`、`split`、`mode`、`config`（`label` + `run_args`）
- 判定：`success`、`human_review`、`valid`
- 规模：`steps`、`tool_calls`、`input_tokens`（未缓存输入）、`cache_read_tokens`、`cache_write_tokens`、`output_tokens`
- 模型时间：`first_token_ms`（流式接入前为 `null`）、`model_latency_ms`（非流式请求→响应）
- 上下文：`peak_context`（未缓存 + cache read + cache write 的最大值）、`compaction_count`、`tokens_saved`、`bytes_saved`（未测，恒 `null`）
- 时间：`wall_clock`（总秒）、`agent_ms`、`check_ms`、`replay_ms`
- 并发与交互：`max_concurrency`、`approvals`、`denials`
- 一致性：`replay`
- 成本：`cost_usd`（传了单价才有；未缓存 + cache read/write 都按 input 单价近似，否则 `null`）

`human_review` 默认 `null`；人复核后写成 `{"status": "pass" | "fail", "note": "..."}`。`valid` 默认 `false`，只有真实运行且人复核通过才为 `true`；mock 永远 `false`。

成本需要显式传单价（每百万 token 美元）：

```bash
uv run python scripts/eval/run.py --task all --mode real ... \
  --input-price-per-mtok 0.30 --output-price-per-mtok 1.20
```

## 两种模式

- **mock**：确定性、日常可跑；用 fixture provider，不看真实模型质量。
- **真实**：按需、人跑、不进 CI；密钥只从环境变量读，报告不写密钥。

## 不做什么

公开榜单、CI 门禁、按模型排名、自动调参、把评测结果当验收判据。
