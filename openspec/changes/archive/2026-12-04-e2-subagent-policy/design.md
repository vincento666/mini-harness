# Design: E2 组件接缝 — SubagentPolicy（整体 spawn 策略）

## 1. 形状（数据与接口）

```python
# src/mini_harness/components.py
@dataclass(frozen=True)
class SubagentRequest:
    task: str
    max_steps: int | None = None
    sandbox: str | None = None          # 已校验的档位名
    preset: str | None = None           # 模型请求的 preset id（仅白名单暴露）

@dataclass(frozen=True)
class SubagentOutcome:
    status: Literal["ok", "invalid_args", "denied_by_approval", "denied_by_fence",
                    "io_failed", "depth_exceeded", "activation_limit"]
    session_id: str = ""
    final_text: str = ""
    stop_reason: str | None = None      # ok 但无最终文本时，工具文案需要它
    failure_code: str | None = None
    detail: str = ""

class SubagentPolicy(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    def allowed_presets(self) -> tuple[str, ...]: ...
    async def spawn(
        self,
        request: SubagentRequest,
        parent: "SessionEnv",
        *,
        parent_tool_call_id: str | None,
    ) -> SubagentOutcome: ...

@dataclass(frozen=True)
class NullSubagentPolicy:
    info: ComponentInfo = ComponentInfo("subagent/none", COMPONENT_VERSION, config_hash({}))

@dataclass(frozen=True)
class SessionComponents:
    provider: ComponentInfo
    approval: ComponentInfo
    tool: ToolPolicy
    context: ContextPolicy
    compaction: CompactionPolicy
    failure: FailurePolicy
    memory: MemoryStore
    skill: SkillCatalog
    subagent: SubagentPolicy
    def payload(self) -> list[dict[str, str]]: ...  # 9 条，末项 subagent
```

`SessionEnv` 只在类型标注里引用（`components.py` 已用 `TYPE_CHECKING` 隔离）；`SubagentRequest` / `SubagentOutcome` 不依赖工具层，工具负责把 args 与 outcome 翻译成既有类型。

`tools/subagent.py` 的默认实现：

```python
@dataclass(frozen=True)
class DefaultSubagentPolicy:
    default: str | None = None
    allowed: tuple[str, ...] = ()
    registries: Mapping[str, ToolRegistry] = field(default_factory=dict)
    personas: Mapping[str, str] = field(default_factory=dict)
    skill_dirs: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    max_depth: int = MAX_DEPTH
    max_active: int = MAX_ACTIVE_SUBAGENTS

    @property
    def info(self) -> ComponentInfo:
        # id: subagent/presets（有 default/allowed/registries）或 subagent/inherit
        # config_hash 覆盖 default / allowed / 每个 preset 的工具名 / persona / skill dirs
    def allowed_presets(self) -> tuple[str, ...]: ...
    async def spawn(self, request, parent, *, parent_tool_call_id) -> SubagentOutcome: ...
```

工具面只剩：

```python
async def run(args: SubagentArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None:
        return ToolResult(
            "TOOL_IO_FAILED", "当前派发上下文没有会话运行时：subagent 只能在会话里调用"
        )
    policy = session.components.subagent
    outcome = await policy.spawn(to_request(args), session,
                                 parent_tool_call_id=context.tool_call_id)
    return to_tool_result(outcome)
```

`subagent_tool_definitions(policy: SubagentPolicy | None = None)`：**只用 policy 生成 `agent_preset` 枚举**；`None` 时按空白名单（schema 不出现该字段）。`run` **不得闭包捕获该 policy**，必须在调用时从 `context.session.components.subagent` 取；否则组合期替换 fake 策略不生效，且工具会间接持有 preset 表。

## 2. 机制（谁在何时做什么）

- **组合**：`session/assembly.py::assemble` 在 `build_registry` 之前调用 `build_subagent_policy(layered.subagent, skills)`；无 `[subagent]` 时构造 `DefaultSubagentPolicy()`（`subagent/inherit`）。同一对象既用于 `build_registry(..., subagent_policy=...)` 编译工具定义，也作为 `compose_components(subagent=...)` 的输入。
- **装配期**：`config/assembly.py::build_subagent_policy` 承担现 `_presets` 的校验与编译（未知键/未知名/白名单关系/未知 preset 的错误形状与码不变）；preset 的工具表仍从内置目录组合，不导入父的局部工具限制。`build_registry(whitelist, subagent=None, skills=(), *, subagent_policy=None)` 保留原始 `subagent` 参数供既有调用点内部编译；装配路径显式传已构建的 `subagent_policy`，两条路径共用同一个 `known_tools(skills)` 构造器，错误码优先级不变。preset 的工具名校验需要「内置目录」，而目录里的 `subagent` 定义需要策略生成 `agent_preset` 枚举；沿用现 `_presets` 的**两阶段构建**：先建空 `registries` 映射，再用含 `subagent_tool_definitions(policy)` 的目录回填。`DefaultSubagentPolicy` 是 frozen dataclass，但持有的是可变映射（与现 `SubagentPresets` 相同），回填后才交给 `compose_components`。
- **运行期**：`subagent` 工具从 `context.session.components.subagent` 取策略；策略内部按当前实现判定深度、容量、解析 preset、派生 skill/scoped 与子组件、建子日志与子 `SessionEnv`、等待/取消、读最终文本，返回结构化 `SubagentOutcome`。工具不再读 `MAX_DEPTH` / `MAX_ACTIVE_SUBAGENTS`，也不再持有 `SubagentPresets`。
- **结果**：工具把 `SubagentOutcome.status` 映射到既有结果词并产生与今天一致的文案；策略不能新增结果词。

