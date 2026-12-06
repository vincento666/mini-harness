# E2 下一件：`SubagentPolicy`（B：整体 spawn 策略）— 本轮只做 propose 文档

## Context

E2 已完成 `component-seams` / `tool-policy` / `memory-store` / `skill-catalog`。`e2-component-seams.md` 对 `SubagentPolicy` 的原始定义是「**spawn、深度、并发上限、父子日志**」。现实现把这些全部硬编码在 `tools/subagent.py::_run_subagent`（深/容量常量来自 `session/delegation.py`，preset 由工具闭包持有），换一种 spawn 策略必须改工具代码——接缝没有形成。

**人裁（2026-12-04）**：本轮只产出 OpenSpec change 文档与独立对齐复核，不写实现；抽离程度选 **B（整体 spawn 策略）**，而不是只抽部署事实。

## 设计口径（写入 proposal/design，不实现）

### 1. 分层：什么是内核，什么是子代理模块

**留在内核/主干（不抽、不可替换）**
- `run_session_env`：执行一个会话；策略只是它的调用方。
- `EventLog` 追加、`session/start`、`tool/call` / `tool/result` 配对规则（不变量 A）。
- 轮循环、工具管线、取消原语、结果词表（不变量 B/C）。
- `SessionEnv` / `SessionComponents` 的组合点。

**抽进 `SubagentPolicy`（B 的范围）**
- spawn 决策与全流程：深度/容量判定、preset 解析（请求 → 默认 → 继承父）、persona、技能层 `scoped`、子 `SessionEnv` / 子日志创建、`asyncio.shield` 等待与取消桥、最终文本读取、子会话收尾与宿主登记。
- 部署事实：`max_depth` / `max_active`、preset 工具表、白名单、persona、skill dirs。
- 父子日志的**创建方式**（仍必须经 `EventLog`，不变量 A 不变）。

**留在工具面**
- 参数 schema（`task` / `max_steps` / `sandbox` / 白名单 `agent_preset`）。
- 结构化结果 → 现有结果词（`OK` / `DEPTH_EXCEEDED` / `ACTIVATION_LIMIT_REACHED` / `DENIED_BY_*` / `TOOL_IO_FAILED`）的映射与文案。

### 2. 协议形状（`components.py`）

```python
@dataclass(frozen=True)
class SubagentRequest:
    task: str
    max_steps: int | None = None
    sandbox: str | None = None          # 已校验的档位名
    preset: str | None = None           # 模型请求的 preset id

@dataclass(frozen=True)
class SubagentOutcome:
    status: Literal["ok", "denied_by_approval", "denied_by_fence",
                    "io_failed", "depth_exceeded", "activation_limit"]
    session_id: str = ""
    final_text: str = ""
    failure_code: str | None = None
    detail: str = ""

class SubagentPolicy(Protocol):
    @property
    def info(self) -> ComponentInfo: ...
    def allowed_presets(self) -> tuple[str, ...]: ...
    async def spawn(
        self,
        request: SubagentRequest,
        parent: SessionEnv,
        *,
        parent_tool_call_id: str | None,
    ) -> SubagentOutcome: ...
```

- `SessionComponents` 增至 **9 条**（末项 `subagent/...`）；`compose_components(..., subagent=None)`。
- `NullSubagentPolicy`（`subagent/none`）：`allowed_presets()` 为空；`spawn` 返回 `io_failed`「未装配子代理策略」。只用于 `DEFAULT_COMPONENTS` 与裸测试；生产装配总是注入默认实现。
- 默认生产实现 `DefaultSubagentPolicy`（`tools/subagent.py`）：持有 `default` / `allowed` / 编译好的 registries / persona / skill dirs 与 `max_depth` / `max_active`；`info` 为 `subagent/presets`（有配置）或 `subagent/inherit`（无配置）；`spawn` 即现 `_run_subagent` 全流程的迁移。
- 深度/容量仍在**策略实现**里判，结果词仍由工具映射；替换策略可以改变限额或拒绝派发，但改不了结果词表。

### 3. DSH 边界对齐（写进 proposal / design）

