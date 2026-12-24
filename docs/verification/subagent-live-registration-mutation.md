# subagent-live-registration：变异测试（一轮）

- 时间：2026-12-19（GMT+8 20:40–21:20 前后），基线 `exp/agent-team-0.1.5@18caf3d4`
- 判据：`uv run --frozen pytest -q tests/test_subagent.py tests/test_cli_subagent.py`（21 s，50 passed）+ 配额与列表侧的 `tests/test_cli_host.py` 定向用例
- 范围：design §5 的七个坏法种子（回调时机 / 收尾两步的顺序与缺失 / 活子会话进根配额 / 列表去重 / `last_seq` 现算 / 九键读面）
- 结果：**7 个种子里 5 个直接被现有判据杀死；1 个（M1）是 dud（语义等价、不可观察）；2 个存活（M4、M5）各补一条判据后杀死**。每次变异后用 `git checkout -- <file>` 还原，还原前看过 `git status`，工作树只留本轮新增的测试。

| # | 变异 | 期望被杀原因 | 判决 |
|---|---|---|---|
| M1 | `subagent.py`：`on_child_started` 挪到 `asyncio.create_task` 之后 | 派发成功即可见（S1/S2） | 存活 → **dud**：单事件循环里 `create_task` 与紧随的回调之间没有 await 点，子会话不可能先跑；语义等价，不算覆盖缺口 |
| M1b | 同处改为把登记推迟到 `finally`（子会话收尾之后） | 派发成功即可见（S1/S2） | KILLED：`test_child_started_fires_before_the_child_writes_anything`（`assert 8 == -1`）、`test_a_running_child_is_listed_before_its_parent_turn_ends`、`test_a_running_child_view_stays_nine_keys`、`test_a_child_whose_log_becomes_unreadable_leaves_no_running_entry` |
| M2 | `child_finished` 只 `drop_child`、不 `register_child_session` | 收尾后列表里查不到 `ended`（S2/S5） | KILLED：`test_session_views_carry_parent_and_depth`、`test_the_parent_stream_does_not_forward_child_events`、`test_a_cancelled_child_is_still_listed`、`test_a_running_child_is_listed_before_its_parent_turn_ends` |
| M3 | `child_finished` 只 `register_child_session`、不 `drop_child` | `running` 残留 / 同 id 两条（S2/S5） | KILLED：`test_session_views_carry_parent_and_depth`、`test_a_cancelled_child_is_still_listed`、`test_a_running_child_is_listed_before_its_parent_turn_ends`（`assert 'running' == 'ended'`）、`test_a_child_whose_log_becomes_unreadable_leaves_no_running_entry` |
| M4 | `active_session_count` 把活子会话也计入根配额 | 根配额只数根（S4） | 存活 → 补 `test_live_children_do_not_consume_root_slots` 后 KILLED（3 根各带活子会话时第 4 个 `POST /sessions` 应 201，变异下 429 `TOO_MANY_SESSIONS`） |
| M5 | `_list_sessions` 三处来源直接拼接、不去重 | 同一 `session_id` 只一条（S2） | 存活 → 补 `test_a_resumed_session_is_listed_once` 后 KILLED（跨重启 resume 后同 id 两条：`assert 2 == 1`） |
| M6 | `ChildEntry` 的 `last_seq` 改成登记时的快照 | `last_seq` 是活的（S3） | KILLED：`test_a_running_child_is_listed_before_its_parent_turn_ends`（`assert -1 == (7 - 1)`） |
| M7 | `ChildEntry.view()` 多吐 `parent_tool_call_id` | 运行中读面恰为九键（S7） | KILLED：`test_a_running_child_view_stays_nine_keys` |

## 两个存活变异说明了什么

- **M4**：原判据只断「4 个根跑满时第 5 个 429」。把子会话也算进配额后，4 + 4 = 8 仍然 ≥ 4，429 照旧，所以判据全绿——上界类判据只钉了「达到上限就拒」，没钉「未达上限仍放行」。补的判据把旋钮反过来：3 个根各带一个活子会话（`/health.sessions` 仍是 3），第 4 个 `POST /sessions` 必须 201。变异下该用例红在 429。
- **M5**：去重窗口在「同一 id 同时在磁盘索引与活句柄里」时才打开。子会话的这条窗口被 `drop_child` → `register_child_session` 的顺序结构性关掉了（两者之间没有 await），但**跨重启 resume** 是另一条：索引里的旧 `ended` 条目不会因为 `_reassemble_session` 建了活句柄而消失。补的判据走「宿主 1 建会话 → 结束 → 关掉 → 宿主 2 扫索引 → `POST /resume` → `GET /sessions`」，变异下同 id 两条。
- M1 的 dud 与 M1b 的对比说明：**「先登记后起跑」这条不变量只能靠「登记时子日志还是空的」来判**，靠挪动两行的顺序判不出来（没有 await 点）。M1b 把间距拉大到可观察，才让判据有意义。

## 收尾

- 还原后 `git status --short` 只剩 `tests/test_cli_host.py`（+131 行，两条新判据）；`src/` 零改动。
- 两条新判据都先确认「在变异下红」，再确认「还原后绿」（`2 passed` / `1 passed`）。
- 收尾门禁（补判据后全量）：`1551 passed / 29 skipped`、`TOTAL 94.17%`、`ruff format --diff` / `ruff check` / `mypy --strict` 全绿。
- Learning Gate：本轮两条判断折进既有条目（L-181 补「上界类判据双向判」、L-183 补「两步间没有 await 点的顺序挪动是 dud」），收件箱仍 15/15，不新增条目；两条新判据作为可执行落实，见上表 M4 / M5。
