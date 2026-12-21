# live-visibility I1 / I2 修复读数

- **基线**：`exp/agent-team-0.1.5@7df16aa`（`git show -s` 实测）
- **分支**：`fix/live-visibility-snapshot-and-failed-entry`（自 `7df16aa` 切出；未提交）
- **补丁**：[live-visibility-fix.patch](computer:///workspace/mini-harness-asvvtc0i/artifacts/live-visibility-fix.patch)
- **补丁 SHA256**：`dfe56720570d668612743fd011aba181b9a458548a348354b88d633044a8ef57`
- **改动量**：6 文件，+156 / −12（`src` 3 文件 +43/−7，`tests` 3 文件 +113/−5）
- **真实 provider**：未跑；按委派要求用现有 fixture。

## 改前红（暂存实现、保留测试）

命令：

```bash
git stash push -- src/mini_harness/cli/host.py src/mini_harness/session/host.py src/mini_harness/loop/turn_loop.py
uv run --frozen pytest -q \
  tests/test_turn_loop.py::test_a_kernel_failure_still_leaves_a_closed_session_log \
  tests/test_cli_host.py::test_a_broken_log_sends_stream_end_for_snapshot \
  tests/test_cli_subagent.py::test_a_child_stream_boundaries \
  tests/test_cli_subagent.py::test_a_failed_child_with_a_broken_log_is_still_queryable_as_ended
```

实测 **4 failed**：

| 测试 | 改前观测 |
| --- | --- |
| `test_a_broken_log_sends_stream_end_for_snapshot` | `assert 500 == 200`（根会话 `?snapshot=1` 回 500 INTERNAL） |
| `test_a_child_stream_boundaries` | `assert 500 == 200`（子会话 `?snapshot=1` 回 500 INTERNAL） |
| `test_a_failed_child_with_a_broken_log_is_still_queryable_as_ended` | 30s 内 `/sessions` 没有 `ended` 子条目 |
| `test_a_kernel_failure_still_leaves_a_closed_session_log` | 日志末条是 `error/internal`，不是 `session/end` |

恢复实现后同一命令 **4 passed in 8.87s**。

## 门禁读数（全量，改后）

| 门禁 | 命令 | 实测 |
| --- | --- | --- |
| 格式 | `uv run --frozen ruff format --diff src tests` | `169 files already formatted`，EXIT 0 |
| 风格 | `uv run --frozen ruff check src tests` | `All checks passed!`，EXIT 0 |
| 类型 | `uv run --frozen mypy --strict src` | `Success: no issues found in 62 source files` |
| 测试 | `uv run --frozen coverage run -m pytest -q` | **1650 passed, 29 skipped in 797.44s** |
| 覆盖率 | `uv run --frozen coverage combine` + `coverage report --fail-under=94.2 --show-missing` | **TOTAL 9311 语句 / 525 未覆盖 / 94.36%**，EXIT 0（≥94.2） |
| OpenSpec（相关 change） | `openspec validate subagent-live-visibility --strict` | `Change 'subagent-live-visibility' is valid`，EXIT 0 |

OpenSpec 环境说明（openspec 2.4.1）：

- `openspec validate --strict` 在非交互下无 item 可选，输出 `Nothing to validate`，EXIT 1；基线同形，不是本次改动引入。
- `openspec validate --all --strict`：19 passed / 30 failed，失败全部是基线已有的 strict 警告（Requirement 文本 >500 字符、Purpose 占位符），本次未改任何 `openspec/**` 文件，无新增失败。
- 本修复对应的规格条款已在 `subagent-live-visibility` delta 中：`stream/end{reason:"error", code:"LOG_UNREADABLE"}`（无 snapshot 例外）与「收尾（正常 / 失败 / 父轮取消）后同一条 SHALL 变为 `ended` 且可查」。

## 修复点

**I1（`src/mini_harness/cli/host.py`）**：根会话 `_events` 与子会话 `_child_events` 的 `?snapshot=1` 分支遇 `LogReadFailure` 时，先 `prepare` SSE 再发 `stream/end{reason:"error", code:"LOG_UNREADABLE"}` 并返回；不再返回 500 INTERNAL。与裸 `/events`、`/history/events` 的坏日志收口一致。

**I2（两处）**：

1. `src/mini_harness/loop/turn_loop.py`：`run_session_env` 内核失败（`stop_reason` 不在 `STOP_REASONS`）时不再直接返回，先尝试 `end_session` 补 `session/end`；日志层仍可写时收尾为尾部闭合的 ended，写不进去时由登记侧兜底。
2. `src/mini_harness/session/host.py`：`register_child_session` 读不出或读到空日志时不再提前返回，仍写入 `state.index` 的 `ended` 条目；标题、`workspace`、`created_at`、`turns` 与父子字段取 `ChildEntry` 元数据兜底，`last_seq` 取 `EventLog.last_seq` 内存游标。`child_finished` 把活条目传给登记函数。

## 测试变更

新增：

- `tests/test_cli_host.py::test_a_broken_log_sends_stream_end_for_snapshot`（seam ⑥，根会话 I1）
- `tests/test_cli_subagent.py::test_a_child_stream_boundaries` 增补子会话 `?snapshot=1` 坏日志断言（seam ⑥，I1）
- `tests/test_cli_subagent.py::test_a_failed_child_with_a_broken_log_is_still_queryable_as_ended`（seam ⑥，I2：`/sessions` ended、详情 200、`/history/events` 以 LOG_UNREADABLE 收口）
- `tests/test_turn_loop.py::test_a_kernel_failure_still_leaves_a_closed_session_log`（seam ①，I2：内核失败补 `session/end`）

更新既有判据：

- `tests/test_cli_subagent.py::test_a_child_whose_log_becomes_unreadable_leaves_an_ended_entry`：原断言「列表里没有该条」正是 I2 的旧行为；改为「恰一条且 `status=ended`、标题仍是派发任务」，保留「不得 `running` 残留」的原意。

## 遗留与边界

- 内核失败写入的 `session/end.stop_reason` 取失败码（如 `INTERNAL_ERROR` / `LOG_UNREADABLE`）。`step/end` 的七词表限制不适用于 `session/end`；现有 schema 只要求字符串。
- 宿主重启后，坏日志仍不会进入磁盘索引：`_scan_session_index` 要求日志可读且末条为 `session/end`。这是既有边界；本次修复保证的是进程存活期间的 `ended` 可查。
- 子日志完全不可读时，`turns` / `created_at` 只能取派发时已缓存的元数据；若此前从未查询过该子会话，`turns` 可能为 `0`、`created_at` 为派发时刻。
