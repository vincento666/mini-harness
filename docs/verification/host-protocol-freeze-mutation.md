# host-protocol-freeze 变异测试

**日期**：2026-12-09。对象：`src/mini_harness/cli/host.py`（零运行时改动的 change，变异用来证明判据可红）。
判据：`tests/test_cli_host_protocol_surface.py`（23 条）+ `test_cli_host_capabilities.py`（同源 health 形状）。
每个变异单独施加 → 跑判据 → 记录变红项 → `git checkout --` 还原（还原前确认工作区只有变异本身）。

| # | 变异（改法） | 变红的测试 | 结论 |
|---|---|---|---|
| M1 | 不注册 `GET /sessions/{id}/history/events` 路由 | `test_frozen_route_is_routed[...history/events...]` | 杀死（也是 tasks 1.3 的「先红」证据） |
| M2 | `protocol` 序列化成字符串 `"1"` | `test_health_shape_is_v1`（`type is int` 断言） | 杀死 |
| M3 | `features` 顺序改成 `["chunks","delta"]` | `test_health_shape_is_v1`、capabilities 默认值断言（2 条） | 杀死 |
| M4 | capabilities 少 `queue_depth` 键 | 6 条（health 精确字典与键集合断言） | 杀死 |
| M5 | 关掉鉴权（guard 恒放行） | `test_auth_is_checked_before_routing`（200 != 401） | 杀死 |
| M6 | `OPTIONS` 预检返回 200 而不是 204 | `test_options_and_head_are_frozen_exceptions` | 杀死 |

**结论**：6 个变异全部被至少一条判据杀死，无存活；覆盖 contract 坏法 1（删路由）、5（protocol 类型）、6（features/capabilities 形状）、7（鉴权先于路由）、8（OPTIONS/HEAD 例外）。M1 同时给 tasks 1.3 提供了「判据不是同义反复」的红证。还原后回到 23 passed。
