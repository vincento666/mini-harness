# release-0.2.0 变异测试记录

- 分支：`release/0.2.0` @ `d55c22ce`；方法：改坏一处实现 → 跑该 seam 的测试 → 记录哪些测试变红 → 还原 → 确认回到基线（还原前 `git diff --stat` 为空）。
- 每个变异都改变可观察行为（非 dud mutant）。

| 编号 | 变异 / 改法 | 改的文件 | 变红的测试（读数） | 判定 |
| --- | --- | --- | --- | --- |
| M1 | 跨端点隔离：把 `reuse_current` 的 `base_url` 比较拿掉（`reuse_current = current_endpoint is not None`），换 `base_url` 也沿用旧端点记录 | `src/mini_harness/session/host.py` L1045 | `tests/test_cli_host_providers.py::test_switching_to_another_base_url_does_not_borrow_the_stored_token` FAILED（断言 400 得到 200，响应 `api_key_env` 借用了旧端点密钥名）；`1 failed, 34 passed in 4.74s` | 杀死 |
| M2 | 失败子会话兜底：删掉 `register_child_session` 里 `LogReadFailure`/空日志的兜底登记分支（直接 `return`） | `src/mini_harness/session/host.py` L638–639 | `tests/test_cli_subagent.py::test_a_failed_child_with_a_broken_log_is_still_queryable_as_ended`（父会话名下没有出现 ended 子会话）与 `test_a_child_whose_log_becomes_unreadable_leaves_an_ended_entry`（`assert 0 == 1`）FAILED；`2 failed, 90 passed in 99.43s` | 杀死 |
| M3 | TTFT 流式态可达：`ttftOf` 在 `ttft.ms === null` 时返回 `null`（不露 `…`） | `shell/src/components/UsageBar.tsx` L38 | `tests/components/UsageBar.test.tsx` 两条 FAIL：`没有 usage 但请求已发出时，组合里 TPOT 与 TTFT 各显示 …（流式态可达）`、`TTFT 只有请求、还没到首块时显示 …；没有步时不渲染该组`；`2 failed | 11 passed (13)` | 杀死 |

还原确认：`git diff --stat` 为空；复跑 `test_switching_to_another_base_url_does_not_borrow_the_stored_token` → `1 passed`，`UsageBar.test.tsx` → `13 passed (1 file)`。
本轮 3 个变异全部被测试杀死，无存活变异，无需补测。
