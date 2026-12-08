# E2 组件接缝：ToolPolicy（工具面与并发）

## Why

E2 首批已把上下文装配、压缩与 provider 失败判定抽成会话级组件，但工具仍由 `ToolRegistry` 直接交给轮循环：模型看到哪些工具、只读调用能否并发、并发上限多少，都写死在 `turn_loop.py` 的四处读取与 `_dispatch_batch` 里。R3（模块级 harness 进化）要能一次只换工具组件并在 held-out 上归因；没有这个接缝，换工具面或调度策略必须改核心代码。

## 一手调研（DSH，`841f76d3c51966375ebed9b25512ebce4ac02079`）

- `packages/core/tools/README.md`：`ctx.tools` 与每个 root registry 实现 `ToolRegistry`（`register` / `include` / `get` / `getAll`）；`ctx.tools.restrict(filter)` 对单个 Agent 施加 allow/deny 掩码，被遮蔽的工具从 `get()` / `getAll()` 与模型 schema 一起消失；调用被遮蔽的工具在派发时失败为 `UNKNOWN_TOOL`。
- 同文：`defineTool` 声明 `parallel-safety`；Agent step 的并发由 agent-loop 配置（`maxParallelToolCalls`，默认 10）控制；六段管线是固定的，policy 只挂 `guard` / `restrict` / `executionMode`。
- 同文：模型每个 step 前捕获 `ToolStep`，该 step 的 prompt、batch 与 program 调用只认这份定义；注册或替换在模型响应期间生效于下一个 step。

**对齐结论**：`aligned` 于「工具面与 lookup 同源、按会话/Agent 遮蔽、并发类别与上限可配」；`simplified` 掉六段管线上的可注册事件（`tools/pre-execute` / `guard` / `tools/execute` / `tools/post-execute`）与多层 registry 合并，保留 mini 既有的固定六段与围栏。代价：组件不能改写管线，只能改工具面与调度；由人裁决接受。

## What Changes

- `src/mini_harness/components.py` 新增 `ToolPolicy`：
  - `info`、`bind(registry)`、`specs()`、`lookup(name)`、`concurrency(definition)`、`max_parallel`；
  - `DefaultToolPolicy` 持有 registry，`specs` / `lookup` 纯委托，`concurrency` 默认取 `definition.concurrency`（`None` 时按 `mutates` 推导），`max_parallel` 为 8。
  - 并发策略只能**更保守**：内核仍保证 `exclusive` 串行、`parallel` 上限 ≤ 8（`max(1, min(policy.max_parallel, 8))`）；策略 MAY 把 `parallel` 追加为 `exclusive` 或降低上限，MUST NOT 把 `exclusive` 改回 `parallel` 或突破 8。
- `SessionComponents` 增加 `tool: ToolPolicy`，`session/start.payload.components` 变为 6 条（`provider` / `approval` / `tool` / `context` / `compaction` / `failure`）。
- 新增 `bind_tool(components, registry)`，组合期把策略绑定到会话的 registry；`compose_components(settings, registry=...)` 直接返回绑定后的默认组合。
- `SessionEnv.registry` 移除；轮循环的模型工具面（`session/start.payload.tools`、`model/request.tools`、两次 `provider.generate`）与 `_dispatch_batch` 的 `exclusive` / 信号量全部改走 `env.components.tool`。`dispatch_tool_call` 的注册表参数收窄为 `ToolCatalog` Protocol，`ToolRegistry` 与 `ToolPolicy` 都结构化满足。
- 子会话无 preset 时继承父策略（同一已绑定策略，不重绑）；有 preset 时绑定到 preset registry。

## Impact

- 代码：`components.py`、`loop/turn_loop.py`、`session/assembly.py`、`cli/main.py`、`session/host.py`、`tools/subagent.py`、`tools/dispatch.py`、`tools/registry.py`（`ToolCatalog`）。
- 规格：`session` delta（组件清单增加 `tool`，新增工具面/并发/遮蔽场景）。
- 测试：seam ①（会话装配与清单）、seam ②（派发与并发）、seam ⑦（子会话继承）；默认路径逐点不变。
- 文档：`docs/reference/e2-component-seams.md` 的「本轮范围」补一条 ToolPolicy；`docs/verification/e2-tool-policy-uat.md`。

## Non-goals（本轮明确不做）

- 不做 HMR、文件 watch、运行中会话内替换、组件目录发现、CLI overrides。
- 不换六段管线、围栏/审批、工作区边界、写前必读 CAS、工具实现、结果收尾（`finalize_content` / spill / 剪枝）。
- 不做工具动态注册、远程组件、多层 registry 合并、依赖求解、多租户隔离。
- 不新增事件类型、结果词、停止理由；被遮蔽工具的调用沿用 `UNKNOWN_TOOL`。
- 不改 A–F 不变量；`ToolPolicy` 不是授权层，围栏与审批仍是内核。

## 人裁决（阶段六问，2026-12-03）

1. **非目标**：只抽工具面与并发；管线、围栏、CAS、结果收尾都不动。
2. **最易「做完但不对」的判据**：**伪遮蔽**——只改 `session/start.payload.components` 或只改 `specs()`，被遮蔽工具仍能通过 `lookup` 执行。对策：`specs()` 与 `lookup()` 同源于策略；判据让 fixture 仍发被遮蔽工具的调用，必须得到 `UNKNOWN_TOOL`；并检查 `turn_loop.py` diff 不含 fake 分支。
3. **一手调研**：已核对 DSH `packages/core/tools/README.md`（上述 commit）；六段管线不可换是 DSH 与本仓库 M10 的共同结论。
4. **不变量**：A–F 不动；只新增一个组件清单项，工具面与调度读取改走接口。
5. **预授权简化**：不做 `guard` / `pre-execute` / `post-execute` 的可注册事件；不做多层 registry；`max_parallel` 保持 mini 既有 8（DSH 默认 10），且策略只能收窄不能放宽。
6. **范围上限**：4 个实现切片；遇到「管线也要可换」或「需要新授权语义」的设计分叉就停。
