# host-approval-timeout 变异测试

**日期**：2026-12-09。对象：`src/mini_harness/session/host.py`（超时映射、门构造）、`src/mini_harness/cli/host.py`（capabilities、心跳）。

判据：每个变异单独施加 → 跑判据所在测试文件 → 记录变红项 → 从备份还原（还原前确认工作区只有变异本身；源文件用文本备份还原，不用 `git checkout`）。M5–M7 的 `test_a_subprocess_host_emits_heartbeat_on_idle_events` 用 `-k "not subprocess"` 排除：M5 会让子进程流永远等不到 `:` 行，测试挂死，属测试实现问题而非变异存活；同文件的 in-process 判据足以杀死。

| # | 变异（改法） | 变红的测试 | 结论 |
|---|---|---|---|
| M1 | `0` 不做 `None` 映射，直接传给门（`asyncio.timeout(0)` 立即超时） | `test_zero_timeout_waits_for_the_http_answer`、`test_the_configured_timeout_reaches_both_gates[0.0-None]` | 杀死 |
| M2 | `0` 映射成 `300.0` | `test_the_configured_timeout_reaches_both_gates[0.0-None]`（`assert 300.0 is None`） | 杀死 |
| M3 | 两道门忽略启动值、都用默认常量 | `test_a_bounded_timeout_falls_back_to_unavailable`（20 s 内无 `UNAVAILABLE`）、`test_the_configured_timeout_reaches_both_gates` 三个参数组 | 杀死 |
| M4 | capabilities 读常量 `300` 而非启动值 | `test_health_reports_the_configured_timeout`（`300 == 120`）、`test_capabilities_report_zero_timeout_as_infinite`（`300 == 0`） | 杀死 |
| M5 | 心跳帧带 `id: -1` / `event: heartbeat` | `test_an_idle_event_stream_sends_comment_heartbeats` | 杀死 |
| M6 | `/history/events` 也发注释心跳 | `test_history_replay_has_no_heartbeat` | 杀死 |
| M7 | `HEARTBEAT_SECONDS` 漂到 `5.0` | `test_heartbeat_interval_is_the_contract_value` | 杀死 |

**结论**：7 个变异全部被至少一条判据杀死，无存活变异。对应坏法清单 1（0 直接进门）、2（0→固定值）、3（flag 不进 gate）、6（capabilities 读常量）、8（心跳带字段）、10（历史发心跳）、11（间隔漂移）。还原后重跑三个判据文件回到全绿（基线已由四道门禁确认：1451 passed / 7 skipped，TOTAL 94.69%）。
