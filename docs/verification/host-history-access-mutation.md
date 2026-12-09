# host-history-access 变异测试

**日期**：2026-12-09。对象：`src/mini_harness/cli/host.py`、`src/mini_harness/session/host.py`。
判据来源：`tests/test_cli_host_history.py`（seam ⑥，10 条）。每个变异单独施加 →
跑该文件 → 记录变红的测试 → `git checkout --` 还原（还原前确认工作区只有变异本身）。

| # | 变异（改法） | 变红的测试 | 结论 |
|---|---|---|---|
| M1 | 只读回放送完记录后不发 `stream/end(history_complete)`（删掉终止帧） | `test_history_replays_after_restart_without_writing`、`test_history_ignores_path_parameters`、`test_history_of_a_live_session_is_bounded` | 杀死 |
| M2 | `?from=N` 也按半开处理（不 `- 1`），起点整体后移一条 | `test_history_cursor_and_error_envelope`（`4 != 3`）、`test_history_replays_after_restart_without_writing`、`test_history_ignores_path_parameters` | 杀死 |
| M3 | 索引条件放宽成「日志里出现过 `session/end`」（不看末条） | `test_a_resumed_tail_without_session_end_is_not_indexed`（resume 200 而非 404） | 杀死 |
| M4 | 远程固定根不比较日志 workspace，静默改根 | `test_remote_fixed_root_conflict_is_400`（200 而非 400） | 杀死 |
| M5 | 回放时对索引日志做 `path.touch()`（只读顺手写 mtime） | `test_history_replays_after_restart_without_writing`（mtime 不等） | 杀死 |

**结论**：5 个变异全部被至少一条判据杀死，没有存活变异。M2/M3/M5 直接对应
verification-contract 的坏法 3（兄弟项：漏帧）、5、2 族；M4 对应坏法 6。还原后
`pytest tests/test_cli_host_history.py` 回到 10 passed。