| `status` | 结果词 | 文案来源 |
|---|---|---|
| `ok` | `OK` | `final_text`；为空时「子会话 {session_id} 结束（{stop_reason}），没有最终文本」 |
| `invalid_args` | `TOOL_ARGS_INVALID` | `detail`（沙箱宽于父、未知 preset） |
| `denied_by_approval` | `DENIED_BY_APPROVAL` | `detail` + 可选的子最后文本 |
| `denied_by_fence` | `DENIED_BY_FENCE` | `detail` + 可选的子最后文本 |
| `io_failed` | `TOOL_IO_FAILED` | `detail` |
| `depth_exceeded` | `DEPTH_EXCEEDED` | `detail` |
| `activation_limit` | `ACTIVATION_LIMIT_REACHED` | `detail` |
- **日志**：子日志仍由策略经 `EventLog.start` 创建（不变量 A）；父日志仍只有一对 `tool/call` + `tool/result`；子 `session/start` 仍带 `entry=subagent` / `parent_session_id` / `depth` / `preset` / `preset_persona`。
- **宿主**：`delegation.on_child_finished` 的登记仍由策略在收尾时调用；`DelegationState` 仍是会话状态，由策略读写 `active`。
- **记录**：`session/start.payload.components` 变 9 条；默认装配（无 `[subagent]`）末项为 `subagent/inherit`，配置了 preset 时为 `subagent/presets`，`DEFAULT_COMPONENTS` 为 `subagent/none`。

## 3. 语义（默认值、边界、错误）

- 默认 `max_depth=1`、`max_active=8`；超限仍是 `DEPTH_EXCEEDED` / `ACTIVATION_LIMIT_REACHED` 结果词，不抛异常打断父步。
- preset 解析顺序不变：模型请求（仅白名单暴露时）→ 配置默认 → 继承父组合。未知/已移除 preset 返回 `invalid_args` → `TOOL_ARGS_INVALID`，不建子会话。
- `sandbox` 参数仍只能收窄；请求宽于父时返回 `invalid_args` → `TOOL_ARGS_INVALID`，不建子会话；判定留在策略内，保持生命周期所有权完整。
- `ok` 但子会话没有最终文本时，策略带 `stop_reason` 返回，工具文案仍为「子会话 {id} 结束（{stop_reason}），没有最终文本」。
- persona 与技能层行为不变：persona 进 `session/start.payload.preset_persona` 与受保护头部；技能层由 `components.skill.scoped` 派生，父子快照同源。
- 子审批门仍固定 `UNAVAILABLE`；子会话仍继承父 `components`（含 `subagent`），深度检查阻断递归。
- 无会话运行时的直接派发由工具在任何策略调用之前判掉，返回 `TOOL_IO_FAILED`（不是 `AttributeError`）。
- `NullSubagentPolicy.spawn` 返回 `io_failed`「未装配子代理策略」；只用于裸测试组合，生产装配不会走到。
- `info` 的 config hash 只覆盖部署事实（default/allowed/preset 工具名/persona/skill dirs），不含子会话运行期状态，也不含 `max_depth` / `max_active`（当前不是配置键）；同一版本同一配置的 hash 稳定。若将来限额可配，再把它们纳入 hash。
- 不新增事件类型、结果词或停止理由；组合冻结在会话开始，运行中替换组件不影响已开始的会话。

## 4. 与 DSH 的对应

| DSH | mini 本 change |
|---|---|
| 工具面 `dsh-tool-subagent` | `subagent` 工具：schema + 结果词映射，不拥有生命周期 |
| 服务 `dsh-subagent` | `SubagentPolicy.spawn`：容量、深度、结算、清理 |
| 后端 `dsh-subagent-spawn-in-process` | 同一 `spawn` 内的子会话与子日志创建（进程内） |

DSH 把服务与后端分开（**推断**：仓库内引用没有直接说明分层理由，也没有 DSH 源码检出），通常对应外部后端（ACP / Codex）与冷恢复；mini 只有进程内 spawn，**故意合成一个组件**（结构 simplified，出现第二种后端时再拆）。**不复刻** DSH 的异步完成通知与 `delivery: caller`：mini 仍是同步等待、结果作为 `tool/result` 返回，信息边界相同。DSH 服务是否「不拥有 runtime」在仓库引用里没有一手赋值点，属**推断/未核到**；本 change 只保证 mini 侧 `run_session_env` / `EventLog` 不因抽离而改动。独立复核子代理应确认本条没有被写成「DSH 复刻」。

## 5. 风险与对策

- **默认路径漂移**：`DefaultSubagentPolicy.spawn` 是 `_run_subagent` 的逐点迁移；既有 subagent 测试全绿是硬判据（含沙箱放宽/未知 preset 的 `TOOL_ARGS_INVALID`、无最终文本的停止原因、`session is None` 的 `TOOL_IO_FAILED`）。
- **伪完成**：只改 `payload()` 不算完成；判据要求 fake 策略改变限额/preset/派发结果，且工具与 `turn_loop.py` 不含 fake 名称。
- **工具闭包捕获策略**：`subagent_tool_definitions(policy)` 只用 policy 生成 schema；`run` 必须从会话组件取策略。补一条「registry 用默认策略构建、组合期换 fake，仍观察到 fake 结果」的判据。
- **循环导入**：`components.py` 不导入 `tools/*`；`DefaultSubagentPolicy` 在 `tools/subagent.py` 实现（已导入 `run_session_env` 等）；`SessionEnv` 仅类型标注。
- **默认组件不可用**：`DEFAULT_COMPONENTS.subagent = NullSubagentPolicy()`；测试工具用统一 helper 注入 `DefaultSubagentPolicy()`，preset/额度用例显式传入自己的策略。
- **范围蔓延**：不新增配置键、不拆后端、不改结果词；出现这些需求就停。
