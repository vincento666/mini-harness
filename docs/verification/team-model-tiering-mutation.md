# team-model-tiering（D4）变异测试（2026-12-22）

**被测**：`change/team-model-tiering-v2@56f164fa`；**基线** `9fc16b5`。
**做法**：design §5「坏法清单」的八个种子 + 「去掉 `with_model`」一条，逐条改坏 →
跑判据 → **按原字节还原** → 核对 sha256（还原前先看 `git status`，`src` / `tests` 全程无残留，
每轮 `restored=OK`）。
**判据文件**（seam 三文件，58 条）：`tests/test_team_model_tiering.py`、
`tests/test_team_presets.py`、`tests/test_cli_config.py`。
**全量复跑**：只对要求的 M5 与 M9 做了完整 `uv run --frozen pytest -q tests`
（各 820 s；1 failed / 1695 passed / 29 skipped）。

**基线（未改坏）**：同一天全量 `1696 passed, 29 skipped in 826.36s`，与本 change 声称的门禁读数一致。

## 结果

| # | 变异（改法） | 结果（seam 58 条） | 变红的判据 |
| --- | --- | --- | --- |
| M1 | 种子①：`model` 的空串/纯空白校验去掉（只留 `isinstance(str)`） | 1 failed / 57 passed | `test_a_team_model_must_be_a_non_blank_string` |
| M2 | 种子②：mock 下的归属失败改成永不命中（`provider == "mock-disabled"`） | 2 failed / 56 passed | `test_a_team_model_binding_under_mock_is_a_config_failure`、`test_the_cli_refuses_a_team_model_under_mock` |
| M3 | 种子③：没配 `model` 时也替换端点（回落 `model or ""`） | 4 failed / 54 passed | `test_a_member_preset_without_a_model_inherits_the_parent`、`test_a_member_uses_the_team_presets_table`、`test_the_team_table_wins_over_the_subagent_table`、`test_a_member_without_a_team_table_maps_the_subagent_table` |
| M4 | 种子④：`SubagentArgs` 多一个 `model` 字段 | 1 failed / 57 passed | `test_the_tool_face_has_no_model_field` |
| **M5** | **种子⑤：`_prepare` 只换 `settings.endpoint`、不换 provider（日志与线路不同源）** | 1 failed / 57 passed；**全量 1 failed / 1695 passed** | `test_the_member_request_body_carries_the_bound_model`（线路那条；日志侧的判据仍绿——正是漏判点） |
| M6 | 种子⑥：`TeamPresetEntry.facts()` 不带 `model` | 2 failed / 56 passed | `test_a_reloaded_model_only_changes_the_next_member`、`test_a_model_field_is_compiled_into_the_team_table` |
| M7 | 种子⑦：熔断后换 `deepseek-chat` 续跑一次 | 1 failed / 57 passed | `test_a_budget_break_keeps_a_single_model` |
| M8 | 种子⑧：`[subagent.presets].model` 当合法键（迁移提示失效） | 2 failed / 56 passed | `test_a_model_field_under_subagent_presets_is_a_migration_hint`、`test_the_cli_points_a_subagent_model_at_the_team_table` |
| **M9** | **去掉 `with_model`：`with_model()` 返回 `self`（换模型名但不换实例）** | 1 failed / 57 passed；**全量 1 failed / 1695 passed** | `test_the_member_request_body_carries_the_bound_model` |

**存活变异**：**无**。九个都至少被一条判据杀死。
**全量里唯一红的就是上表那一条**（1696 总数 − 1695 通过 = 1），与 seam 复跑的同名判据一致。

## 一条被判成 dud 的改法（不计入存活）

第一次实现 M4 时把 `model` 加在 `SubagentRequest`（`components.py`）上，**58 条全绿**。
复核后这不是覆盖缺口：工具 schema 由 `SubagentArgs`（pydantic）生成，`SubagentRequest` 只是策略层的
内部入参，加字段在**任何外部可观察面**上都不可见 —— 按纪律属于 **dud mutant**（语义等价），
不算存活。把锚点换到 `SubagentArgs` 之后立刻被 `test_the_tool_face_has_no_model_field` 杀死。
**教训**：「schema 多一个字段」这类种子必须打在**真正生成 schema 的那个模型**上，否则测的是空气。

## 还原核对

每个变异还原后 sha256 与改坏前一致（`restored=OK`），三处被改文件的短哈希：

- `config/assembly.py` `a7818f3d76a35e31…`（M1 / M2 / M8）
- `tools/subagent.py` `ba59e89f1a0b5248…`（M3 / M4 / M5 / M6）
- `loop/turn_loop.py` `f282eb6cd468fa03…`（M7）
- `provider/openai_compat.py` `de9ae81a5a633320…`（M9）

复跑前后 `git status --short -- src tests` 均为空。

## 未覆盖 / 本轮纪律缺口

1. **全量只复跑了 M5 与 M9**（要求的两条）；M1–M4、M6–M8 只跑了 seam 三文件。仓库纪律写的是
   「每个变异跑全量」，单轮全量在本沙箱是 820 s，七个变异全量约 96 min——本轮没做，
   如实记在这里，不留给下一个人去发现。首轮 C-10 的经验是：seam 子集确实会漏
   「跨文件的词表可达性」类判据（那次漏了 4 条），本次七个变异是否存在同类漏杀**未验证**。
2. **`rebind_model` 的 `FixtureProvider` 直通分支**（mock 原样返回）没有变异：装配期已拒
   「mock + model」，那条分支在真实路径上不可达，改坏它没有可观察后果（也是 dud）。
3. **`TeamPresetCatalog` 重载期的 provider 事实**（`_provider` 传参）没有单独变异：M2 改的是
   `build_team_presets` 的归属判据，装配期与重载期共用它，但「重载候选在 mock 下写 `model`
   必须保持旧表」这条没有专属判据变红（现判据只覆盖装配期）。**未验证**。
