# e1-trace-contract：per-step 决策摘要 + 9b54f9d9 2×2 factorial 方案

## Context

上一轮讨论确认：现有 eval 只把轨迹级指标横向对比，无法细粒度归因到模块，优化仍是开环。要走向内环，第一步是**把已有 session JSONL 派生成每步决策摘要**，让“哪一步、模型为什么停、调了哪个工具、有没有压缩/围栏/审批”成为可机器读取的证据；组件缝与反事实 replay 是后续 E2 的事，本次不碰内核。

`9b54f9d9` 是 GAIA L3 文件解析题，24 步预算下 n=3 只有 1/3 成功，两次 24/24 截断；它正好用来检验“步预算”与“压缩策略”两个可调模块的边际效应。需要一份 2×2 factorial 方案，把实验口径钉死，避免再出现“试出好效果就存 checkpoint”的开环归因。

本 change 的硬约束：**不改自有 JSONL 格式、不动 `src/mini_harness`**；`steps.json` 是 eval 侧只读派生。

## 变更清单

### 1. 新增 `scripts/eval/steps.py`

只读派生模块，公开接口：

- `derive_steps(records: Sequence[object], *, source: str, source_sha256: str) -> dict[str, object]`
- `source_sha256(path: Path) -> str`
- `write_steps(out_dir: Path, session_log: Path | None) -> Path | None`（`None` 日志返回 `None`）

派生口径：

- 按 `payload.step_id` 分组，保持首次出现顺序；缺失 `step/start` 的记录也建 step 条目，标 `complete=false`。
- 每步字段：`step_id`、`index`、`start_ts`/`end_ts`/`duration_ms`、`stop_reason`、`complete`、`model`、`tools`、`compactions`、`errors`、`tool_call_count`、`tool_result_count`、`compacted`/`fenced`/`aborted`/`provider_error`。
- `model`：`responses[]`（每条含 `purpose`、`finish_reason`、`streamed`、`first_token_ms`、`tool_call_count`、`content_hash`、`usage`）与 `usage_total`。
- `tools[]`：以 `tool_call_id` 把 `tool/call` 与 `tool/result`/`tool/cancelled`/`approval/response`/`error/fence` 配对；字段 `tool_call_id`、`name`、`arguments_hash`、`outcome`、`result_hash`、`approval`、`fence_code`、`cancelled`。
- `compactions[]`：`tokens_before`、`tokens_after`、`tokens_saved`、`shadowed_range`、`summary_hash`。
- 顶层：`schema_version=1`、`source`、`source_sha256`、`session_id`、`entry`、`max_steps`、`window`、`step_count`、`steps`。
- 只存哈希不存正文，避免密钥/大文本进报告；哈希用 `sha256` + JSON `sort_keys` 规范化。
- 确定性：同一输入两份输出逐字节相等。

### 2. 接入 `scripts/eval/run.py`

- 在 `write_report(...)` 之后调用 `step_summary.write_steps(out_dir, session_log)`。
- 日志存在 ⇒ 写 `<out>/steps.json`；`--mode null` 无日志 ⇒ 不写（报告里不加字段，避免动 `FIELDS`）。
- security 双跑时每个 variant 目录各写一份，合成 `report.json` 形状不变。

### 3. 测试（先红后绿）

- 新增 `scripts/eval/tests/test_steps.py`：分组与顺序、工具配对、压缩归到当前步、围栏/错误归因、审批决策、缺失字段容错、usage 聚合、`purpose=compaction` 回复、源 JSONL 前后字节不变、`write_steps` 写盘与无日志返回 `None`。
- `scripts/eval/tests/test_runner.py` 加一条：mock 跑 `fix-tests` 后 `steps.json` 存在且 `step_count==3`、首步有工具配对。
- 运行：`uv run pytest scripts/eval/tests -q`。

### 4. OpenSpec 三件同步

- `openspec/changes/e1-trace-contract/proposal.md`：What Changes 增加“派生 `steps.json` 每步决策摘要”；Non-goals 明确不改事件日志、不新增内核事件。
- `specs/eval/spec.md`：新增 Requirement「每步决策摘要（派生）」，含四个 Scenario（工具配对、压缩归因、缺失字段、源不变）。
- `tasks.md`：新增 1.4–1.6（实现/契约测试/runner 接线）与 3.3（分组与配对判据）。

### 5. 文档落盘

- `docs/verification/e1-trace-contract-dsh-review.md`：十项检查表，逐项 `deferred`（DSH 无 eval runner、无派生步摘要），明确步骤摘要为 mini 自建、不声称对齐。
- `docs/verification/e1-trace-contract-contract.md`：冻结 `steps.json` 形状、六条判据、测试策略、不验什么、风险。
- `docs/verification/e1-trace-contract-factorial-design.md`：2×2 方案（见下）。
- `docs/verification/e1-trace-contract-uat.md`：加一行“steps.json 每步决策摘要可读”场次，观察表留空，不预填结论。
- `scripts/eval/README.md`：补 `steps.json` 字段与只读说明。

### 6. 2×2 factorial 方案要点（写进 design 文档）

- 因子 A：步预算 `{24, 40}`；因子 B：压缩策略 `{default: threshold 0.8/retain 0.16, aggressive: 0.6/0.08}`；固定 `window=16000` 保证压缩能触发。
- 关键约束：runner 的 `task_digest`/run 命令把任务 `meta.json` 的 `run_args` 追加在 `--run-arg` 之后，故 `--run-arg=--max-steps=40` 会被 meta 的 24 覆盖；需在 `.tmp` 准备两份任务副本，仅改 `meta.json` 的 `--max-steps`。
- B 用两份 `mini.config.toml`，经 `--run-arg=--config=<abs>` 注入；不修改仓库任务。
- 12 次 = 4 cell × n=3；先跑 1 次 aggressive 验证 `steps.json.compactions` 非空，若压缩未触发则把 B 改成窗口 8000 或工具输出截断并重写方案（不静默改口径）。
- 指标：`success`、`steps`、`compaction_count`、`tokens_saved`、`peak_context`、`failure_tags`、`cost_usd`，逐 run 来自 `report.json` + `steps.json`。
- 统计：无 seed/temperature 旋钮，不能做配对 McNemar；二值结果用 2×2 计数 + Fisher 精确检验/Wilson CI，连续量用 bootstrap 差值或 Mann-Whitney；n=3 只作方向性证据，不进完成判据。
- 成本 ~12 × $0.015 ≈ $0.18；遇 provider 403 中止并作废该批。

## 不做

- 不改 `src/mini_harness`、不改事件 JSONL、不新增内核事件类型。
- 不实现组件缝/反事实 replay（属 E2，需单独 ADR/change）。
- 不归档：真实端点、UAT、变异、Learning Gate 四项未做前保持 change 打开。

## 验证

1. `uv run pytest scripts/eval/tests -q` 全绿。
2. `uv run pytest scripts/eval/tests/test_steps.py -q` 单独复跑。
3. 四道门禁：`uv run ruff format --diff src tests`、`uv run ruff check src tests`、`uv run mypy --strict src`、coverage 三步（三步不可拆）。
4. 手工：`uv run python scripts/eval/run.py --task fix-tests --mode mock --out /tmp/steps-check`，确认 `/tmp/steps-check/steps.json` 的 `step_count`、工具配对、`source_sha256` 可解释。
