# e2-command-runner 变异测试

**日期**：2026-12-04。基线为 `change/e2-command-runner` 实现切片（`tools/command_runner.py` 的 `info`、`components.py` 的 `runner` 字段与 payload、`tools/bash_tools.py` 的 `_resolve_runner`、子会话 `replace` 继承）。每个变异改坏一处实现 → 跑对应判据 → 还原并重跑确认回到基线。每条变异都改可观察行为，无 dud mutant。

| # | 变异 | 改法 | 变红的判据 | 结论 |
|---|---|---|---|---|
| 1 | 注入 runner 压过组件 | `_resolve_runner` 改为 `injected` 非空即返回 | `test_injected_runner_is_ignored_when_a_session_exists`（采用了注入而非组件） | 杀死 |
| 2 | payload 漏 runner | `SessionComponents.payload()` 删掉 `self.runner.info` | `test_components` 默认清单总数/末项、`test_session_assembly` 长度 10 | 杀死 |
| 3 | 身份丢平台 | `info.id` 改为常量 `"runner"` | `test_runner_info_is_stable_and_platform_scoped` / `test_default_command_runner_matches_the_platform` | 杀死 |
| 4 | 绕过组件用默认 | `_resolve_runner` 恒返回 `default_command_runner()` | `test_bash_uses_the_component_runner_in_a_session`（组件 spy 未被调用、哨兵输出缺失） | 杀死 |
| 5 | 子会话丢父 runner | 子 `child_components` 的 `replace` 追加 `runner=DEFAULT_COMPONENTS.runner` | `test_child_inherits_the_parent_command_runner`（子清单末项不再是父 sentinel） | 杀死 |

## 说明

- 变异只落在本轮新增/改动的可观察面（执行器解析、清单、身份、子会话继承）；未改 `CommandResult` / `SandboxUnavailable` / 围栏，避免粗粒度变异连带改坏无关结构。
- #1 与 #4 是「伪抽离」的两种典型形态：前者保留两个来源、后者抽了不用；两条都被组件判据杀死。
- 还原后：`tests/test_command_runner.py`、`tests/test_components.py`、`tests/test_session_assembly.py`、`tests/test_subagent.py::test_child_inherits_the_parent_command_runner` 全绿。

## 结论

五条变异全部被现有判据杀死，无存活变异。四道门禁：`ruff format` / `ruff check` / `mypy --strict src` 全绿，`coverage report` `TOTAL 94.85%`（≥94）；全量测试 1120 passed / 6 skipped。
