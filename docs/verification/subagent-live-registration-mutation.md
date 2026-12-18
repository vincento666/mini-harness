# subagent-live-registration 变异测试

**日期**：2026-12-18。基线 `exp/agent-team-0.1.5@4b7f77c`，分支 `change/subagent-live-registration`。
每个变异只改一处实现 → 跑指定判据 → 记录红 → **手工改回**（不用 `git checkout --`，本轮有未提交改动，按 lessons 第 4 条先看 `git status`）。还原后用 `ruff check` + `mypy --strict` 与目标测试确认回到基线。

## 结果

| # | 种子（design §5） | 改法 | 杀死的判据 | 结果 |
|---|---|---|---|---|
| M1a | ① 回调放在 `create_task` 之后 | `on_child_started` 调用块移到 `create_task` 之后、`await` 之前 | 无 | **存活 · dud**：`create_task` 只是排程、不 yield，回调仍在子协程第一次运行之前执行，外部行为等价；seam⑦ 判据与 S2 黑盒都绿 |
| M1b | ① 同上，可观察版本 | 删掉整个 `on_child_started` 调用块（等价于「子收尾才通知」） | `test_spawn_notifies_the_host_before_the_child_starts`；`test_a_running_child_is_listed_before_the_parent_turn_ends` | 红：前者 `len(started) == 0`；后者 15 s 内等不到 `running` 子会话 |
| M2 | ② 收尾只移除活条目、不调收尾回调 | `register_child_finished` 里只留 `drop_child`，删 `register_child_session` | `test_a_running_child_is_listed_before_the_parent_turn_ends`；`test_cancelling_the_parent_leaves_no_running_child` | 红：收尾后列表里找不到 `ended` 条目（两条都 `len([]) == 0`） |
| M3 | ③ 收尾只调收尾回调、不移除活条目 | `register_child_finished` 里删 `drop_child`，只留 `register_child_session` | 同上两条 | 红：列表出现 `status == "running"` 残留（前者 `'running' != 'ended'`；后者 `any(running)` 为真） |
| M4 | ④ 活子会话塞进根配额 | `active_session_count()` 加 `+ len(self.children)` | `test_live_children_do_not_consume_the_root_quota` | 红：第一个根的子会话在跑时，第四个 `POST /sessions` 被 429（期望 201） |
| M5 | ⑤ 列表不去重 | `_list_sessions` 改成三段 `list(...) + list(...) + list(...)` 直接拼接 | `test_an_indexed_session_is_listed_once_after_resume` | 红：resume 已索引子会话后同 id 两条（`ended` + `idle`）。**这条判据是本轮补的**：先确认它在变异下红，再还原实现转绿 |
| M6 | ⑥ `last_seq` 缓存成登记时快照 | `ChildEntry.view()` 的 `last_seq` 改成常量 `-1`（登记时的值） | `test_a_running_child_detail_matches_the_list_and_keeps_advancing` | 红：运行中 `last_seq` 永不增长，等不到 `>= 6` 的稳定窗口 / 状态已是 `ended` |

## 结论

- 六个种子里 **M1a 是 dud**（语义等价的改法，不算存活），其余五个各被至少一条判据杀死；M1b 是把种子①写成可观察形式后的有效变异。
- M5 第一次跑时存活：`drop_child` 在 `register_child_session` 之前，活条目与索引对子会话永不重叠，只有 **resume 已索引会话**才会同 id 两处出现。已补 `test_an_indexed_session_is_listed_once_after_resume`，并在变异下确认红。
- 还原后基线：`ruff check src tests` 通过、`mypy --strict src` 通过、`tests/test_subagent.py` 42 passed、`tests/test_cli_subagent.py` 11 passed。
- 失败判据的命令与原文见下表（执行时终端输出）：

| # | 命令 | 红证摘要 |
|---|---|---|
| M1b | `pytest -q tests/test_subagent.py -k notifies` / `pytest -q tests/test_cli_subagent.py::test_a_running_child_is_listed_before_the_parent_turn_ends` | `assert 0 == 1`（started 为空）；`运行中的子会话没有在超时内出现在 GET /sessions 里` |
| M2 | `pytest -q tests/test_cli_subagent.py::test_a_running_child_is_listed_before_the_parent_turn_ends tests/test_cli_subagent.py::test_cancelling_the_parent_leaves_no_running_child` | 两条都 `assert 0 == 1 where 0 = len([])`（没有 ended 条目） |
| M3 | 同上 | `assert 'running' == 'ended'`；`assert not True where True = any(...)` |
| M4 | `pytest -q tests/test_cli_subagent.py::test_live_children_do_not_consume_the_root_quota` | 第四次 `_create_session` 得到 `429 TOO_MANY_SESSIONS` |
| M5 | `pytest -q tests/test_cli_subagent.py::test_an_indexed_session_is_listed_once_after_resume` | `assert 2 == 1`（`ended` + `idle` 两条同 id） |
| M6 | `pytest -q tests/test_cli_subagent.py::test_a_running_child_detail_matches_the_list_and_keeps_advancing` | `assert 'ended' == 'running'`（等不到增长，子会话已收尾） |
