# e1-failure-attribution — 变异测试

**日期**：2026-12-02　**范围**：`scripts/eval/attribute.py` 的五类规则与 judge 门槛。
**判据**：每个变异必须被至少一条测试杀死；还原后 `scripts/eval/tests` 回到 90 passed。

## 变异记录

| # | 变异 | 改法 | 变红的测试 | 结果 |
|---|---|---|---|---|
| 1 | 验证判据放宽 | `VERIFY_TOOLS` 加入 `bash` | `test_attribute_no_verification_sees_non_error_outcome`（`no_verification` 消失） | 杀死 |
| 2 | 压缩前后不比较路径 | `read_paths(before) & read_paths(after)` → 只看 after | `test_attribute_loss_of_context_ignores_new_paths`（新路径误报） | 杀死 |
| 3 | 重复阈值失效 | `count >= 3` → `count >= 99` | `test_attribute_step_repetition_non_consecutive`（非连续 3 次不命中） | 杀死 |
| 4 | κ 门槛失效 | `JUDGE_MIN_KAPPA = 0.7` → `0.0` | `test_judge_calibration_thresholds`（κ=0.69 被当作已校准） | 杀死 |

## 基线

- 变异前：88 passed；补上 `loss_of_context` 新路径反例与 `step_repetition` 非连续用例后 90 passed。
- 每次变异先确认目标测试变红，再用 `Edit` 还原；最终全量测试 90 passed。
