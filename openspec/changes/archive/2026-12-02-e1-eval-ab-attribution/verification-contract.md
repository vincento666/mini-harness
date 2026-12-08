# e1-eval-ab-attribution 验证契约

**状态**：2026-12-02 propose 时立。评测不进四道门禁（ADR-0034），验收按 mock 契约测试 + mock A/B smoke + 人跑 UAT。

## 被测行为

1. **配置身份**：`--config-label` 与 `--run-arg` 写入 `report.json.config`；`--run-arg` 原样追加到 `minihns run`。
2. **可比性**：`--compare` 只在 `task` / `split` / `mode` 一致时工作；不一致非 0 且不写产物；`commit` 不同只警告。
3. **对比产物**：`compare.json` 含两侧报告路径、`config`、逐指标 `{a, b, delta, pct}` 与 `faster` / `cheaper` / `stabler`；`compare.md` 同内容可读版。
4. **诚实边界**：`samples_per_side=1`；`note` 声明描述性、非统计显著；归因不写成「配置导致」。
5. **口径**：更快看 `model_latency_ms`（缺失回退 `wall_clock`）；更省看 `input + cache_read + cache_write + output`；更稳只看 `success` 是否不同，相同则 `insufficient`。

## 测试策略

- `scripts/eval/tests/test_runner.py`：`config` 字段、run-arg 透传、compare 正常路径、task/mode 不一致拒绝、归因方向（构造两份已填报告）。
- 变异（收尾）：配置不落报告、不可比不拒、faster 方向反转 —— 每个至少被一条测试杀死。

## 不验证什么

- 统计显著性、重复采样、自动选配置。
- 真实端点上的性能结论（单次、花钱，需人跑）。
- 内核行为；本 change 只改 `scripts/eval/`。
