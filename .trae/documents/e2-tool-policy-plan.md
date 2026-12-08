# e2-tool-policy 实施计划（修订：策略持有 registry）

## Context

E2 首批已归档（`e2-component-seams`，`main` `e7abc10`）。按 `docs/reference/e2-component-seams.md` §10，下一个组件是 `ToolPolicy`。

M10 已把工具执行收成固定六段管线；`ToolDefinition` 带 `concurrency`，`turn_loop._dispatch_batch` 用 `definition.concurrency` 与 `MAX_PARALLEL_TOOLS = 8`。DSH 一手（`packages/core/tools/README.md`，commit `841f76d3c51966375ebed9b25512ebce4ac02079`）：工具面由 registry/`restrict` 遮蔽，`get()`/`getAll()` 与模型 schema 同源；并发由 `executionMode` / `maxParallelToolCalls` 控制；六段管线固定。

人裁：ToolPolicy **持有 registry**，`specs()` / `lookup()` / `definitions()` 同源，因此被遮蔽的工具在派发时是 `UNKNOWN_TOOL`（对齐 DSH restrict）。六段管线、围栏/审批、CAS、结果收尾（`finalize_content`）保持固定；默认实现纯委托，默认路径零行为变化。

## 目标形状

`src/mini_harness/components.py`：

```python
class ToolPolicy(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    def bind(self, registry: ToolRegistry) -> ToolPolicy: ...
    def specs(self) -> list[ToolSpec]: ...
    def lookup(self, name: str) -> ToolDefinition | None: ...
    def definitions(self) -> list[ToolDefinition]: ...
    def concurrency(self, definition: ToolDefinition) -> ConcurrencyClass: ...
    @property
    def max_parallel(self) -> int: ...

@dataclass(frozen=True)
class DefaultToolPolicy:
    registry: ToolRegistry | None = None
    info: ComponentInfo = ComponentInfo("tool/default", COMPONENT_VERSION, _config_hash({}))
    # bind -> DefaultToolPolicy(registry)；未绑定调用 specs/lookup/definitions 抛明确错误
    # specs/lookup/definitions -> 纯委托 registry
    # concurrency -> definition.concurrency（None 时按 mutates 推导，与 __post_init__ 同规则）
    # max_parallel -> DEFAULT_MAX_PARALLEL_TOOLS（8）
```

- `SessionComponents` 增加 `tool: ToolPolicy`，`payload()` 顺序 `provider / approval / tool / context / compaction / failure`（6 条）。
- 新增 `bind_tool(components, registry) -> SessionComponents`（内部 `replace(components, tool=components.tool.bind(registry))`），组合期绑定唯一入口。
- `DEFAULT_COMPONENTS.tool = DefaultToolPolicy()`（未绑定占位）；所有生产/测试入口经 `bind_tool` 绑定。
- `compose_components(settings, *, registry)` 直接返回已绑定的默认组合。
- `MAX_PARALLEL_TOOLS` 保留在 `turn_loop` 作为 `DEFAULT_MAX_PARALLEL_TOOLS` 的别名，避免两处数值漂移。

## 改动点

1. **`components.py`**：协议、默认实现、`bind_tool`、`SessionComponents.tool`、payload 顺序；类型用 `TYPE_CHECKING` 导入避免循环。
2. **`loop/turn_loop.py`**：
   - `SessionEnv.registry` 移除，改用 `env.components.tool`；
   - `start_session` 的 `session/start.payload.tools`、`run_turn` 的 `tool_names` 与 `provider.generate`、`_recover_overflowed_request` 的 `tool_names` 与重试 `generate` 全部改 `env.components.tool.specs()`；
   - `_dispatch_batch` / `_race_with_cancel` 接受 `ToolPolicy`（或其 catalog 面），`exclusive` 用 `tool.concurrency(definition)`，信号量用 `tool.max_parallel`；
   - `run_session` 去掉 `registry` 参数，直接用 `components.tool`。
