# Tasks: E2 组件接缝 — SubagentPolicy（整体 spawn 策略）

## 1. 组件契约与清单（切片 1）

- [x] 1.1 `components.py`：`SubagentRequest` / `SubagentOutcome` / `SubagentPolicy` 协议、`NullSubagentPolicy`、`SessionComponents.subagent` 与 payload 9 条
- [x] 1.2 `compose_components(..., subagent=None)`；`DEFAULT_COMPONENTS.subagent = NullSubagentPolicy()`
- [x] 1.3 seam ①：判据——默认装配 `session/start.payload.components` 恰 9 条且末项 `subagent/inherit`；配置 `[subagent]` 时为 `subagent/presets` 且同一配置两次 hash 相同；`DEFAULT_COMPONENTS` 为 `subagent/none`；fake 策略 `info` 进清单

## 2. 默认策略迁移与装配（切片 2）

- [x] 2.1 `tools/subagent.py`：`SubagentPresets` → `DefaultSubagentPolicy`，实现 `info` / `allowed_presets` / `spawn`；`_run_subagent` / `_child_settings` / `_chosen_preset` / `_final_text` / `_child_result` 迁入策略私有方法
- [x] 2.2 `tools/subagent.py`：工具 `run` 只做 args → request、取 `components.subagent`、调用 `spawn`、映射 outcome → 既有结果词；工具的 `run` 与工具定义闭包不再读 `MAX_DEPTH`/`MAX_ACTIVE_SUBAGENTS`，也不再持有 preset 表（常量保留在 `session/delegation.py` 供策略默认值与测试使用）
- [x] 2.3 `config/assembly.py`：`build_subagent_policy(raw, skills)`（共用 `known_tools(skills)`，沿用两阶段空 `registries` 回填）；`build_registry(..., *, subagent_policy=None)`；`session/assembly.py` 构造一次并同时传给 registry 与组件
- [x] 2.4 seam ②/⑦：判据——fake `spawn` 返回哨兵 `ok` 时结果正文为哨兵且无新子日志；返回 `invalid_args` / `depth_exceeded` / `activation_limit` / `denied_by_fence` / `io_failed` 时映射到既有结果词；沙箱放宽与未知 preset 是 `TOOL_ARGS_INVALID` 且不建子日志；无最终文本仍带停止原因；无会话运行时是 `TOOL_IO_FAILED`；`ok` + 空文本不丢 `stop_reason`；配置 `subagent/presets` 时子工具表/persona/技能层来自策略；registry 用默认策略构建、组合期换 fake 仍生效（工具不闭包捕获策略）；默认路径与改动前逐点一致；`turn_loop.py` 不含 fake 名称

## 3. 测试迁移与文档（切片 3）

- [x] 3.1 `tool_harness` 增加统一 helper / 常量（`DEFAULT_COMPONENTS` + `DefaultSubagentPolicy()`），`build_session_env` 默认注入；把 `tests/test_subagent.py` 里 `replace(DEFAULT_COMPONENTS, tool=...)` / `replace(DEFAULT_COMPONENTS, memory=...)` 的继承类用例改用该 helper；preset 与额度用例显式传自己的策略；`test_vocabulary_reachability` 的委派额度用例同步
- [x] 3.2 更新默认 payload / 组件清单断言（`tests/test_components.py` 等从 8 条改 9 条）与既有 subagent 用例的注入方式
- [x] 3.3 补一条「preset 的 tools 含 `subagent`」的递归编译用例；文档：`docs/reference/e2-component-seams.md` 的「本轮范围」补 `SubagentPolicy`；`docs/CURRENT.md` 状态

## 4. 收尾

- [ ] 4.1 真实端点验收
- [ ] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/e2-subagent-policy-uat.md`）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/e2-subagent-policy-mutation.md`）
- [ ] 4.4 Learning Gate
