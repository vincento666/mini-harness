# Design: host-tool-gating

## 1. 形状（数据与接口）

```python
# tools/registry.py（放这里避免 registry ← turn_loop 的循环导入）
Capability = Literal["present", "ask_user"]
CAPABILITY_PRESENT: Capability = "present"
CAPABILITY_ASK_USER: Capability = "ask_user"

@dataclass(frozen=True)
class ToolDefinition:
    ...
    capability: Capability | None = None   # None = 任何宿主都能用

class ToolRegistry:
    def filtered(self, capabilities: frozenset[str]) -> ToolRegistry:
        """只保留 capability 为空或已声明的定义；顺序不变。"""

# loop/turn_loop.py（SessionEntry 的原处）
def capabilities_for_entry(entry: SessionEntry) -> frozenset[Capability]:
    """chat 与 host 有壳/有人在；run / serve / subagent 没有。"""

# tools/assistant.py
def assistant_tool_definitions(
    capabilities: frozenset[str] | None = None,
) -> list[ToolDefinition]:
    """None = 不裁剪（直接调用方与旧测试）；给集合就只返回已声明能力的工具。"""

# config/assembly.py
def build_registry(
    whitelist, subagent=None, skills=(), *,
    capabilities: frozenset[str] | None = None,
) -> ToolRegistry | ConfigFailure: ...

# components.py
class ToolPolicy(Protocol):
    ...
    def filtered(self, capabilities: frozenset[str]) -> ToolPolicy: ...
# DefaultToolPolicy.filtered 返回 replace(self, registry=registry.filtered(capabilities))

# loop/settings.py
@dataclass(frozen=True)
class SessionSettings:
    ...
    capabilities: frozenset[str] = frozenset()

# session/assembly.py
def assemble(request, environ, *, entry: SessionEntry = ENTRY_RUN, ...) -> Prepared | Failure: ...
```

`session/start.payload` 新增 `"capabilities": ["ask_user", "present"]`（排序后；空集合写 `[]`）。

## 2. 机制（谁在何时做什么）

1. 入口调用 `assemble(..., entry=...)`，三个装配调用点必须显式传：
   `cli/main.py::_prepare_or_fail` 由 `_run` / `_serve` / `_chat` 各传 `ENTRY_RUN` /
   `ENTRY_SERVE` / `ENTRY_CHAT`；`session/host.py::create_session` 传 `ENTRY_HOST`。
   `assemble` 的默认值只是给测试与直接调用方，生产路径 MUST NOT 依赖默认值。
2. `assemble` 用 `capabilities_for_entry(entry)` 得到本次能力集合，写进 `SessionSettings`。
3. 同一个集合传给 `build_registry`；`_catalog` / `_presets` 用它筛 `assistant_tool_definitions`。
   预设工具表是给**子会话**编译的，一律用空集合裁剪——父是 host 也不把 `present` 继承给子代理。
4. `start_session` 把 `settings.capabilities` 写进 `session/start.payload.capabilities`，
   与 `tools` 同批落盘；回放只读日志，不重新问当前宿主。
5. **没有 preset 的子代理**继承父的 `ToolPolicy`（`tools/subagent.py` 的 `replace(...)` 路径），
   必须显式 `parent.components.tool.filtered(frozenset())`；否则父是 host 时子会话仍会看见
   `present` / `ask_user`。有 preset 时用已裁过的 preset registry。
6. 子会话在 `_child_settings` 里显式 `capabilities=frozenset()`，不继承父的壳能力。

## 3. 语义（默认值、边界、错误）

| 情形 | 行为 |
|---|---|
| `assemble` 不传 `entry` | 默认 `ENTRY_RUN`（headless 面），不是「全开」 |
| `build_registry` 不传 `capabilities` | `None` = 不裁剪，只给直接调用方与旧测试；生产装配永远显式传 |
| 白名单写了 `present` 但入口没有该能力 | 名字仍按全量目录校验；最终表里被裁剪，不报配置错误 |
| 模型调用被裁掉的工具 | `UNKNOWN_TOOL`（既有词），不新增 `TOOL_UNAVAILABLE` |
| `chat` | `present` + `ask_user` 都保留（tty 上有真实问人与产物展示） |
| `host` | 两者都保留；SSE 消费 `present/artifact`，HTTP 回程消费 `question/answered` |
| `run` / `serve` / `subagent` | 两者都不注册，模型看不见 |
| 审批 | 完全不动：仍走 `approval` 轴；非 tty 的 `ask` 返回 `UNAVAILABLE` → `DENIED_BY_APPROVAL` |
| 工具 schema | 继续全量发送；延迟加载 `deferred`，另立 change 才做 |
| `--resume` | 工具面由**当前入口**重新决定；日志里的旧 `capabilities` 只用于审计，不拿来覆盖本次装配 |
| `chat` 装配 | MUST 显式传 `ENTRY_CHAT`；漏传会按默认 `ENTRY_RUN` 静默丢工具，属实现错误 |

## 4. 人裁记录（2026-12-08）

1. 能力来源：**entry**（对齐 DSH 的 web/headless 模板差异），不新增 flag / 配置键。
2. 缺失工具表现：**省略 + `UNKNOWN_TOOL`**。
3. schema 延迟加载：**本 change 不做**，标 `deferred`；DSH 的 `toolUpdate` 只是 prefix cache 路由。
4. `present`：**仅 host 与 chat 保留**；run / serve / subagent 移除。`ask_user` 同口径。
5. 审批默认值不变：无人值守要写操作用 `--yes` / `approval: "auto"`，不默认批准。

## 5. 不验什么

- 不验 provider 原生 deferred tools / prefix cache 命中率。
- 不验 host 的鉴权、限流与传输（属 `host-single-user-remote`）。
- 不验审批语义与默认值（本 change 零改动）。
- 不验工具执行逻辑本身（只验「注册不注册、声明不声明」）。

## 6. 坏法清单（做完但不对）

1. 只在 `build_registry` 裁了主会话，**没有**裁 preset registry 与无 preset 继承路径：
   host 派出的子代理仍看见 `present` / `ask_user`。
2. `session/start.payload.tools` 仍从全量目录生成，或 `capabilities` 与 `specs()` 不同源：
   日志审计面与模型实际工具面不一致。
3. `chat` 的装配漏传 `entry`，按默认 `ENTRY_RUN` 起会话：工具静默消失，测试只覆盖 run 时发现不了。
4. 把审批也一起「按能力」关掉：非 tty 的写操作变成默认放行或直接崩溃，而不是
   `DENIED_BY_APPROVAL`。
5. `build_registry` 把白名单里的 `present` 当成配置错误：同一份配置无法跨入口使用。

## 7. 已知会变红的现有断言（按新契约更新，不是放宽）

- `tests/test_session_assembly.py` 里断言 `run` 的 `session/start.payload.tools` 含
  `present` / `ask_user` 的那处。
- `tests/test_cli_run.py` 的同口径黑盒断言。
- `tests/test_cli_config.py` 的两处内置工具名清单（`run` 入口）。
- `tests/test_tool_registry.py` 的 `_BUILTIN_TOOLS`：`build_registry(None)` 保持「不裁剪」，
  因此这处**不应**变红；若变红说明默认值实现错了。