- DSH 三层：工具面 `dsh-tool-subagent`（schema、启动、返回名字）→ 服务 `dsh-subagent`（容量、深度、结算、清理）→ 后端 `dsh-subagent-spawn-in-process`（创建子 Agent）。
- **B = 服务 + 进程内后端合成一个组件**。mini 只有进程内 spawn（fork deferred、无冷恢复、无外部后端），拆成 policy + runner 两层（C）是在为不存在的变体建模；等出现外部后端或异步完成通知再拆。
- 内核侧对齐：DSH 服务也不拥有 runtime；mini 的 `run_session_env` / `EventLog` / 工具管线保留。工具面仍只做 schema 与结果词，不拥有生命周期。
- `simplified` 项沿用 M12 已记账：同步等待而非完成通知、深度 1、每父 8、子门 `UNAVAILABLE`。

### 4. 装配与测试迁移（design 里写清，不实现）

- `config/assembly.py`：`_presets` 改为构造 `DefaultSubagentPolicy`；对外 `build_subagent_policy(raw, skills)`；`build_registry(..., *, subagent_policy=None)` 保持既有调用点返回 `ToolRegistry`。
- `session/assembly.py`：无论有没有 `[subagent]` 都构造默认策略（无配置 = `subagent/inherit`），同一对象供 `build_registry` 与 `compose_components(subagent=...)`。
- `tools/subagent.py`：`_run_subagent` / `_child_settings` / `_chosen_preset` / `_final_text` / `_child_result` 的逻辑移入 `DefaultSubagentPolicy` 的私有方法；工具 `run` 只做 `SubagentArgs → SubagentRequest`、取 `context.session.components.subagent`、调用 `spawn`、映射 `SubagentOutcome → ToolResult`。
- 测试：`tool_harness.build_session_env` 默认注入 `DefaultSubagentPolicy()`；preset 用例显式传 `components=replace(DEFAULT_COMPONENTS, subagent=<policy>)`；`test_vocabulary_reachability` 的委派额度用例同样注入。
- `DEFAULT_COMPONENTS.subagent = NullSubagentPolicy()`；payload 期望改 9 条。

### 5. 本轮不做什么

- 不实现、不跑门禁、不做真实端点/UAT/变异/归档（人审后另起 apply）。
- 不新增配置键；不改 `[subagent]` TOML 形状、默认值（1 / 8）、preset 解析顺序、配置错误码。
- 不做 DSH 异步完成通知、fork、agent 命名、工具级 `maxDepth`、父代答审批、外部后端、冷恢复。
- 不抽 `DelegationState`（活跃计数是会话状态，不是策略）；不改事件词表、日志 schema、结果词表。
- 无新 ADR：会话级组合由 ADR-0051 覆盖；本件不引入新的难回退取舍。

## 交付物（本轮唯一产出）

在分支 `change/e2-subagent-policy` 上创建 `openspec/changes/e2-subagent-policy/`：

1. `proposal.md`（≤600 词）：Why / 一手 DSH 调研（`packages/subagent/subagent`、`subagent-spawn-in-process`、`tool-subagent` README @ `fcc0ad46`）/ What Changes / Impact / Non-goals / 人裁决六问。
2. `design.md`：分层边界、协议形状、`spawn` 迁移清单、装配与测试迁移、语义（默认值/边界/错误）、与 DSH 对应、风险。
3. `specs/session/spec.md` delta：组件清单改 9 条；新增「替换 SubagentPolicy 改变 spawn 行为」场景（fake 拒绝派发 / 改上限 / 改 preset）。
4. `specs/subagent-delegation/spec.md` delta：spawn、深度、容量、preset、persona、技能层、子日志创建的事实源改为 `SessionComponents.subagent`；默认行为、结果词、不变量不变。
5. `tasks.md`：3 个实现切片（组件契约 → 默认策略迁移与装配 → 测试迁移/文档）+ 尾部固定四项收尾，本轮不勾选。
6. `verification-contract.md`：可观察行为、seam 映射、坏法清单（变异种子）、不验什么。
7. `docs/verification/e2-subagent-policy-uat.md` 场次骨架。

随后由独立子代理按 `docs/process/devops-loop.md` §0.4 做对齐复核，产出 `docs/verification/e2-subagent-policy-dsh-review.md`（aligned / simplified / deferred，两轮封顶），修正文档后停下。

## 验证方式

- `openspec validate e2-subagent-policy --strict` 全绿。
- 独立复核逐条核对 proposal/design/spec/tasks ↔ 一手资料；`simplified` / `deferred` 各有代价或触发条件。
- 本轮不触碰 `src/` 与 `tests/`；`git status` 只应有 change 目录与 verification 骨架的新增。

## 停止点

写完文档 + 独立复核后停下，把 proposal / design / spec delta / tasks 呈给人审；批准后才进入 apply（TDD 红→绿，另行规划）。
