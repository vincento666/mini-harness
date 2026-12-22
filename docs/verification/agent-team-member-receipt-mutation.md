# agent-team-member-receipt：变异测试一轮

**日期**：2026-12-22。**执行**：开发工程师（实现者本人；这不是验收，验收由独立代理判）。**基线**：`00d7ae4`；**被测树**：`change/agent-team-member-receipt-bl08`。

**判据**：每个变异都必须被至少一条测试杀死。存活即覆盖缺口——补一条先确认它在变异下红、在还原后绿的判据。每轮改完都 `git checkout -- <file>` 还原，并在**每个变异前后**看 `git status --short`（本轮的还原只针对被改的那一个文件，未提交的判据改动不受影响）。

**跑法**（每个变异只跑受影响的三个文件，全量留到收尾）：

```bash
UV_FROZEN=1 uv run pytest tests/test_team_member_receipt.py tests/test_team_messaging.py tests/test_subagent.py -q
```

## 基线读数

- 还原后同一命令：**109 passed**（三个文件），全量见 §4。

## 变异与结果

| # | 变异 | 改法 | 被杀它的判据（原文） | 结果 |
|---|---|---|---|---|
| M1 | `ABORTED` 表项改回 `ok` | `components.py` 的 `_STOP_REASON_STATUS["ABORTED"] = "ok"` | `test_the_notice_and_the_receipt_share_one_table[ABORTED-io_failed]`（`assert 'status=io_failed' in '成员 m-io_failed 收尾：status=ok；stop_reason=ABORTED；成员做完了'`）、`test_interrupt_stops_a_member_without_leaving_an_orphan`、`test_a_cancelled_child_leaves_the_parent_result_without_a_receipt`（`assert 'OK' == 'TOOL_IO_FAILED'`） | **杀**（3 条） |
| M2 | 表外词落 `ok` | `subagent_status_of` 的兜底 `.get(stop_reason, "io_failed")` → `"ok"` | `test_an_unknown_stop_reason_does_not_read_as_completed`（`'status=ok' is contained here: 成员 builder 收尾：status=ok；stop_reason=SOMETHING_NEW；…`） | **杀**（1 条） |
| M3 | `_member_receipt` 只看 `turn/end`（丢 `session/end`） | `{"turn/end", "session/end"}` → `{"turn/end"}` | `test_the_last_end_record_wins_over_the_last_turn`（读到 `status=ok；stop_reason=MODEL_COMPLETED`，期望 `io_failed` / `TEAM_BUDGET_EXCEEDED`） | **杀**（1 条） |
| M4 | 正文模板删掉 `status=` 前缀 | `f"成员 {name} 收尾：status={status}；…"` → `f"成员 {name} 收尾：{status}；…"` | 11 条：`test_team_messaging.py:448` 的 `status=ok`、本文件的 N1（5 条参数化）、N3、N4、N7、`test_interrupt_stops_a_member_without_leaving_an_orphan` 等 | **杀**（11 条） |
| M5 | 「顺手」往子日志补 `failure_code` 键 | `notify_lead` 里加一句 `env.log.append("session/end", {"stop_reason": …, "steps": 0, "failure_code": None})` | `test_a_notice_never_writes_the_member_log`（子日志字节差了一段：多出 `{"payload": {"stop_reason": "MODEL_COMPLETED", "steps": 0, "failure_code": null}}`） | **杀**（1 条） |
| M6 | 删掉「没有记录就不发」的早退 | `if isinstance(records, LogReadFailure) or not records:` → 去掉 `or not records` | 第一次跑**存活**（见下）；补 `test_a_member_without_any_record_notifies_nobody` 后由它杀死（`assert 8 == 0`：Lead 的 `last_seq` 从 0 涨到 8） | **先存活 → 补判据 → 杀**（1 条） |

## M6 的存活与收口（本轮唯一一次覆盖缺口）

第一次跑 M6 时判据还是「同步断言 Lead 的 `last_seq` 与 Inbox 深度」，它**没红**，原因不是实现没变，而是**判据观察得太早**：`deliver_to_session` 对 `idle` 的 Lead 只是把消息交给 `_begin_turn`，`user/message` 的落账发生在下一轮任务里，同步断言看到的世界与「什么都没发生」一样。

收口：把那条判据改成先 `await _drain(lead)` 再断言（若真发了通知，Lead 会被唤醒跑完一轮），并同时断言 `_messages(lead.log) == []`。补后 M6 变红、还原后变绿。

## 4. 还原与最终树

- 每个变异后 `git checkout -- <被改的文件>`；`git status --short` 只剩本轮新增的判据改动（已单独提交）。
- 还原后三个文件：**109 passed**。
- 最终树全量门禁（`UV_FROZEN=1`）：`coverage run -m pytest -q` → **1707 passed, 29 skipped in 822.75s**；`coverage combine` → `Combined 396 files, skipped 202`；`coverage report --fail-under=94` → `TOTAL 9400 527 94.39%`（退出码 0）。`ruff format --diff` → `174 files already formatted`；`ruff check` → `All checks passed!`；`mypy --strict src` → `Success: no issues found in 62 source files`。基线 `00d7ae4` 是 1691 passed / 94.36%，本 change +16 条判据。

## Learning Gate

**NO-PROMOTION**：`docs/lessons.md` 的收件箱在 15/15 上限（`scripts/check-lessons.py` 会拦），本轮不新增条目。两条候选记在这里，等收件箱消化后再决定是否晋升：

- **（判断）任务卡里的 `inferred` 结论要拿「有没有现成判据走过那条路」当反证。** 本卡判 `_child_outcome` 的 `ABORTED` 分支不可达，但 `tests/test_subagent.py` 里就有子会话被取消、父轮仍活着的判据。写码前 grep 一次相关判据，比事后读规格便宜。
- **（可执行，暂缺执行器）变异存活时先怀疑判据的观察时机，再怀疑实现。** M6 的第一次存活是「同步断言」与「下一 tick 才落账」的错位，不是覆盖缺口；补判据的正确做法是把观察点推到事件循环之后（`await _drain`），而不是加一条更细的同步断言。可执行化的方向：给 `tests/` 加一条 lint/检查「断言 `last_seq` 前必须先 drain」——当前没有可靠识别方式，故只记为候选。
