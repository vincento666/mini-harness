# team-member-surface（C-06）变异测试

**状态**：**已跑一轮**（2026-12-21）。实现头 `c5f0105`，跑法：逐个改坏实现 → `uv run --frozen pytest tests/test_subagent.py -q` → 记录变红项 → `git checkout --` 还原。

**判据**：每个变异至少被一条判据杀死；存活的算覆盖缺口。还原前先看 `git status`（本轮开始与结束都为空）。

## 结果

| # | 变异（改法） | 结果 | 变红的判据 |
| --- | --- | --- | --- |
| M1 | `derive_member_status` 恒返回 `running`（回到常量） | 2 failed / 60 passed | `test_member_status_reads_the_child_log_tail`、`test_a_member_view_reports_running_then_idle_then_ended` |
| M2 | 查重只比 `name` 不比 `roster_root` | 1 failed / 61 passed | `test_a_duplicate_member_name_is_refused_within_one_roster`（跨根那段） |
| M3 | 查重失效（活条目里允许重名） | 1 failed / 61 passed | `test_a_duplicate_member_name_is_refused_within_one_roster` |
| M4 | `view()` 多吐一个 `name` 键 | 1 failed / 61 passed | `test_a_member_entry_keeps_its_name_preset_and_roster_root`（键集恰好十键那条断言） |
| M5 | `MAX_MEMBERS` 抄成字面量 `16` | 2 failed / 60 passed | `test_max_members_is_the_delegation_limit`、`test_the_ninth_member_is_refused_without_an_entry` |
| M6 | `roster_of` 投影时顺手往子日志 `append` 一条记录 | 1 failed / 61 passed | `test_a_roster_projects_only_that_roots_live_members`（日志逐字节不变那条断言） |

**存活变异**：无。还原后基线 `62 passed`。

## 说明

- M1 杀在「末条 `turn/end` → `idle`」两个判据上：只钉 `running` 的用例杀不死它，所以 `idle` 那条是必需判据而不是装饰。
- M2 / M3 是设计 §5 的「查重范围」与「重名判定」两个种子；两者分别杀在跨根与同根两段断言，任一单独存在都留缺口。
- M6 的改法在变异后仍能返回正确的 roster 内容，只有「查询写日志」这一可观察副作用变红——它证明 `roster_of` 的只读性是**被测量的**，不是被注释声称的。
- 未做语义等价（dud）变异：`status_seq` 缓存改成「每次重算」不改变可观察值，不计入。
