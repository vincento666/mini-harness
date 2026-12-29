# subagent-live-control 变异测试

**日期**：2026-12-20。基线 `exp/agent-team-0.1.5@4212ba8` + 本 change 实现（HEAD 见交付清单）。判据：每个变异都被至少一条测试杀死；还原前先看 `git status`（每轮只改一个源文件，还原只 `git checkout --` 那一个）。

跑法：`uv run --frozen pytest -q <目标用例>`；每个变异跑完立刻还原，再确认同一组用例回到全绿。

| # | 变异（改坏哪里） | 改法 | 哪些测试变红 | 结论 |
| --- | --- | --- | --- | --- |
| M1 | `cli/host.py::_cancel_session` 不认活子会话 | 删掉 `if cancel_child(self._state, session_id): … 202` 两条语句，回落为「只查 `state.sessions` → 索引 → 404」 | `tests/test_cli_subagent.py::test_cancelling_a_running_child_aborts_only_that_child`（404 而非 202）、`::test_cancel_answers_three_states`（404） | **被杀**（2 条） |
| M2 | `session/host.py::cancel_child` 只回「接受」不置位 | `entry.cancel.set()` 换成 `return True` | 同上 2 条：子会话跑到 `MODEL_COMPLETED`，`assert 'MODEL_COMPLETED' == 'ABORTED'` | **被杀**（2 条） |
| M3 | `tools/subagent.py::_to_tool_result` 无条件写回执 | `meta = None if stop_reason == STOP_ABORTED else _receipt(...)` 换成恒定 `_receipt(...)` | `tests/test_subagent.py::test_a_cancelled_child_leaves_the_parent_result_without_a_receipt`（`assert 'subagent' not in payload` 红） | **被杀**（1 条） |
| M4 | `tools/subagent.py::spawn` 交出去的是副本事件 | 起跑回调第四参由 `child_cancel` 换成 `asyncio.Event()` | `tests/test_subagent.py` 两条新判据都红（取消无效，子会话 `MODEL_COMPLETED`） | **被杀**（2 条） |

## 覆盖缺口与说明

- 四个种子都直接改**可观察行为**（状态码 / 收尾原因 / 载荷键 / 子日志闭合），没有 dud。
- M1 只杀 seam ⑥ 的用例，seam ⑦ 的两条不受影响——这是对的：`cancel_child` 是宿主路径，子日志的「句柄即真相」由 M2/M4 守。
- 未覆盖的相邻路径（记为缺口，不在本轮补）：**取消落在 `drop_child` 与索引写入之间的窗口**。`child_finished` 全程无 `await`，同一事件循环里不可观察，构造不出能复现的判据；与 design §4「错误」一节的论证一致，属「不可能场景」而非缺判据。
- 还原确认：四个变异逐个 `git checkout -- <file>` 后 `git status --short src/` 为空；目标用例回到 `2 passed` / `2 passed`。

## 与原八种子的对应

design §5 列了八个坏法：①副本事件 → M4；②只查 `sessions` → M1；③顺带取消父轮（未做：需要跨句柄查父 `HostSession`，改动面大于本 change，且父轮判据已由 M2 的「子没停」与父 `MODEL_COMPLETED` 双侧覆盖）；④无条件回执 → M3；⑤只回 202 不置位 → M2；⑥已收尾子也回 202（未做：该分支与 M1 的 404 判据互斥，M1 已证明「不认子会话」会红）；⑦手工 `drop_child`（未做）；⑧取消时补写记录（未做）。本轮按要求跑了 ≥3 个，剩余四个留给下一轮或归档前补齐。
