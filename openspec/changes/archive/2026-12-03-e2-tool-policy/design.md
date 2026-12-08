# Design: E2 组件接缝 — ToolPolicy

## 1. 形状（数据与接口）

```python
# src/mini_harness/components.py
class ToolPolicy(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    def bind(self, registry: ToolRegistry) -> ToolPolicy: ...
    def specs(self) -> list[ToolSpec]: ...
    def lookup(self, name: str) -> ToolDefinition | None: ...
    def concurrency(self, definition: ToolDefinition) -> ConcurrencyClass: ...
    @property
    def max_parallel(self) -> int: ...

@dataclass(frozen=True)
class DefaultToolPolicy:
    registry: ToolRegistry | None = None
    info: ComponentInfo = ComponentInfo("tool/default", COMPONENT_VERSION, _config_hash({}))

@dataclass(frozen=True)
class SessionComponents:
    provider: ComponentInfo
    approval: ComponentInfo
    tool: ToolPolicy
    context: ContextPolicy
    compaction: CompactionPolicy
    failure: FailurePolicy
    def payload(self) -> list[dict[str, str]]: ...  # provider/approval/tool/context/compaction/failure

def bind_tool(components: SessionComponents, registry: ToolRegistry) -> SessionComponents:
    return replace(components, tool=components.tool.bind(registry))

def compose_components(
    settings: SessionSettings, *, registry: ToolRegistry, approval_id: str | None = None
) -> SessionComponents: ...
```

`ToolRegistry` / `ToolDefinition` / `ConcurrencyClass` / `ToolSpec` 只在 `TYPE_CHECKING` 下导入 `components.py`；`DefaultToolPolicy` 的运行期方法只依赖鸭子类型，避免 `components` ↔ `tools` 循环导入。

`tools/registry.py` 新增 `ToolCatalog` Protocol（只含 `dispatch_tool_call` 用到的 `lookup`）：

```python
class ToolCatalog(Protocol):
    def lookup(self, name: str) -> ToolDefinition | None: ...
```

`ToolRegistry` 与 `ToolPolicy` 都结构化满足它；`dispatch_tool_call` 的参数类型从 `ToolRegistry` 收窄为 `ToolCatalog`。`ToolRegistry.definitions()` 保留为既有 API，但不进新协议（本轮无生产消费者）。

## 2. 机制（谁在何时做什么）

- **组合**：`session/assembly.py::assemble` 在 `build_registry` 之后调用 `compose_components(settings, registry=registry)`，`Prepared.components.tool` 即本次会话的工具事实源；`Prepared.registry` 移除。
- **绑定**：`bind_tool` 只在组合期调用。`DEFAULT_COMPONENTS.tool` 是未绑定的 `DefaultToolPolicy()`；测试/harness 在拿到真实 registry 后绑定。fake `ToolPolicy.bind` 返回自身或按需返回新实例。
- **模型面**：`start_session` 的 `session/start.payload.tools`、`run_turn` 的 `tool_names` 与 `provider.generate(..., tool.specs(), ...)`、`_recover_overflowed_request` 的 `tool_names` 与重试 `generate` 全部读 `env.components.tool.specs()`。
- **派发**：`_dispatch_batch` / `_race_with_cancel` 接受 `ToolPolicy`；`dispatch_tool_call` 用 `tool.lookup(name)` 解析定义，因此被遮蔽的工具在六段管线的 `pre-execute` 得到 `UNKNOWN_TOOL`。
- **并发（只收窄）**：内核先算 `exclusive`，再与策略求并：
  - `exclusive[i] = definition.concurrency == "exclusive" or tool.concurrency(definition) == "exclusive"`；
  - 只读信号量 `max(1, min(tool.max_parallel, 8))`。
  策略只能让调度更保守，不能把 `exclusive` 改回 `parallel`，也不能突破 8。`exclusive` 的 barrier 顺序、`tool/call` 与 `tool/result` 的落盘规则不变。
- **消费者清单**：`SessionEnv.registry` 字段、`SessionEnv(registry=...)` 的所有构造点（`turn_loop.run_session`、`cli._chat_session`、`host`、`subagent`、`tests/tool_harness`）、`run_session(... registry=...)` 形参、`Prepared.registry` 全部删除或改 `components.tool`；测试里读 `prepared.registry` 的 `tests/test_session_assembly.py` 与 `tests/test_default_workspace.py` 同步改。
- **子会话**：无 preset 时继承父 `components`（同一已绑定策略，不重新绑定）；有 preset 时 `bind_tool(with_approval(parent.components, "unavailable"), preset_registry)`。`bind` 的实现决定 fake 策略在子会话里的行为：默认策略绑定新 registry，fake 可返回自身。
- **记录**：`session/start.payload.components` 多一条 `tool/default`；`config_hash` 仍只哈希配置（默认 `{}`）。

