# subagent-structured-receipt：变异测试（一轮）

- 时间：2026-12-20（GMT+8），基线 `change/subagent-structured-receipt@59ee2872`
- 判据：`uv run --frozen pytest -q tests/test_subagent.py tests/test_cli_subagent.py`（约 21 s，57 passed）
- 范围：design §5 的七个坏法种子（子 id / 计数互换 / 坏日志 / 诊断分段 / 版本位 / 派发前假 id / 回执进正文）
- 结果：**7 个种子里 6 个直接被现有判据杀死；1 个（M2）存活——夹具让两个计数恰好相等，补一条取值可区分的判据后杀死**。每次变异后还原并确认回到基线（还原前看过 `git status`）。

| # | 变异 | 期望被杀原因 | 判决 |
|---|---|---|---|
| M1 | `_receipt` 的 `child_session_id` 写成父会话 id | 回执指错子会话 | KILLED：`test_a_successful_delegation_carries_a_structured_receipt`、`test_a_failed_delegation_still_carries_a_receipt_with_its_reason`、`test_a_dispatch_rejected_before_spawn_carries_an_empty_receipt`、`test_a_child_approval_is_unavailable`、`test_the_parent_stream_does_not_forward_child_events`、`test_the_receipt_reaches_the_parent_history` |
| M2 | `_receipt` 的 `turns` / `steps` 互换 | 两个计数各指一边 | 存活 → 补判据后 KILLED：原成功夹具里子会话只跑一步，`turns == steps == 1`，互换不可观察；把它改成「读一次再回答」（1 轮 2 步）并钉死 `turns == 1`、`steps == 2` 后，变异下红在 `assert 2 == 1` |
| M3 | `_child_counts` 读到坏日志时抛 `RuntimeError` | 回执不许把成功委派变成失败 | KILLED：`test_a_broken_child_log_does_not_fail_the_delegation`（`assert 'INTERNAL_ERROR' == 'MODEL_COMPLETED'`）、`test_a_child_whose_log_becomes_unreadable_leaves_no_running_entry`（会话没回到 idle） |
| M4 | 诊断段并到最终文本段同一行（`segments[-1] += detail`） | 诊断与正文分属不同行 | KILLED：`test_a_failed_delegation_puts_its_diagnosis_on_its_own_line`、`test_a_child_approval_is_unavailable` |
| M5 | `_receipt` 漏写 `receipt` 版本位 | 八键与版本号 | KILLED：`test_a_successful_delegation_carries_a_structured_receipt`（键集合少一个）、`test_the_receipt_reaches_the_parent_history`（`KeyError: 'receipt'`） |
| M6 | 派发前失败也填一个假 `child_session_id` | 「没派出去」与「派出去了但失败」可区分 | KILLED：`test_a_dispatch_rejected_before_spawn_carries_an_empty_receipt`（`assert 'child-unknown' == ''`） |
| M7 | 回执序列化后拼进 `content` | 回执不进模型可见正文 | KILLED：10 条（`test_a_successful_delegation_speaks_in_fixed_segments`、`test_a_failed_delegation_puts_its_diagnosis_on_its_own_line`、`test_a_child_approval_is_unavailable`、`test_two_subagents_run_in_parallel`、`test_a_completed_child_result_survives_parent_cancel`、`test_a_child_without_final_text_still_returns_a_result`、`test_a_fake_policy_changes_the_delegation_result`、`test_a_raising_child_started_callback_does_not_block_spawn`、`test_subagent_result_is_the_final_text_not_the_child_log` 等） |

## 存活变异说明了什么

**M2**：`turns` / `steps` 是同一份回执里两个同构计数，判据只断「各自等于日志里对应条数」时，夹具若让两者取值相同，互换就是 dud。补的判据不是再加一条「等于日志」，而是让夹具制造差异（子会话先 `read` 再回答：1 轮 2 步），再把两个值钉死。这类「同构字段」的变异要在**取值可区分**的夹具上判。

## 收尾

- 还原后 `git status --short` 只剩 `tests/test_subagent.py`（+5 / −1：成功回执夹具加一次 `read`，钉 `turns == 1`、`steps == 2`）；`src/` 零改动。
- 新判据先确认「在变异下红」（`assert 2 == 1`），再确认「还原后绿」（57 passed）。
- 收尾门禁（补判据后全量）：1559 passed / 29 skipped、`TOTAL 94.23%`、`ruff format --diff` / `ruff check` / `mypy --strict` 全绿。
