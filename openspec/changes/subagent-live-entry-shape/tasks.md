# subagent-live-entry-shape：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。基线 `exp/agent-team-0.1.5@e952e1d`。

## 1. 读面十键（seam ⑥：CLI 黑盒）

- [x] 1.1 `_session_entry` 产出十键（新增 `parent_tool_call_id: str | null`），四个调用点同源：启动扫描取子日志 `session/start.payload.parent_tool_call_id`、`ChildEntry.view()` 取活条目、`register_child_session` 取子 `SessionSettings`、`HostSession.view()` 取自身 `SessionSettings`；根会话是 `null`；先红（`test_a_running_child_view_carries_the_entry_shape` 钉十键与根 `null`、`test_a_running_child_is_listed_before_its_parent_turn_ends` 钉运行中与收尾后两处取值）→ 转绿
- [x] 1.2 旧壳兼容判据：同一条用例里把旧九键里旧壳真正消费的值（`title` / `status` / `workspace` / `parent_session_id` / `depth`）逐点钉死，证明新增键是**加字段**而不是改既有键；先红 → 转绿
- [x] 1.3 重启扫描保留配对事实：写一份尾部闭合的子会话日志（`session/start` 带 `entry=subagent` / `parent_session_id` / `depth` / `parent_tool_call_id`），宿主用同一 `--session-dir` 启动后列表里该条仍带 `parent_tool_call_id` 与同一标题（`test_a_restarted_list_keeps_the_parent_tool_call_id`）；先红 → 转绿

判据：`uv run pytest tests/test_cli_subagent.py -k "entry_shape or running_child_is_listed or restarted_list_keeps"`。

## 2. 标题以 spawn 入参为准（seam ⑦：委派）

- [x] 2.1 收尾登记 MUST NOT 重算标题：`child_finished` 在摘活条目前取出 `ChildEntry.title` 交给 `register_child_session`；取不到活条目时（派发期登记抛异常被吞）才回落既有日志派生；先红（`test_the_finished_entry_keeps_the_spawn_title`：子日志里写一份**不同**的 `session/start.prompt` 与首条人类消息，收尾后标题仍是 spawn 入参）→ 转绿
- [x] 2.2 收尾后 `parent_tool_call_id` 与标题一并保留：同一用例断言 `state.index[...]["parent_tool_call_id"] == "c1"` 且活条目已摘除；先红 → 转绿

判据：`uv run pytest tests/test_subagent.py -k finished_entry_keeps_the_spawn_title`。

## 3. 规格 delta

- [x] 3.1 `specs/host-api/spec.md`：MODIFIED「会话列表与状态」（十键、根 `null`、加字段兼容、子会话标题取自 spawn 入参且收尾后逐字不变、重启扫描同源）+ 五个 Scenario；MODIFIED「运行中子会话的活登记」（读面十键，删掉「MUST NOT 返回该字段」，`parent_tool_call_id` 收尾后 MUST NOT 丢失）+ 改写九键 Scenario
- [x] 3.2 `specs/subagent-delegation/spec.md`：MODIFIED「Host 视图带父子字段」（加 `parent_tool_call_id`）+ 一条 Scenario
- [x] 3.3 `npx @fission-ai/openspec@2.4.1 validate subagent-live-entry-shape --strict` 无 ERROR（MODIFIED 1.1 未归档的 ADDED 需求会留一条 archive-order INFO，与 1.2 同案；归档顺序 1.1 → C-03）

## 4. 收尾（本 change 只到门禁，其余转交 C-06）

- [x] 4.1 四道门禁（2026-12-21 实测，`uv 0.x` + `uv sync --frozen`）：`ruff format --diff src tests` 退出 0（165 文件已格式化）、`ruff check src tests` 退出 0、`mypy --strict src` 退出 0（61 文件）、`coverage erase/run/combine/report --fail-under=94.2` 退出 0——**1573 passed / 29 skipped**，`TOTAL 94.23%`（8789 条语句 / 507 未覆盖；`session/host.py` 91.84%、`session/delegation.py` 100%、`tools/subagent.py` 98.90%）
- [x] 4.2 真实端点、UAT、变异一轮、Learning Gate：**已按此转交 C-06 主 change**（本 change 是前置形状切片，只改读面键与标题来源，无新端点、无新事件、无写路径）；归档时须由人确认这条转交成立
- [x] 4.3 交付：沙箱无推送凭据，已导出 `git format-patch e952e1d..HEAD` 到 `/trae/shared/agv2_51d3dbc68d74e271f017a523ead8732776018c3d/c03-entry-shape-20261221/`（附 `MANIFEST.md` 与 `SHA256SUMS`）；各 patch 在 `e952e1d` 的干净树上串行 `git apply --check` 全过，重建出的 `src/`、`tests/` 与工作树逐字节相同