## 3. 语义（默认值、边界、错误）

- 默认实现纯委托：`specs/lookup` 就是 registry 的同名方法；`concurrency` 返回 `definition.concurrency`（`None` 时按 `mutates` 推导，与 `ToolDefinition.__post_init__` 同规则）；`max_parallel` 为 8。
- 未绑定的 `DefaultToolPolicy` 调用 `specs/lookup` 抛 `RuntimeError`（组合期漏绑是可观察的配置错误，不静默给空表）。
- `concurrency` 只在 `lookup` 命中后调用；被遮蔽工具走 `UNKNOWN_TOOL`，不会以 `None` 调 `concurrency`。
- 被遮蔽工具的调用沿用 `UNKNOWN_TOOL`，不新增结果词；`ToolPolicy` 不参与围栏/审批，遮蔽不是授权。
- `max_parallel <= 0` 被内核夹到 1；`> 8` 被夹到 8。
- 运行中替换不影响已开始的会话：策略冻结在 `SessionComponents`。

## 4. 与 DSH 的对应（一手，`841f76d3c51966375ebed9b25512ebce4ac02079`）

| 十项 | DSH | mini 本设计 | 结论 |
|---|---|---|---|
| 1 形状 | registry 的 `get`/`getAll` 与模型 schema 同源；`ToolStep` 每步捕获 | `ToolPolicy.specs/lookup` 同源，冻结在 `SessionComponents` | aligned |
| 2 机制 | 每步前捕获工具面；restrict 在 scope 上生效 | 会话开始时组合并绑定；轮循环每步读 `specs()` | aligned |
| 3 语义 | 被遮蔽调用 `UNKNOWN_TOOL`；`maxParallelToolCalls` 默认 10 | 同样 `UNKNOWN_TOOL`；默认上限 8（既有取舍），策略只能收窄 | simplified（默认值不同，代价：并发略低） |
| 4 不变量 | 工具失败是结果；策略不绕过管线 | B 不变：工具失败/未知都是 `tool/result`；E 不变：围栏/审批/CAS 不走策略 | aligned |
| 5 面 | 模型看 schema；日志看 call/result；宿主看 toolview | 模型看 `specs`；日志仍 `tool/call`/`tool/result`；无新事件 | aligned |
| 6 失败与降级 | unknown/throws → 结构化错误；registry 不可用 → `TOOL_REGISTRY_UNAVAILABLE` | 未绑定策略启动期即抛错；遮蔽调用 `UNKNOWN_TOOL` | simplified（无独立 registry 不可用错误词） |
| 7 组合与扩展 | scoped layers、`include`、restrict/guard/executionMode | 单 registry + 一个策略对象；无 guard/多层 | simplified（M10 D1；代价：不能按调用拒绝或合并多注册表） |
| 8 资源与约束 | parallel-safety + agent-loop 上限 | 策略 `concurrency`/`max_parallel`，内核夹到 1..8 | simplified（上限值不同，且内核兜底） |
| 9 信任与授权 | 审批与沙箱在内核，restrict 只是可见性 | 同：遮蔽不是授权；围栏/审批不变 | aligned |
| 10 回放与确定性 | 工具面进 prompt/step；日志可回放 | `session/start.tools` 与 `session/start.components` 记录；replay 只读日志 | aligned |

**拆分差异**：DSH 把工具面（registry）与并发（agent-loop 配置）分开；mini 把它们合进一个 `ToolPolicy`，以便一次替换整个工具组件。这是有意的组合简化，代价是策略接口同时承担两件事。

## 5. 风险与对策

- **伪遮蔽**：`specs` 与 `lookup` 必须同源；判据让 fixture 仍发被遮蔽工具调用，断言 `UNKNOWN_TOOL`；`turn_loop.py` diff 不得出现 fake 名称。
- **放宽 E**：策略只允许收窄；`exclusive` 取并、上限夹到 8；判据用「把 write 判 parallel、上限 99」的 fake 反向验证。
- **绑定遗漏**：未绑定默认策略直接抛错；所有入口（assembly / harness / subagent）都经 `bind_tool`。
- **默认路径漂移**：默认策略纯委托；既有工具面、并发与事件序列测试必须全绿。
- **循环导入**：组件协议类型只在 `TYPE_CHECKING` 下导入；`ToolCatalog` 放在 `tools/registry.py`，不让 `tools` 反向依赖 `components`。
- **范围蔓延**：不抽 `finalize_content`、不做 `guard`、不做多层 registry；出现这些需求就停。
