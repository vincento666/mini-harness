# 验证契约

**日期**：2026-12-04。这是人审的那一页；通过后进入 apply。

## 目标

把子代理的 **spawn 生命周期**（深度、容量、preset、persona、技能层、子会话与子日志创建、等待/取消、最终文本）从 `tools/subagent.py` 收进会话级组件 `SessionComponents.subagent`；换一个 fake 策略不改 `turn_loop.py` 与 `tools/subagent.py` 就能改变派发结果；默认行为、日志配对与结果词逐点不变。

## 可观察行为

1. 默认装配（无 `[subagent]`）的组件清单末项是 `subagent/inherit`，共 9 条；配置 preset 时为 `subagent/presets`；`DEFAULT_COMPONENTS` 为 `subagent/none`（seam ①）
2. 组合期替换 `SubagentPolicy` 后，`subagent` 工具的结果、是否创建子会话、子会话的 preset / tools / persona / 技能快照跟着变（seam ② / ⑦）
3. 默认策略下的深度/容量结果词、父子日志配对、子 `session/start` 字段与最终文本与改动前逐点一致；除 `components` 新增末项外，其余事件与字段不变（seam ⑦）
4. 同一进程两套组件互不影响；运行中的会话不受后续替换影响（seam ① / ⑦）
5. 三条既有可达路径不丢：沙箱放宽/未知 preset → `TOOL_ARGS_INVALID`；无最终文本仍带停止原因；无会话运行时 → `TOOL_IO_FAILED`（seam ② / ⑦）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ①：`session/start.payload.components` 9 条且顺序固定、末项按配置为 `subagent/inherit` 或 `subagent/presets`；同一配置两次读取 `config_hash` 相同；`DEFAULT_COMPONENTS` 为 `subagent/none` |
| 2 | seam ②/⑦：fake `spawn` 返回哨兵 `ok` → `tool/result` 正文为哨兵、无新子日志；返回 `invalid_args` / `depth_exceeded` / `activation_limit` / `denied_by_fence` / `io_failed` → 既有结果词；fake 用哨兵 preset 建子会话 → 子 `session/start` 的 preset/tools/preset_persona/技能快照来自 fake；registry 用默认策略构建、组合期换 fake 仍生效；工具的 `run` / 闭包不读 `MAX_DEPTH`/`MAX_ACTIVE_SUBAGENTS`；`turn_loop.py` 不含 fake 名称 |
| 3 | seam ⑦：默认策略下既有 subagent 用例全绿（父日志一对 tool 记录、子日志字段、深度/容量结果词、取消、并发）；除 `components` 新增末项外其余字段逐点一致 |
| 4 | seam ①/⑦：同一进程先 fake 后默认各开一次会话，两份清单不同；A 后续轮仍用 fake |
| 5 | seam ②/⑦：沙箱宽于父/未知 preset → `TOOL_ARGS_INVALID` 且无子日志；`MAX_STEPS` 无文本 → `OK` 且文案含停止原因；无 `SessionEnv` → `TOOL_IO_FAILED` 不抛异常 |

## 坏法清单（变异种子）

1. 只改 `payload()` 加清单，工具仍读模块常量/闭包 preset
2. `spawn` 的深度/容量判定仍用固定常量，替换策略的限额不生效
3. preset/persona/技能层仍从闭包取，不来自 `components.subagent`
4. 工具自行创建子会话，绕过 `spawn`（fake 策略无法阻止）
5. 默认 `DefaultSubagentPolicy` 的 `info` 不稳定或 hash 随运行期状态变化
6. `DEFAULT_COMPONENTS` 误用默认实现（裸测试会真的 spawn）
7. 结果映射新增/改名结果词（违反 B）
8. `subagent_tool_definitions(policy)` 的 `run` 闭包捕获策略，组合期 fake 不生效
9. `context.session is None` 直接取属性，抛 `AttributeError`
10. 沙箱放宽/未知 preset 没有可映射状态，被迫新增结果词
11. `ok` 无最终文本时丢掉 `stop_reason`（文案退化成「结束了」）

## 不验什么

- DSH 的异步完成通知、fork、外部后端、冷恢复、agent 命名
- 深度/容量默认值本身（仍是 1 / 8）、preset 解析顺序、TOML 配置形状
- `run_session_env`、`EventLog`、工具管线、取消原语、事件词表与日志 schema
- HMR、组件目录发现、CLI overrides、运行中会话内替换

## 待裁决

无。人已在 2026-12-04 选定「B：整体 spawn 策略」「只做 propose 文档」「策略边界 = 部署事实 + spawn 生命周期」。
