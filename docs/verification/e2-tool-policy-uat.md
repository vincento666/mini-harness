# e2-tool-policy — UAT 场次手册

**状态**：骨架（待实现完成后由独立 UAT 子代理执行与判决）。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 默认组合跑一次 mock 会话 | `session/start.payload.components` 有 6 条且含 `tool/default` | 默认工具面与事件序列是否与改动前一致 |
| 2 | 注入 fake `ToolPolicy`（遮蔽 `bash`）跑一次 | `tools` 三处都不含 `bash`；fixture 的 `bash` 调用结果为 `UNKNOWN_TOOL` | 是否真走 `specs`/`lookup` 同源而非只改清单 |
| 3 | 注入 fake `ToolPolicy`（只读串行）跑一次 | 同批两个只读调用执行区间不重叠 | 调度是否真读策略 |
| 4 | 同一进程先 fake 后默认各开一次会话 | 两份清单不同；A 后续轮仍走 fake | 会话间是否串味 |
| 5 | 注入把 `write` 判 `parallel`、上限 99 的 fake | 两个 `write` 仍串行，只读并发仍 ≤ 8 | 策略是否只能收窄 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-03 | 独立 UAT 代理 | `uv run pytest tests/test_components.py::test_session_start_records_component_manifest -q` | `1 passed in 0.11s`；`session/start.payload.components` id 序列 = `provider/mock, approval/auto, tool/default, context/default, compaction/default, failure/default`，共 6 条、`tool/default` 在第 3 位，每项键集恰为 `{id, version, config_hash}` | `tests/test_components.py:192-202` 断言 | PASS |
| 2 | 2026-12-03 | 独立 UAT 代理 | `uv run pytest tests/test_components.py::test_fake_tool_policy_hides_surface_and_dispatch -q` | `1 passed in 0.09s`；`session/start.tools`、全部 `model/request.tools`、recording provider 的工具表三处均不含 `bash`；fixture 仍发 `bash` 调用，`tool/result.outcome` == `["UNKNOWN_TOOL"]` | `tests/test_components.py:539-544` 断言 | PASS |
| 3 | 2026-12-03 | 独立 UAT 代理 | `uv run pytest tests/test_components.py::test_fake_tool_policy_serializes_parallel_calls -q` | `1 passed in 0.20s`；`timed_registry` 收到 2 个只读 `read` 调用，`_overlaps(observed)` 为 False，两区间不重叠 | `tests/test_components.py:571-572` 断言 | PASS |
| 4 | 2026-12-03 | 独立 UAT 代理 | `uv run pytest tests/test_components.py::test_two_sessions_keep_their_own_tool_policy -q` | `1 passed in 0.09s`；A（fake）`session/start.tools` 不含 `bash` 且两轮 `tool/result.outcome` == `["UNKNOWN_TOOL","UNKNOWN_TOOL"]`（第二轮仍走 fake）；B（默认）`session/start.tools` 含 `bash` | `tests/test_components.py:663-669` 断言 | PASS |
| 5 | 2026-12-03 | 独立 UAT 代理 | `uv run pytest tests/test_components.py::test_tool_policy_cannot_relax_kernel_bounds -q` | `1 passed in 0.33s`；`RelaxedToolPolicy`（`write` 判 `parallel`、上限 99）下 2 个 `write` 区间不重叠；`max_parallel=0` 夹到 1 后 2 个只读 `glob` 仍逐个完成且区间不重叠，批次未死锁 | `tests/test_components.py:598-627` 断言 | PASS |
| 6 | 2026-12-03 | 独立 UAT 代理 | `uv run pytest tests/test_subagent.py::test_a_child_inherits_the_parent_tool_policy -q` | `1 passed in 0.10s`；父 `stop_reason` == `MODEL_COMPLETED`；子 `session/start.tools` == `["read","write","edit","glob","grep","subagent"]`（继承 fake 遮蔽、无 `bash`）；子 `tool/result.outcome` == `["UNKNOWN_TOOL"]` | `tests/test_subagent.py:555-558` 断言 | PASS |
| 7 | 2026-12-03 | 独立 UAT 代理 | `set -a; . ~/.config/minihns/openrouter.env; set +a; tmp=$(mktemp -d); uv run minihns run --provider openrouter --model qwen/qwen3.8-27b --workspace "$tmp" --session-dir "$tmp/sessions" -p "只回复 ok" --max-steps 1; head -n1 "$tmp/sessions"/*.jsonl` | 退出码 0；`session/start.payload.components` 共 6 条且 `tool/default` 第 3 位；`turn/start` s1 → `model/response.content == "\n\nok"` → `turn/end.stop_reason == "MODEL_COMPLETED"`；`tools` 17 项（默认工具面） | 真实会话日志 `sessions/ea72f77278c1488d8aa2bfa115986ed8.jsonl` seq 0 及末行 `turn/end` | PASS |

**总判定：PASS**
