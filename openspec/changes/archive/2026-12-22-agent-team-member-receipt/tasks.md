# agent-team-member-receipt：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。分支 `change/agent-team-member-receipt-bl08`（自 `exp/agent-team-0.1.5@00d7ae4` 切出）。

## 0. 落码之前（不进代码）

- [x] 0.1 基线核实：`origin/exp/agent-team-0.1.5` 的 head 就是 `00d7ae4`（`git rev-parse` 核过）；自它切出 `change/agent-team-member-receipt-bl08`；工作区 `git status --short` 为空。
- [x] 0.2 现状测量（design §2）：读 `session/host.py:596-650`、`tools/subagent.py:462-587`、`loop/turn_loop.py:85-106` / `:1869`、`components.py:227-249`、`tests/test_team_messaging.py:427-451` / `:722-748`；确认 `session/end` payload 恰两键（无 `failure_code`，通知侧分不出审批拒绝）。
- [x] 0.3 口径与冲突记录（design §3 / §7）：人裁六条 L1 落成映射表；**D-1**（人裁的 `failed` 不在八词表里，落 `io_failed`）、**D-2**（BL-03 / C-07 的 delta 未 sync，本 change 不替它们 sync）、**D-3 / D-4**（任务卡判 `_child_outcome` 的 `ABORTED` 分支不可达，实测可达；按人裁改口径要动 `tests/test_subagent.py` 两条期望，属白名单外的一处）写进 design §7 并上报。

## 1. 判据（seam ④ 日志 / seam ⑦ 委派，先红）

- [x] 1.1 N1 表驱动等价：五种 `stop_reason`（`MODEL_COMPLETED` / `TEAM_BUDGET_EXCEEDED` / `PROVIDER_ERROR` / `FENCE_DENIED` / `ABORTED`）各造一段成员日志 → 通知 `status=` 分别是 `ok` / `io_failed` / `io_failed` / `denied_by_fence` / `io_failed`，且与 `_child_outcome` 同一 `RunOutcome` 的 `status` 逐字相等（三处共用一个 `CASES` 常量）。先红（`ImportError: cannot import name 'subagent_status_of'`）→ 转绿
- [x] 1.2 N2 未识别不冒充：收尾词 `SOMETHING_NEW` → 通知 `status != "ok"`、正文含 `stop_reason=SOMETHING_NEW`。先红 → 转绿
- [x] 1.3 N3 每成员恰一条：成员收尾 + 再手工调一次 `child_finished` → Lead 恰好一条 `user/message`、Inbox 深度 0。先红（`stop_reason=` 段不存在，正文拼接不对）→ 转绿
- [x] 1.4 N4 批量不丢不重：两名成员各按末轮 `MODEL_COMPLETED` 收尾 → 两条通知、`from_name` 互不相同、`status` 都是 `ok`。先红 → 转绿
- [x] 1.5 N5 根已收尾不补发：根 `ended` 后成员收尾 → `notify_lead` 不抛异常、`deliver_to_session` 返回 `TEAM_TARGET_UNKNOWN`、根日志 `last_seq` 不变。先红 → 转绿
- [x] 1.6 N6 通知不写日志：子日志字节与 `last_seq` 前后全等，Lead 只多一条 `source.kind=agent` 的 `user/message`。先红 → 转绿
- [x] 1.7 N7 长度上限：模型响应 2000 字符 → summary 段 ≤600 且是原文前缀，`status=` / `stop_reason=` 段完整。先红 → 转绿
- [x] 1.8 N9 形状不漂移：`_receipt` 仍恰八键、`SubagentStatus` 仍八词、映射表键集合 == `STOP_REASONS`、表值全在八词内。先红 → 转绿

## 2. 实现（一处表 + 两个调用点）

- [x] 2.1 `components.py` 新增 `_STOP_REASON_STATUS` 与 `subagent_status_of(stop_reason, failure_code=None)`；**不动** `SubagentStatus` / `SubagentOutcome` 字面量。
- [x] 2.2 `tools/subagent.py` 的 `_child_outcome` 五条分支改取共用函数；`detail` / `failure_code` / `final_text` 不动；`_receipt` / `_to_tool_result` / `_RESULT_WORDS` / `spawn*` 一行不碰。
- [x] 2.3 `session/host.py`：`_member_receipt` 返回 `(status, 原词, summary)`；`notify_lead` 正文追加 `stop_reason=` 段（`status=` 前缀不动）。
- [x] 2.4 `tests/test_team_messaging.py:748` 的期望按 N1 收紧：`status=io_failed` + `stop_reason=ABORTED`，并指向任务卡 C-1。
- [x] 2.5 `tests/test_subagent.py::test_a_cancelled_child_leaves_the_parent_result_without_a_receipt` 与 `tests/test_cli_subagent.py::test_cancelling_a_running_child_aborts_only_that_child` 的期望随共表改口径（`TOOL_IO_FAILED` / 「失败（ABORTED）」；`subagent` 键仍不出现）——**白名单外的两处**，见 design D-4。

## 3. 形状与不回归

- [x] 3.1 既有 Team / 委派判据不回归：`pytest tests/test_team_messaging.py tests/test_team_policy_roster.py tests/test_subagent.py tests/test_team_budget.py tests/test_team_cancel_propagation.py tests/test_team_idle_reclaim.py tests/test_team_member_receipt.py -q` → **182 passed**；另跑 `tests/test_cli_subagent.py` → **18 passed**。
- [x] 3.2 规格结构：`openspec validate agent-team-member-receipt --strict` → `Change 'agent-team-member-receipt' is valid`（退出码 0）；delta **只新增**两节 Requirement，不改「根会话收尾回收其 roster」与 C-07 的「完成通知」。

## 4. 门禁

- [x] 4.1 `UV_FROZEN=1 uv run ruff format --diff src tests` → `174 files already formatted`；`ruff check src tests` → `All checks passed!`；`mypy --strict src` → `Success: no issues found in 62 source files`；`scripts/check-import-boundaries.py` → 通过。四者退出码全 0。
- [x] 4.2 `coverage erase` → `coverage run -m pytest -q` → `1706 passed, 29 skipped in 842.28s` → `coverage combine`（`Combined 396 files, skipped 202`）→ `coverage report --fail-under=94` 退出码 0，`TOTAL 9400 527 94.39%`（地板 94；基线 1691 passed / 94.36%，本 change +15 条判据）。

## 5. 收尾（change 末尾固定四项）

- [x] 5.1 真实端点验收：由独立验收会话跑（DeepSeek `deepseek-flash` + 显式 `--proxy`）：A 真 `team_spawn` → 空闲回收 → `status=ok；stop_reason=MODEL_COMPLETED`；B 真取消 → `status=io_failed；stop_reason=ABORTED`；`real_exit=0`，判 PASS。实现者沙箱无密钥，未自跑。
- [x] 5.2 UAT 验收：独立代理（`agv2_f0ca96…`）执行并判决 **PASS WITH FINDINGS**，U1–U6 全 PASS，观察表与 Attention 已落 `docs/verification/agent-team-member-receipt-uat.md`；实现者未参与执行与判决。
- [x] 5.3 变异测试一轮：六颗种子，记录 `docs/verification/agent-team-member-receipt-mutation.md`。
- [x] 5.4 Learning Gate：见 `docs/lessons.md` 收件箱与 `-mutation.md` 的 Learning Gate 一节。