3. **`session/assembly.py`**：`Prepared.registry` 移除；`compose_components(settings, registry=registry)`；`Prepared.components` 即唯一工具事实源。
4. **`cli/main.py` / `session/host.py`**：删除 `registry=prepared.registry` 等传参，改用 `prepared.components`。
5. **`tools/subagent.py`**：子会话继承父策略（`bind_tool` 到父 registry）；有 preset 时 `bind_tool(..., preset_registry)`。
6. **`tools/dispatch.py`**：`dispatch_tool_call` 的注册表参数类型收窄为 `ToolCatalog` Protocol（`lookup` / `definitions` / `specs`），`ToolRegistry` 与 `ToolPolicy` 都结构化满足。
7. **`tests/tool_harness.py`**：`build_session_env` 内部 `bind_tool(components, raw_registry)`；`run_session_fixture` 不再向 `run_session` 传 registry；`env.registry` 引用改 `env.components.tool`。
8. **既有测试**：`test_components.py` 清单 5→6、索引更新；`test_session_assembly.py` / `test_default_workspace.py` 的 `prepared.registry` 改 `prepared.components.tool`。

## 可观察行为与判据

| 行为 | 判据（seam ①/②） |
|---|---|
| 默认组合多一条 `tool/default`，行为逐点不变 | `session/start.payload.components` 6 条且顺序固定；既有默认会话测试全绿 |
| fake `ToolPolicy.specs()` / `lookup()` 遮蔽 `bash` | `session/start.tools`、每次 `model/request.tools` 与 provider 收到的 tools 都不含 `bash`；fixture 仍发 `bash` 调用时 `tool/result.outcome == UNKNOWN_TOOL` |
| fake `ToolPolicy.concurrency()` 让只读工具串行，或 `max_parallel=1` | 同一批两个只读调用的执行区间不重叠（复用 `timed_registry` 的区间观测） |
| 会话隔离 | 同一进程先后用 fake 与默认组合开会话，两份清单不同且 A 的后续轮仍走 fake |

## 坏法清单（变异种子）

1. 只改 `SessionComponents.payload()` 加清单，轮循环仍读原始 registry → 工具面判据红。
2. `specs()` 走策略但 `lookup()` 不走 → 被遮蔽工具的 `UNKNOWN_TOOL` 判据红。
3. `_dispatch_batch` 仍用 `definition.concurrency` / 常量 8 → 并发判据红。
4. 默认 `concurrency` 推导与 `ToolDefinition.__post_init__` 不一致 → 既有并发测试红。
5. `bind_tool` 被跳过或绑定到错误 registry → 默认工具面/子会话 preset 判据红。
6. `turn_loop.py` 出现 fake 名字或分支 → UAT/变异判据红。

## 不验什么

- 不换六段管线、围栏/审批、CAS、工具实现、结果收尾预算（`finalize_content`、spill、剪枝）。
- 不做工具动态注册/远程组件/HMR/组件目录发现。
- 不改 A–F 不变量、事件词表、停止理由、`session/start` 既有字段。
- 不承诺“遮蔽 = 授权”：围栏/审批仍是内核；ToolPolicy 只决定会话内的工具面与调度。

## 执行步骤

1. `scripts/new-change.sh e2-tool-policy session` 建分支与骨架；写 proposal / specs delta / design / tasks / verification-contract / UAT 骨架。
2. 独立子代理契约与对齐复核（六项 + DSH 十项），修 GAPS 后把 proposal 交人审。
3. 批准后 TDD 小切片：
   - 切片 1：`ToolPolicy` + `DefaultToolPolicy` + `bind_tool` + 清单 6 条（更新既有断言）。
   - 切片 2：`SessionEnv.registry` 移除，模型面四处改走 `components.tool.specs()`。
   - 切片 3：`dispatch` 收窄到 catalog，`_dispatch_batch` 改走 `concurrency()` / `max_parallel`。
   - 切片 4：`lookup` 遮蔽判据（`UNKNOWN_TOOL`）+ 会话隔离。
4. 四道门禁（ruff format/check、`mypy --strict`、pytest + coverage ≥94）。
5. 真实端点验收（openrouter / qwen3.8-27b）、UAT（独立代理）、变异一轮、Learning Gate。
6. 归档并同步 session 主规格；`openspec validate --all --strict` 全绿后合入 `main`（遇停点才请示）。

## 验证命令

```bash
uv run ruff format --diff src tests
uv run ruff check src tests
uv run mypy --strict src
uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing
openspec validate e2-tool-policy --strict
scripts/check-change.sh e2-tool-policy
```

测试与真实端点需要 `dangerouslyDisableSandbox: true`（`~/.mini-harness` 权限）。
