# e2-tool-policy — 变异测试记录

**日期**：2026-12-03。基线：`tests/test_components.py` 14 passed；全量 1060 passed / 95.25%。

| # | 变异 / 改法 | 跑了什么 | 变红的测试 | 结果 |
|---|---|---|---|---|
| 1 | `_dispatch_batch` 的 `exclusive` 只看 `definition.concurrency`，忽略 `tool.concurrency()`（把策略的追加独占删掉） | `test_fake_tool_policy_serializes_parallel_calls` | 同批两个只读调用区间重叠，`assert not _overlaps` 红 | killed |
| 2 | `read_slots` 写死 `MAX_PARALLEL_TOOLS`，忽略 `tool.max_parallel` | `test_tool_policy_cannot_relax_kernel_bounds` | `max_parallel=0` 被当成 8，两个 glob 重叠，断言红 | killed |
| 3 | `bind_tool` 直接返回原 components，不绑定 registry | `tests/test_components.py` 全文件 | 12 failed：未绑定的 `DefaultToolPolicy` 抛 `RuntimeError`，fake 策略的 `registry` 仍为 `None` | killed |
| 4 | `SessionComponents.payload()` 去掉 `self.tool.info` | `test_session_start_records_component_manifest` | 清单少 `tool/default`，期望列表比对红 | killed |

**还原确认**：每个变异都先看 `git status` 再改回；还原后 `tests/test_components.py` 14 passed，基线未漂移。没有存活变异，没有 dud mutant。
