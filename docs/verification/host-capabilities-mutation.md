# host-capabilities 变异测试

**日期**：2026-12-09。对象：`src/mini_harness/cli/host.py::_capabilities`。
判据：`tests/test_cli_host_capabilities.py`（6 条，含单元级 0 断言）。每个变异单独施加 →
跑该文件 → 记录变红项 → `git checkout --` 还原（还原前确认工作区只有变异本身）。

| # | 变异（改法） | 变红的测试 | 结论 |
|---|---|---|---|
| M1 | 去掉 `int(...)`，把 float 常量直序列化成 `300.0` | `test_health_reports_default_capabilities`、`test_capabilities_leak_nothing_and_hold_only_bools_and_ints` | 杀死 |
| M2 | 两个 allow 字段与启动 flag 错位（对调） | `test_capabilities_follow_the_startup_flags`（两个参数组）、`test_capabilities_are_a_stable_snapshot_until_restart` | 杀死 |
| M3 | 往 capabilities 里漏 `workspace` 绝对路径 | `test_capabilities_leak_nothing_and_hold_only_bools_and_ints`、两个精确字典断言 | 杀死 |
| M4 | `queue_depth` 报成 2 | 默认值与两条 flag 参数组、快照测试（4 条） | 杀死 |

**结论**：4 个变异全部被至少一条判据杀死，无存活变异；对应坏法清单 2（字段错位）、
5（float 直序列化）、6（路径泄漏）与默认值漂移。还原后回到 6 passed。
