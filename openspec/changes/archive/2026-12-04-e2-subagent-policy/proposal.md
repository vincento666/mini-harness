# E2 组件接缝：SubagentPolicy（整体 spawn 策略）

## Why

`e2-component-seams.md` 对 `SubagentPolicy` 的定义是「spawn、深度、并发上限、父子日志」，但现状把这些全部硬编码在 `tools/subagent.py::_run_subagent`：深度/容量来自 `session/delegation.py` 的模块常量，preset 表由工具闭包持有，子日志创建、等待与取消、最终文本读取都在工具函数里。换一种 spawn 策略（拒派、改限额、换 preset 解析、将来的异步交付或外部后端）必须改工具代码，接缝没有形成；R3 无法只替换这一块做 A/B。

本 change 把 spawn 的**决策与全流程**收进会话级组件 `SessionComponents.subagent`；工具只保留参数 schema 与「结构化结果 → 现有结果词」的映射。内核的 `run_session_env`、`EventLog`、轮循环、取消原语与工具管线不动。

## 一手调研（DSH）

- DSH 公开仓库（固定 commit `fcc0ad46`）的 `packages/subagent/subagent/README.zh.md`：服务 seam、容量（`maxActiveSubagents` 默认 8，按 subagent 树计）、深度（`maxDepth` 默认 1）、结算与清理、完成通知与 `subagent:delegation` 声明。
- `packages/subagent/subagent-spawn-in-process/README.zh.md`：进程内后端创建子 Agent，**不导入父方的 Agent 局部工具限制**。
- `packages/subagent/tool-subagent/README.zh.md`：工具 schema 只有 `agentPreset` / `allowedAgentPresets`，没有任意工具名列表；选中的 preset 在启动时解析，失败返回出错的工具结果、不启动子级。
- 本仓库的系统笔记与逐项对照：`docs/reference/dsh-subagent-design.md`（第 3 节三层结构）、`docs/verification/m12-subagent-delegation-dsh-review.md`（commit `fcc0ad46`）。

**DSH 的三层与 mini 的边界**：工具面（schema / 启动 / 返回名字）→ 服务（容量、深度、结算、清理）→ 后端（进程内 spawn）。本 change **把服务与进程内后端合成一个 `SubagentPolicy`**：mini 只有进程内 spawn（fork deferred、无冷恢复、无外部后端），再拆 policy + runner 两层是在为不存在的变体建模；出现异步完成通知或外部后端时再拆。内核侧：mini 的 `run_session_env` / `EventLog` / 工具管线保留、不因抽离改动；「DSH 服务也不拥有 runtime」属**推断/未核到**（仓库引用没有一手赋值点）。工具面仍只做 schema 与结果词，不拥有生命周期。

**对齐结论**：**行为 aligned**（spawn 生命周期、preset 解析、父子日志信息边界、工具面）；**结构 simplified**（服务与进程内后端合并，代价是不能独立替换后端，触发条件见下）。其余 `simplified`：同步等待而非完成通知、深度 1、每父 8、子门 `UNAVAILABLE`（均沿用 M12 已记账）；`deferred`：fork、外部后端、冷恢复、agent 命名、异步交付、工具级 `maxDepth` 覆盖（触发条件：出现需要按调用放宽深度的真实场景，且先定「每树 8」的容量语义）。

## What Changes

- `src/mini_harness/components.py`：
  - 新增 `SubagentRequest` / `SubagentOutcome`（dataclass；`status` 含 `invalid_args`，`ok` 无文本时带 `stop_reason`）与 `SubagentPolicy` Protocol：`info`、`allowed_presets()`、`async spawn(request, parent, *, parent_tool_call_id) -> SubagentOutcome`。
  - 新增 `NullSubagentPolicy`（`subagent/none`）：白名单为空，`spawn` 返回 `io_failed`「未装配子代理策略」。
  - `SessionComponents` 增加 `subagent: SubagentPolicy`，`payload()` 变 9 条（末项 `subagent`）。
  - `compose_components(..., subagent=None)`，空时用 `NullSubagentPolicy`。
