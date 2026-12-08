# e2-subagent-policy 变异测试

**日期**：2026-12-04。基线为 `change/e2-subagent-policy` 实现提交；每个变异改坏一处实现 → 跑对应判据 → 还原并确认工作区只剩本轮补的两条测试。每条变异都改可观察行为，无 dud mutant。

| # | 变异 | 改法 | 变红的判据 | 结论 |
|---|---|---|---|---|
| 1 | 结果词映射缺项 | `_RESULT_WORDS` 删去 `depth_exceeded` | `test_outcome_status_maps_to_existing_result_words[depth_exceeded-…]`（1 failed，键缺失以 `StopIteration` 冒出） | 杀死 |
| 2 | 无会话运行时不再兜底 | 删掉 `run` 里 `session is None` 的早返回 | `test_the_tool_needs_a_session_runtime`（`AttributeError: 'NoneType'`） | 杀死 |
| 3 | 空文本丢停止原因 | `_to_tool_result` 的 `ok` 分支去掉 `（{stop_reason}）` | `test_a_fake_ok_without_text_keeps_the_stop_reason`（content 不含 `MAX_STEPS`） | 杀死 |
| 4 | 白名单不进 schema | `_args_model` 忽略 `allowed`，总返回 `SubagentArgs` | `test_the_whitelist_becomes_an_enum`（`KeyError: 'agent_preset'`） | 杀死 |
| 5 | 子档位可放宽 | `_child_settings` 删掉 `_SANDBOX_WIDTH` 比较，直接采用请求档位 | `test_the_child_sandbox_cannot_be_wider_than_the_parent`（`TOOL_IO_FAILED` 而非 `TOOL_ARGS_INVALID`） | 杀死 |
| 6 | 未知 preset 冒充成功 | `spawn` 的 `registry is None` 分支返回 `status="ok"` | `test_an_unknown_preset_is_a_result`（`OK` 而非 `TOOL_ARGS_INVALID`） | 杀死 |
| 7 | 深度闸门边界错 | `spawn` 的 `depth > max_depth` 改成 `>=` | `test_subagent_writes_its_own_log`（0 份子日志） | 杀死 |
| 8 | 清单 hash 漏掉 preset 工具 | `_deploy_facts` 把每档 `tools` 固定为 `[]` | 初跑全绿（存活）→ 补 `test_preset_tools_change_the_manifest_hash`，变异下红（两档 hash 同为 `87073c6b982a`） | 先存活，补判据后杀死 |
| 9 | 围栏拒绝不分审批 | `_child_outcome` 一律判 `denied_by_fence`，不看 `APPROVAL_` 前缀 | `test_a_child_approval_is_unavailable`（`DENIED_BY_FENCE` 而非 `DENIED_BY_APPROVAL`） | 杀死 |
| 10 | 显式 preset 被忽略 | `_to_request` 把 `preset` 固定为 `None` | 初跑 46 passed（存活）→ 补 `test_an_explicit_agent_preset_selects_the_child_tools`，变异下红（子 preset 仍是 `reader`） | 先存活，补判据后杀死 |

## 未做成变异的种子

- 「工具闭包捕获策略」在当前结构下不可表达：registry 构建时未传策略（`policy=None`），闭包没有可捕获的对象；`test_a_fake_policy_changes_the_delegation_result` 断言组合期替换仍生效，已覆盖「运行期从组件取」这一行为。
- 「`compose_components` 不携带 subagent」会直接改坏组件清单与装配，`test_components` 的 9 条断言与大量会话用例会同时红，属粗粒度变异，未单独跑。

## 结论

十条变异中 8 条初次即被现有判据杀死；2 条存活（#8 `_deploy_facts` 漏掉 preset 工具、#10 显式 `agent_preset` 无判据），均已补测试并在变异下确认变红。补测后全量门禁：1088 passed / 6 skipped，覆盖率 `TOTAL 94.74%`（≥94），ruff 与 `mypy --strict` 全绿。无存活变异。
