# e1-failure-attribution — UAT 证据清单

执行：独立执行代理（非实现者），2026-12-02，分支 `change/e1-failure-attribution`，HEAD `68ae469`。
本目录只含证据，未修改任何实现代码。

| 场 | 命令（仓库根目录执行） | 产物 | 判定 |
|---|---|---|---|
| 1 | `uv run python docs/verification/e1-failure-attribution-uat-evidence/scene1/e1_scene1_five_tag_fixtures.py scripts/eval/attribute.py` | `scene1/output.json` | PASS |
| 2 | `uv run python scripts/eval/run.py --compare docs/verification/e1-failure-attribution-evidence/real/report.json /tmp/e1_scene2_B.json --out docs/verification/e1-failure-attribution-uat-evidence/scene2/compare` | `scene2/compare/compare.json`、`scene2/compare/compare.md`、`scene2/B.json`（合成对照臂副本） | PASS |
| 3 | `uv run python docs/verification/e1-failure-attribution-uat-evidence/scene3/e1_scene3_judge_fields.py` | `scene3/output.json` | PASS |

## 各场说明

### scene1

用 `importlib` 载入 `scripts/eval/attribute.py`（未改代码），手工构造 records：

- 正例：`premature_termination`（末条 `model/response` 的 `tool_calls` 为空）、`premature_termination_MAX_STEPS`（末条 response 有 `tool_calls` + 末条 `step/end.stop_reason="MAX_STEPS"`）、`no_verification`（`write` 后无 `read/grep/glob`，写结果词为 `TOOL_ARGS_INVALID`）、`loss_of_context`（压缩前后读同一 `file_path`）、`step_repetition`（同工具同参 3 次）、`reasoning_action_mismatch`（非末条 response 含「我会」且无 `tool_calls`）。
- 每类一条反例，设计上尽量只让目标类可能命中（例如 loss 反例压缩后只读另一个路径；step 反例是非连续的 2 次同参）。
- 读数：六个正例的 `positive_tags` 均**恰为**目标标签一项；六个反例的 `negative_tags` 均为 `[]`。

### scene2

- A：`docs/verification/e1-failure-attribution-evidence/real/report.json`（真实端点失败报告，`failure_tags=["premature_termination"]`）。
- B：**合成对照臂**——A 的副本，仅把 `failure_tags` 改为 `["no_verification","step_repetition"]`，用于验证 compare 的计数差与主因选择；B 不是真实运行产物。原始 B 生成于 `/tmp/e1_scene2_B.json`，副本见 `scene2/B.json`（因此 `compare.json` 中 `b.path` 记录的是 /tmp 路径）。
- 读数：exit 0；`failure.premature_termination.delta=-1`、`failure.no_verification.delta=1`、`failure.step_repetition.delta=1`；`primary_failure="no_verification"`（两个 +1 并列，按 `FAILURE_PRIORITY` 顺序取靠前者，与实现一致）。

### scene3

- `judge_fields(None)` → `(None, "未校准（无校准产物）")`
- `judge_fields((0.5, 60))` → `(None, "未校准（κ=0.5 < 0.7）")`
- `judge_fields((0.8, 40))` → `(None, "未校准（人标样本 N<50）")`
- `judge_fields((0.8, 60))` → `(None, "已校准但 judge 默认关闭")`
- 真实报告：`judge_failure_tags=null`、`judge_reason="未校准（无校准产物）"`，与契约第 2 节一致。