- `src/mini_harness/tools/subagent.py`：
  - `SubagentPresets` 变为 `DefaultSubagentPolicy`，实现协议：持有 default/allowed/编译后的 registries/persona/skill dirs 与 `max_depth`/`max_active`；`info` 为 `subagent/presets`（有配置）或 `subagent/inherit`（无配置）。
  - `spawn` 承载现 `_run_subagent` 的全流程：深度/容量判定、preset 解析（请求 → 默认 → 继承父）、persona、技能层 `scoped`、子 `SessionEnv` 与子日志创建、`asyncio.shield` 等待、取消桥、最终文本读取、子会话收尾与宿主登记。
  - 工具 `run` 只做：`SubagentArgs → SubagentRequest`、从 `context.session.components.subagent` 取策略、调用 `spawn`、把 `SubagentOutcome` 映射为现有结果词与文案。
- `src/mini_harness/config/assembly.py`：`_presets` 迁为 `build_subagent_policy(raw, skills)`；`build_registry(..., *, subagent_policy=None)` 保持既有调用点返回 `ToolRegistry`。
- `src/mini_harness/session/assembly.py`：无论有没有 `[subagent]` 都构造默认策略（无配置为 `subagent/inherit`），同一对象供 `build_registry` 与 `compose_components(subagent=...)`。
- 测试：`tool_harness.build_session_env` 默认注入 `DefaultSubagentPolicy()`；preset 与额度用例显式传 `components=replace(DEFAULT_COMPONENTS, subagent=...)`；默认 payload 期望 9 条。

## Impact

- 代码：`components.py`、`tools/subagent.py`、`config/assembly.py`、`session/assembly.py`。
- 规格：`session` delta（组件清单 9 条 + 替换策略场景）、`subagent-delegation` delta（spawn 生命周期经组件；深度/容量/preset/persona/技能层事实源改经组件）。
- 测试：seam ①（装配与 payload）、②（工具注册与管线）、⑦（委派与子日志）；除 `session/start.payload.components` 新增末项 `subagent` 外，默认路径逐点不变。
- 文档：`docs/reference/e2-component-seams.md` 的「本轮范围」补一条；`docs/CURRENT.md`（归档时）。

## Non-goals（本轮明确不做）

- 不新增配置键；不改 `[subagent]` TOML 形状、默认值（`maxDepth=1` / `maxActiveSubagents=8`）、preset 解析顺序与配置错误码。
- 不做 DSH 的异步完成通知、fork、agent 命名、工具级 `maxDepth` 覆盖、父代答审批、外部后端与冷恢复。
- 不抽 `DelegationState`（活跃计数是会话状态，不是策略）；不改事件词表、日志 schema、结果词表。
- 不改 `run_session_env`、`EventLog`、工具管线与取消原语；不变量 A–F 不动。
- 不做 HMR、组件目录发现、CLI overrides、运行中会话内替换。

## 人裁决（阶段六问，2026-12-04）

1. **非目标**：只抽子代理的 spawn 生命周期与部署事实；内核、日志配对规则、结果词表、配置形状不动。
2. **最易「做完但不对」的判据**：**伪完成**——`payload()` 加了 `subagent`，但 `_run_subagent` 仍直接读模块常量或闭包 preset。对策：fake 策略必须能改变限额、preset 与派发结果；`tools/subagent.py` 不得再读 `MAX_DEPTH`/`MAX_ACTIVE_SUBAGENTS` 或持有 preset 表；`turn_loop.py` 不含 fake 名称。
3. **一手调研**：已核对 DSH `subagent` / `subagent-spawn-in-process` / `tool-subagent` README（commit `fcc0ad46`）与本仓库系统笔记；本机无 DSH 源码检出。
4. **不变量**：A–F 不动；子日志仍由 `EventLog` 创建，父日志仍只有一对 tool 记录；结果词表由工具固定。
5. **预授权简化**：服务与进程内后端合成一个组件；不做异步交付/外部后端/冷恢复；`DelegationState` 不抽。
6. **范围上限**：3 个实现切片；遇到「需要新增配置键」「需要改变结果词表或日志 schema」「需要拆分后端」的设计分叉就停。
