# e1-failure-attribution — UAT 场次手册

**状态**：2026-12-02 独立执行代理完成三场，均 PASS（判决见 `e1-failure-attribution-judgment-independent.md`）。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 五类 fixture 轨迹 | 逐类精确命中 | 标签是否可解释 |
| 2 | compare 两份失败报告 | attribution 指出失败类别 | 是否回答「为什么」 |
| 3 | 未校准 judge | 字段 null 且写原因 | 是否会被误当结论 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 独立执行代理 | `uv run python .../scene1/e1_scene1_five_tag_fixtures.py scripts/eval/attribute.py` | 五类正例各只命中目标标签；六条反例均为 `[]`；`TOOL_ARGS_INVALID` 与 MAX_STEPS 两变体均命中 | PASS |
| 2 | 2026-12-02 | 独立执行代理 | `uv run python scripts/eval/run.py --compare <real/report.json> /tmp/e1_scene2_B.json --out .../scene2/compare` | exit 0；`no_verification.delta=1`、`step_repetition.delta=1`、`premature_termination.delta=-1`；`primary_failure=no_verification`（并列按实现顺序） | PASS |
| 3 | 2026-12-02 | 独立执行代理 | `uv run python .../scene3/e1_scene3_judge_fields.py` | 四种入参 reason 与契约第 2 节逐字一致；真实报告 `judge_failure_tags=null` 且 reason 可读 | PASS |
