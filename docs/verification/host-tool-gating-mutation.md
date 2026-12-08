# 变异测试：host-tool-gating

**日期**：2026-12-08。每个变异都改变可观察行为；每条都跑**全量** pytest
（`uv run pytest -q --basetemp=.tmp/mut-* -p no:cacheprovider`，基线 1342 passed / 7 skipped）。
还原后 `git diff --stat src tests` 为空，聚焦测试回到 50 passed。

| # | 变异 | 改法 | 变红的测试 | 判决 |
|---|---|---|---|---|
| M1 | 入口能力映射 | `capabilities_for_entry` 对所有入口都返回两个能力 | `test_capabilities_follow_the_entry`（3 个参数）、`test_a_run_session_has_no_host_tools`、`test_session_start_records_the_declared_capabilities`、`test_cli_run::test_the_three_entries_still_write_the_same_payload`、`test_session_assembly`、`test_cli_config` ×2 | 杀死 |
| M2 | 定义级裁剪 | `assistant_tool_definitions` 忽略 `capabilities`，全量返回 | `test_assistant_definitions_can_be_gated_by_capability`、`test_preset_registries_are_compiled_without_host_capabilities` | 杀死 |
| M3 | 注册表级裁剪 | `build_registry` 跳过能力过滤 | `test_a_gated_registry_omits_host_tools_but_keeps_the_rest`、`test_a_whitelist_with_a_gated_tool_is_not_a_config_error`、`test_a_run_session_has_no_host_tools`、`test_cli_run` ×2、`test_cli_config` ×2、`test_session_assembly` | 杀死 |
| M4 | 子会话继承 | 无 preset 的子代理不裁父工具面（删除 `filtered(frozenset())`） | `test_a_child_without_a_preset_does_not_inherit_host_tools` | 杀死 |
| M5 | preset 编译 | preset registry 用 `capabilities=None`（不裁）编译 | `test_preset_registries_are_compiled_without_host_capabilities` | 杀死 |
| M6 | 审计字段 | `session/start.payload.capabilities` 写死两项，不读 settings | `test_session_start_records_the_declared_capabilities`、`test_cli_run::test_the_three_entries...`、`test_a_child_without_a_preset...` | 杀死 |
| M7 | 白名单与裁剪顺序 | 白名单按裁剪后的目录校验（`present` 变成配置错误） | `test_a_whitelist_with_a_gated_tool_is_not_a_config_error` | 杀死 |
| M8 | `ToolRegistry.filtered` | 原样返回 `self` | `test_default_tool_policy_filtered_prunes_the_registry`、`test_a_child_without_a_preset...` | 杀死 |

## 结论

8/8 被杀，无存活变异。最强的两条判据是 `test_a_whitelist_with_a_gated_tool_is_not_a_config_error`
（只被 M7 杀死）与 `test_session_start_records_the_declared_capabilities`（钉住审计面与模型面同源）。
