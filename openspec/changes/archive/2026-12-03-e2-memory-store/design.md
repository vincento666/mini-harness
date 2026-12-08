# Design: E2 组件接缝 — MemoryStore

## 1. 形状（数据与接口）

```python
# src/mini_harness/components.py
class MemoryStore(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    def load(self, scope: str) -> MemoryDocument | None: ...
    def read(self, scope: str) -> str | None: ...
    def write(self, scope: str, content: str, *, enforce_budget: bool = True) -> None: ...
    def display(self, scope: str) -> str: ...

@dataclass(frozen=True)
class NullMemoryStore:
    """空记忆：没有任何 scope 可读，写入按缺失后端失败（TOOL_IO_FAILED）。"""
    info: ComponentInfo = ComponentInfo("memory/none", COMPONENT_VERSION, config_hash({}))

@dataclass(frozen=True)
class SessionComponents:
    provider: ComponentInfo
    approval: ComponentInfo
    tool: ToolPolicy
    context: ContextPolicy
    compaction: CompactionPolicy
    failure: FailurePolicy
    memory: MemoryStore
    def payload(self) -> list[dict[str, str]]: ...  # provider/approval/tool/context/compaction/failure/memory
```

`MemoryDocument` 留在 `memory.py`；`components.py` 只在 `TYPE_CHECKING` 下导入它，避免运行期循环导入。`FileMemoryStore` 在 `memory.py` 实现 `info`：

```python
class FileMemoryStore:
    @property
    def info(self) -> ComponentInfo:
        return ComponentInfo(
            "memory/file", COMPONENT_VERSION,
            config_hash({"project_limit": PROJECT_CHAR_LIMIT, "user_limit": USER_CHAR_LIMIT}),
        )
```

`components.py` 把现有私有 `_config_hash` 提为 `config_hash`（同文件六处调用同步改名），供 `memory.py` 复用；不新增其它 API。

## 2. 机制（谁在何时做什么）

- **组合**：`session/assembly.py::assemble` 在 `compose_components(settings, registry=..., memory=default_memory_store(...))` 处构造唯一一份 store；`run` / `chat` / `serve` / `host` 四个入口都从 `Prepared.components.memory` 取用。
- **默认组合**：`DEFAULT_COMPONENTS.memory = NullMemoryStore()`（测试与未配置记忆的宿主）。`compose_components` 的 `memory` 参数为空时也落到 `NullMemoryStore`，生产调用点显式传 `FileMemoryStore`。
- **注入**：`_maybe_emit_memory` 从 `env.components.memory` 读 store；`MemoryState` 仍挂在 `SessionEnv`（会话观察状态，不是组件）。`_adopt_memory`、`render_memory`、payload 与折叠都不动。
- **工具**：`tools/memory.py` 的 `read` / `write` / `display` 全走 `context.session.components.memory`；`session is None` 仍返回 `TOOL_IO_FAILED`，`None` store 分支删除（组件非可选）。
- **子会话**：`child_components` 由父 `components` 派生（含 memory），`SessionEnv(memory=...)` 删除后自然继承同一 store。
- **记录**：`session/start.payload.components` 变 7 条，最后一条是 `memory/file`（默认装配）或 `memory/none`（`DEFAULT_COMPONENTS`）。

## 3. 语义（默认值、边界、错误）

- `FileMemoryStore` 行为逐点不变：`load` 不存在返回 `None`、超上限截断并置 `truncated`；`read` 原文；`write` 超预算抛 `MemoryTooLarge`（`enforce_budget=False` 时跳过）；`display` 返回固定展示名。
- `NullMemoryStore`：`load` / `read` 恒为 `None`，`display` 返回 scope 名（`project` / `user`），`write` 抛 `OSError`，由 `memory` 工具映射成 `TOOL_IO_FAILED`——与改动前「`SessionEnv.memory is None` 时的结果」一致。它不保存任何正文，避免模块级默认实例在测试间串数据；生产装配永远注入 `FileMemoryStore`。
- `SessionComponents` 冻结在会话开始；运行中替换组件不影响已开始的会话。
- 不新增结果词、事件类型或停止理由；`memory/loaded` 的唯一注入点仍是 `_maybe_emit_memory`。
- 不改 A–F 不变量：日志唯一真源、工具失败是结果、显式回合循环、窗口预算、围栏/CAS、可观测性都保持。

## 4. 与 DSH 的对应

DSH 没有 `memory` 服务键；本 change 是 mini/OpenClaw 方向的扩展（`docs/reference/e2-component-seams.md` §3.5、`docs/reference/memory.md` §6）。因此**不做 DSH 十项对齐**；本 change 只借 E2 的组合根语言。独立复核子代理应确认 proposal 没有把这条写成 DSH 复刻。

## 5. 风险与对策

- **循环导入**：`MemoryStore` 协议放 `components.py`，`MemoryDocument` 只在 `TYPE_CHECKING` 下导入；`memory.py` 运行期依赖 `components.py` 单向。
- **默认路径漂移**：`FileMemoryStore` 与 `_maybe_emit_memory` 的行为不变；既有 memory / memory-tool / vocabulary 测试全绿，只改注入路径。
- **清单假通过**：只改 `payload()` 不算完成；判据要求 fake store 的正文出现在 `memory/loaded`、写入落到 fake 的字典，且 `turn_loop.py` diff 不含 fake 名称。
- **入口漏配**：删掉三处 `default_memory_store` 后，生产装配只剩 `assemble` 一处构造；判据覆盖 `run`/`host` 默认清单为 `memory/file`。
- **范围蔓延**：不把渲染/预算变成组件方法、不加 `search`；出现这些需求就停。
