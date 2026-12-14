# session-model-switch：变异一轮

**日期**：2026-12-14。**执行**：逐条手动改坏 → 跑对应用例 → 立即还原，每次还原后 `git status` / `git diff` 为空再进下一条（用户事前明确授权；自动脚本被安全策略拒绝）。

判据：每个变异改变可观察行为，且被至少一条测试杀死。6/6 被杀，无存活变异。

| # | 变异 / 改法 | 变红的测试 | 观察到的失败 |
|---|---|---|---|
| M1 | `turn_loop._request_payload` 删掉 `"window": settings.window` | `test_turn_loop.py::test_model_request_records_the_selection_used_for_the_step` | `KeyError: 'window'` |
| M2 | `host._apply_pending` 在入口直接 `return`（待生效选择永不装上） | `test_the_next_turn_uses_the_new_selection`、`test_the_new_window_drives_the_compaction_line` | `assert 128000 == 64000`；日志里没有 `compaction/summary` |
| M3 | `host.select_model` 把 `unavailable` 也映射成 `INVALID_ARGUMENT` | `test_a_rejected_switch_uses_the_right_code[{\"provider\": \"openai\"}-MODEL_UNAVAILABLE]` | `- MODEL_UNAVAILABLE + INVALID_ARGUMENT` |
| M4 | `host._reassemble_session` 不把最后一条请求覆盖进 `restored` | `test_resume_after_a_restart_keeps_the_last_selection` | resume 直接 400：`--provider mock 需要 --fixture`（fixture 只活在 `model/request` 里） |
| M5 | 壳 `currentSelection` 改成从头遍历（取第一条） | `session-view.test.ts`「取最后一条带 provider 的请求」 | 1 failed / 19 passed |
| M6 | composer 的 `pendingModel` 恒为 `null`（永不显示「待生效」） | `Composer.test.tsx`「模型控件显示当前选择，切换后标待生效…」 | 1 failed / 8 passed |

## 还原确认

- 每步 `git checkout` 未参与（手动还原原行）；整轮结束后 `git status --short` 只剩两个既有的未跟踪 `architecture-review-*.md`，`git diff --stat` 为空。
- 基线复跑：`tests/test_turn_loop.py::test_model_request_records_the_selection_used_for_the_step` + `tests/test_cli_host_model.py` 21 passed；`session-view.test.ts` + `Composer.test.tsx` 全绿。
