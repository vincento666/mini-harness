# e2-skill-catalog 变异测试

**日期**：2026-12-04。基线为 `change/e2-skill-catalog` 实现提交；每个变异改坏一处实现 → 跑对应判据 → 还原并确认 `git diff` 为空。

| # | 变异 | 改法 | 变红的判据 | 结论 |
|---|---|---|---|---|
| 1 | 目录消息绕过组件 | `_maybe_emit_catalog` 改回 `SkillDiscovery(env.settings.skills, env.settings.skills_complete)` | `test_the_loop_reads_the_skill_catalog_from_the_components`、`test_a_changed_catalog_appends_a_replacement`、`test_an_empty_catalog_retires_the_old_names`、`test_an_incomplete_catalog_warns_and_recovers`、`test_a_shadowed_catalog_is_reinjected`、`test_the_loop_emits_the_catalog_each_turn`（7 failed） | 杀死 |
| 2 | `skill` 工具绕过 `get()` | 会话路径把 `catalog.get(args.name)` 换成 `read_skill_body(skill)` | `test_the_skill_tool_reads_the_body_through_the_registry`、`test_a_catalog_name_without_a_body_is_an_argument_error`（2 failed） | 杀死 |
| 3 | 子会话不用 `scoped` | `if directories:` 改为 `if False and directories:`，preset 层不派生 | `test_a_preset_skill_layer_reaches_the_child_only`（1 failed：子清单缺 `extra`、`tdd` 回落全局） | 杀死 |
| 4 | `info` 的 config hash 不稳定 | `FilesystemSkillCatalog.info` 的 config 里加入 `str(id(self))` | `test_the_filesystem_catalog_delegates_to_the_registry_and_has_a_stable_info`（hash 不相等） | 杀死 |

## 未做成变异的种子

- 「只改 `payload()` 加清单」不是单点变异：payload 与运行期读取是两处实现，种子 1、2 已分别覆盖。
- 「`DEFAULT_COMPONENTS.skill` 误用文件系统目录」会读真实根；`test_default_components_use_an_empty_skill_catalog` 直接断言 `skill/none` 与空快照，可杀死，但改法依赖具体路径，未单独跑。

## 结论

四条变异全部被至少一条判据杀死；无存活变异。
