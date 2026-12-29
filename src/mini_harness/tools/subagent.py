"""`subagent` 工具：spawn 一个独立子会话，父日志只留一对 tool 记录（M12 design D1-D6）。

工具面只负责参数与结果词；spawn 生命周期（深度、容量、preset、persona、技能层、
子会话与子日志、等待与取消）由 `SessionComponents.subagent` 的策略拥有。
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path as FilePath
from typing import Any, Literal, Protocol

from pydantic import ConfigDict, Field, create_model, field_validator

from mini_harness.components import (
    COMPONENT_VERSION,
    ComponentInfo,
    SubagentOutcome,
    SubagentPolicy,
    SubagentRequest,
    SubagentStatus,
    bind_tool,
    config_hash,
    subagent_status_of,
    with_approval,
    with_team,
)
from mini_harness.events import EventLog, LogReadFailure, LogWriteFailure, read_events
from mini_harness.loop.settings import SandboxLevel, SessionSettings
from mini_harness.loop.turn_loop import (
    ENTRY_SUBAGENT,
    NETWORK_FAILURE_CODES,
    STOP_ABORTED,
    STOP_FENCE_DENIED,
    STOP_NETWORK_ERROR,
    STOP_PROVIDER_ERROR,
    STOP_REASONS,
    STOP_TEAM_BUDGET_EXCEEDED,
    RunOutcome,
    SessionEnv,
    run_session_env,
)
from mini_harness.memory import MemoryState
from mini_harness.provider import rebind_model
from mini_harness.session.delegation import MAX_DEPTH, MAX_MEMBERS, DelegationState
from mini_harness.skills import Skill
from mini_harness.tools.fences import UNAVAILABLE_APPROVAL_GATE, ApprovalDecision, DispatchContext
from mini_harness.tools.registry import (
    CAPABILITY_TEAM,
    ToolArgs,
    ToolDefinition,
    ToolOutcome,
    ToolRegistry,
    ToolResult,
)

# 档位的宽窄顺序：子会话只能比父会话更窄，不能更宽（ADR-0036）。
_SANDBOX_WIDTH: dict[str, int] = {"read-only": 0, "workspace-write": 1, "danger-full-access": 2}

# `SubagentOutcome.status` → 既有结果词；策略不能新增结果词（不变量 B）。
_RESULT_WORDS: dict[SubagentStatus, ToolOutcome] = {
    "ok": "OK",
    "invalid_args": "TOOL_ARGS_INVALID",
    "denied_by_approval": "DENIED_BY_APPROVAL",
    "denied_by_fence": "DENIED_BY_FENCE",
    "io_failed": "TOOL_IO_FAILED",
    "depth_exceeded": "DEPTH_EXCEEDED",
    "activation_limit": "ACTIVATION_LIMIT_REACHED",
    # C-10：同 roster 重名是结果词，不是异常；子会话在起跑前就被回滚。
    "name_taken": "TEAM_NAME_TAKEN",
}


class MemberApprovalSink(Protocol):
    """宿主给成员审批门的一块登记面：一条在等应答的 `tool_call_id` → 一个 future。

    `ChildEntry` 结构上就是它；门只认这三项，不认宿主类型，免得 `tools` 反向依赖
    `session.host`（那会绕成 import 环）。
    """

    approvals: dict[str, asyncio.Future[bool | None]]
    stopping: bool


class MemberApprovalGate:
    """成员会话的 approval 门（S3-A）：登记到宿主为该成员建的那块面上，等 HTTP 回程。

    与根会话的 `HostApprovalGate` 同一条纪律：没有应答就只等超时，超时塌成 `UNAVAILABLE`，
    绝不默认批准。区别只有登记面——成员的 future 挂在它的成员条目上，应答端点按成员 id 查。
    门在派发时构造、登记时绑面；没有宿主可问时返回 `UNAVAILABLE`，与改动前等价。
    """

    def __init__(self) -> None:
        self._sink: MemberApprovalSink | None = None
        self._timeout: float | None = None

    def bind(self, sink: MemberApprovalSink, *, timeout: float | None) -> None:
        """宿主登记成员时把登记面与超时交进来；超时 `None` 是「无限等」。"""
        self._sink = sink
        self._timeout = timeout

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        sink = self._sink
        if sink is None:
            return "UNAVAILABLE"
        # 同一会话同一时刻只可能有一个待审批项：撞上重复登记说明调用方坏了，
        # 门只能回 UNAVAILABLE，不能覆盖掉正在等的那个 future（与根会话同一条）。
        if tool_call_id in sink.approvals:
            return "UNAVAILABLE"
        loop = asyncio.get_running_loop()
        answer: asyncio.Future[bool | None] = loop.create_future()
        sink.approvals[tool_call_id] = answer
        try:
            async with asyncio.timeout(self._timeout):
                approved = await answer
        except TimeoutError:
            return "UNAVAILABLE"
        finally:
            sink.approvals.pop(tool_call_id, None)
        if approved is None or sink.stopping:
            return "UNAVAILABLE"
        return "APPROVED" if approved else "DENIED"


@dataclass(frozen=True)
class TeamPresetEntry:
    """一条成员 preset 的编译结果：派生时整体取自一次快照，派生后不再回读。"""

    tools: tuple[str, ...]
    persona: str | None
    skill_dirs: tuple[str, ...]
    # 静态模型绑定（D4）：缺省 = 继承父端点模型；preset 表即白名单。
    model: str | None
    registry: ToolRegistry

    def facts(self) -> dict[str, Any]:
        """进内容哈希的部署事实：只列会被派生消费的字段。"""
        return {
            "tools": list(self.tools),
            "persona": self.persona,
            "skills": list(self.skill_dirs),
            # 模型绑定是组合事实：只改它也要换 revision / config_hash。
            "model": self.model,
        }


@dataclass(frozen=True)
class TeamPresetTable:
    """整张 `[team.presets.*]` 的编译结果（O1 的规范源）。

    `revision` 是这张表的规范内容哈希；已派生成员只持有派生时的事实与 revision，
    不持有这张对象。
    """

    revision: str
    entries: Mapping[str, TeamPresetEntry]

    def ids(self) -> tuple[str, ...]:
        return tuple(sorted(self.entries))

    def facts(self) -> dict[str, Any]:
        return {preset_id: entry.facts() for preset_id, entry in sorted(self.entries.items())}


class TeamPresetSource(Protocol):
    """成员派生消费的 Team 预设表来源：一个 Lead 会话一份，派生门懒检查。

    `snapshot()` 同步返回当前表；实现负责在内部完成「读字节 → 纯字节哈希 → 整表校验 →
    一次引用交换」，失败时保持旧表。授权集合 `allowed` 是装配期事实，不随重载变化。
    """

    @property
    def allowed(self) -> tuple[str, ...]: ...

    @property
    def revision(self) -> str: ...

    def facts(self) -> dict[str, Any]: ...

    def snapshot(self) -> TeamPresetTable: ...


@dataclass(frozen=True)
class DefaultSubagentPolicy:
    """部署定义的子会话 preset 与 spawn 生命周期。

    `registries` 里存的是**已编译好的**子工具表（从内置目录按 preset 的名字组合），
    spawn 时只按 id 取用；这是「组合」，不是授权。它持有可变映射：装配期先建空表，
    再用含 `subagent` 定义的目录回填，递归 preset 因此也能建出。
    """

    default: str | None = None
    allowed: tuple[str, ...] = ()
    registries: Mapping[str, ToolRegistry] = field(default_factory=dict)
    personas: Mapping[str, str] = field(default_factory=dict)
    skill_dirs: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # 成员派生消费的 Team 表（O1）；普通 `subagent` 不读它，没有该表时是 `None`。
    team_presets: TeamPresetSource | None = None
    # 派生快照的清单覆盖：子会话的 `subagent` 组件信息固定成这次派生的 revision。
    snapshot_info: ComponentInfo | None = None
    max_depth: int = MAX_DEPTH
    # 委派与成员共用同一份额度（C-10）：默认值直接取 `MAX_MEMBERS`，不再另抄一个字面量。
    max_active: int = MAX_MEMBERS

    @property
    def info(self) -> ComponentInfo:
        if self.snapshot_info is not None:
            return self.snapshot_info
        if self.default is not None or self.allowed or self.registries or self.team_presets:
            return ComponentInfo(
                "subagent/presets", COMPONENT_VERSION, config_hash(self._deploy_facts())
            )
        return ComponentInfo("subagent/inherit", COMPONENT_VERSION, config_hash({}))

    def allowed_presets(self) -> tuple[str, ...]:
        return self.allowed

    def _deploy_facts(self) -> dict[str, Any]:
        """只覆盖部署事实：默认档、白名单、每档工具名、persona、技能目录、Team 表。"""
        facts: dict[str, Any] = {
            "default": self.default,
            "allowed": list(self.allowed),
            "presets": {
                preset_id: {
                    "tools": [definition.name for definition in registry.definitions()],
                    "persona": self.personas.get(preset_id, ""),
                    "skills": list(self.skill_dirs.get(preset_id, ())),
                }
                for preset_id, registry in sorted(self.registries.items())
            },
        }
        if self.team_presets is not None:
            facts["team_presets"] = self.team_presets.facts()
        return facts

    def _skill_directories(self, preset: str | None, workspace: FilePath) -> list[FilePath]:
        if preset is None:
            return []
        return [
            FilePath(directory) if FilePath(directory).is_absolute() else workspace / directory
            for directory in self.skill_dirs.get(preset, ())
        ]

    def _child_settings(
        self,
        parent: SessionSettings,
        request: SubagentRequest,
        *,
        depth: int,
        parent_session_id: str,
        parent_tool_call_id: str | None,
        preset: str | None,
        persona: str | None,
        model: str | None,
        skills: tuple[Skill, ...],
        skills_complete: bool,
    ) -> SessionSettings | SubagentOutcome:
        """子会话继承档位/边界/provider，审批面按「是不是成员」分两条（design D4 → S3-A）。

        档位（`auto` 钉定）是档位的一部分，随会话继承；一次性的「放行」不继承。
        普通子会话问人只会得到不可用：没有宿主替它登记应答面（design D4 仍成立）。
        **成员是例外**（S3-A）：它在宿主里有登记条目，审批门因此换成可被 HTTP 应答的那个，
        门本身在 `_prepare` 里建，登记面由宿主在登记时绑上。
        `sandbox` 参数只能把档位收窄：放宽容许子会话绕过服务器级的许可（ADR-0036）。
        `model` 来自派生快照的 preset 绑定：只替换 `endpoint.model`，另两条端点事实随父。
        """
        sandbox: SandboxLevel = parent.sandbox
        if request.sandbox is not None:
            if _SANDBOX_WIDTH[request.sandbox] > _SANDBOX_WIDTH[parent.sandbox]:
                return SubagentOutcome(
                    status="invalid_args",
                    detail=(
                        f"子会话的档位不能比父会话宽：父是 {parent.sandbox}，请求 {request.sandbox}"
                    ),
                )
            sandbox = request.sandbox  # type: ignore[assignment]
        # 装配期已拒掉「mock + model」，所以有绑定就必然有父端点——这一条是断言，
        # 不是第二条运行期分支。
        endpoint = parent.endpoint
        if model is not None:
            assert parent.endpoint is not None
            endpoint = replace(parent.endpoint, model=model)
        return replace(
            parent,
            max_steps=parent.max_steps if request.max_steps is None else request.max_steps,
            sandbox=sandbox,
            endpoint=endpoint,
            depth=depth,
            parent_session_id=parent_session_id,
            parent_tool_call_id=parent_tool_call_id,
            subagent_preset=preset,
            preset_persona=persona,
            skills=skills,
            skills_complete=skills_complete,
            capabilities=frozenset(),
            # 成员身份只取委派入参这一个来源（C-10）：普通 subagent 恒为 None。
            team_member_name=request.name,
        )

    def _prepare(
        self,
        request: SubagentRequest,
        parent: SessionEnv,
        *,
        parent_tool_call_id: str | None,
    ) -> tuple[SessionEnv, asyncio.Event, DelegationState] | SubagentOutcome:
        """深度、额度、preset、组件与登记：spawn 与 spawn_member 共用的创建序列。

        登记在子会话起跑之前；登记函数返回 `False`（同一 roster 重名）时回滚刚建出的
        空日志与额度，**不启动**子会话——这是「重名不产生任何东西」的那道闸（C-10）。
        """
        settings = parent.settings
        depth = settings.depth + 1
        if depth > self.max_depth:
            return SubagentOutcome(
                status="depth_exceeded",
                detail=(
                    f"子代理的深度 {depth} 超过 maxDepth {self.max_depth}：子代理不能再派子代理"
                ),
            )
        delegation: DelegationState = parent.delegation
        if delegation.active >= self.max_active:
            return SubagentOutcome(
                status="activation_limit",
                detail=(
                    f"每个父会话最多 {self.max_active} 个活跃子代理，"
                    f"第 {delegation.active + 1} 个被拒绝"
                ),
            )
        # 成员的预设源是 `[team.presets.*]`（O1）；普通 subagent 仍读 `[subagent]`。
        catalog = self.team_presets if request.name is not None else None
        # 派生门懒检查：整表校验通过才换；失败保留旧表，这次派生照旧继续（design §4.4）。
        table = None if catalog is None else catalog.snapshot()
        preset = request.preset
        if preset is None and table is None:
            preset = self.default
        allowed = self.allowed if catalog is None else catalog.allowed
        if request.name is not None and preset is not None and preset not in allowed:
            return SubagentOutcome(status="invalid_args", detail=f"未知的 preset：{preset}")
        entry = None if table is None or preset is None else table.entries.get(preset)
        if table is not None and preset is not None and entry is None:
            return SubagentOutcome(status="invalid_args", detail=f"未知的 preset：{preset}")
        if entry is not None:
            persona: str | None = entry.persona
            model: str | None = entry.model
            directories = [
                FilePath(directory)
                if FilePath(directory).is_absolute()
                else settings.workspace / directory
                for directory in entry.skill_dirs
            ]
        else:
            persona = None if preset is None else self.personas.get(preset)
            # 回落 `[subagent].presets`（没有 Team 表时的旧键映射）没有模型位。
            model = None
            directories = self._skill_directories(preset, settings.workspace)
        child_catalog = parent.components.skill
        if directories:
            child_catalog = child_catalog.scoped(directories, f"preset:{preset}")
        # 目录与完整性取同一次派生快照：`skills_incomplete` 与 `skills` 必须同源。
        snapshot = child_catalog.snapshot()
        # 成员的审批面随父（S3-A）：它的条目在宿主里，HTTP 能应答；普通子会话仍是
        # 「问不到人」，清单里也如实写 `approval/unavailable`。
        inherited = (
            parent.components
            if request.name is not None
            else with_approval(parent.components, "unavailable")
        )
        child_components = replace(inherited, skill=child_catalog)
        # 子会话没有壳：无论有没有 preset，`present` / `ask_user` 都不得继承父的工具面。
        # Team 工具是唯一按「父会话有没有投递通道」继承的一类（C-07）：普通 subagent
        # 的工具表因此一行不变，团队成员才能向 Lead 与队友说话。
        child_capabilities = (
            frozenset({CAPABILITY_TEAM}) if parent.components.team is not None else frozenset()
        )
        child_components = replace(
            child_components, tool=parent.components.tool.filtered(child_capabilities)
        )
        if preset is not None:
            # preset 决定工具面：从编译好的表里取，不导入父的局部工具限制。
            registry = entry.registry if entry is not None else self.registries.get(preset)
            if registry is None:
                return SubagentOutcome(status="invalid_args", detail=f"未知的 preset：{preset}")
            child_components = bind_tool(child_components, registry)
        if request.name is not None and parent.components.team is not None:
            # 成员面（S3-B）：`ask_lead` 带 `team_member` 能力标记，普通 subagent 与 Lead
            # 的工具表都继承不到它。放在 preset 绑定之后，免得被 preset 的表覆盖（B3）。
            child_components = with_team(child_components, parent.components.team, member=True)
        if table is not None:
            # 子会话的清单记派生快照的 revision（无 preset 的成员也一样）：
            # 重载前后两个成员的 config_hash 不同，起跑时也不回读当前表。
            child_components = replace(
                child_components,
                subagent=replace(
                    self,
                    snapshot_info=ComponentInfo(
                        "subagent/presets", COMPONENT_VERSION, table.revision
                    ),
                ),
            )
        child_settings = self._child_settings(
            settings,
            request,
            depth=depth,
            parent_session_id=parent.log.session_id,
            parent_tool_call_id=parent_tool_call_id,
            preset=preset,
            persona=persona,
            model=model,
            skills=snapshot.skills,
            skills_complete=snapshot.complete,
        )
        if isinstance(child_settings, SubagentOutcome):
            return child_settings

        child_log = EventLog.start(parent.log.path.parent)
        if isinstance(child_log, LogWriteFailure):
            return SubagentOutcome(
                status="io_failed", detail=f"子会话日志建不出来：{child_log.detail}"
            )
        child_env = SessionEnv(
            # 模型要在线路上生效就得换 provider 实例：`OpenAICompatProvider` 的 `_model` 在构造期
            # 固定，只改 `settings.endpoint` 只改日志与审计面，请求体仍发父模型。有绑定就克隆
            # 活着的父 provider 只换 `model`；原地改会串父会话与兄弟成员。
            provider=parent.provider if model is None else rebind_model(parent.provider, model),
            log=child_log,
            settings=child_settings,
            components=child_components,
            # 成员：可被宿主应答的审批门（S3-A，登记面在宿主登记条目时绑上）；
            # 普通子会话：问人恒不可用，不继承父的一次性放行（M12 design D4）。
            approval_gate=(
                MemberApprovalGate() if request.name is not None else UNAVAILABLE_APPROVAL_GATE
            ),
            memory_state=MemoryState(),
            # 写作用域租约（BL-01）：同一会话树共用父的那张表；活跃额度仍是每父一份。
            delegation=DelegationState(leases=parent.delegation.leases),
            # 预算读数按会话各记一份（C-08）：子会话继承同一份 `[team.budget]` 上限，
            # 但它自己的 token / 墙钟 / 步数不记在父的读数上——否则子会话一被熔断，
            # 父轮的那一步也会被判超限，父轮就无从「拿到结果再决定下一步」
            # （`subagent-delegation` delta 的「父轮继续」场景）。
        )
        child_cancel = asyncio.Event()
        delegation.active += 1
        started = delegation.on_child_started
        registered = True
        if started is not None:
            # 登记必须在子会话起跑之前：宿主从派发成功那一刻就该能查到它（design §3）。
            # 取消句柄与条目同一次交出：否则宿主可能「列表看得见、取消却 404」（C-02）。
            # 登记返回 `False` 是重名的结果词来源（C-10）；异常仍按「不改判派发」吞掉。
            with contextlib.suppress(Exception):
                registered = (
                    started(child_env, parent_tool_call_id, request.task, child_cancel) is not False
                )
        if not registered:
            # 重名：条目没有登记，这条子会话绝不能起跑。空日志与额度一起回滚。
            delegation.active -= 1
            child_log.path.unlink(missing_ok=True)
            return SubagentOutcome(
                status="name_taken", detail=f"成员名字 {request.name} 已经被占用"
            )
        return child_env, child_cancel, delegation

    async def spawn(
        self,
        request: SubagentRequest,
        parent: SessionEnv,
        *,
        parent_tool_call_id: str | None,
    ) -> SubagentOutcome:
        """深度与容量都是结果词；子会话的日志/过程只留在子会话自己那里。"""
        prepared = self._prepare(request, parent, parent_tool_call_id=parent_tool_call_id)
        if isinstance(prepared, SubagentOutcome):
            return prepared
        child_env, child_cancel, delegation = prepared
        task = asyncio.create_task(
            run_session_env(
                prompt=request.task, entry=ENTRY_SUBAGENT, env=child_env, cancel=child_cancel
            )
        )
        try:
            try:
                # shield：父轮取消不把子会话半路砍断，子会话自己按 ABORTED 收尾（design D6）。
                # 父取消到达执行器的方式是 `CancelledError`，所以取消桥就只需要下面这一行。
                outcome = await asyncio.shield(task)
            except asyncio.CancelledError:
                child_cancel.set()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await asyncio.shield(task)
                raise
        finally:
            delegation.active -= 1
            finished = delegation.on_child_finished
            if finished is not None:
                # 被取消的子会话也要登记：它照样留下了一份完整的子日志（design D7）。
                with contextlib.suppress(Exception):
                    finished(child_env)
        return _child_outcome(child_env, outcome)

    def spawn_member(
        self,
        request: SubagentRequest,
        parent: SessionEnv,
        *,
        parent_tool_call_id: str | None,
    ) -> SubagentOutcome:
        """建一个成员并立刻返回（C-10）：成员在后台跨轮存活，不占住 Lead 的这次工具调用。

        句柄存进父会话的 `DelegationState.member_tasks`：根会话收尾时按它取消并等收尾，
        任务本身也因此有一个强引用（否则可能被 GC 在半路回收）。
        """
        if request.name is None:
            return SubagentOutcome(status="invalid_args", detail="成员必须有名字")
        prepared = self._prepare(request, parent, parent_tool_call_id=parent_tool_call_id)
        if isinstance(prepared, SubagentOutcome):
            return prepared
        child_env, child_cancel, delegation = prepared
        session_id = child_env.log.session_id
        delegation.member_tasks[session_id] = asyncio.create_task(
            self._run_member(request, child_env, child_cancel, delegation)
        )
        return SubagentOutcome(status="ok", session_id=session_id)

    async def _run_member(
        self,
        request: SubagentRequest,
        env: SessionEnv,
        cancel: asyncio.Event,
        delegation: DelegationState,
    ) -> None:
        """成员的后台生命周期：跑完自己的一轮串，收尾时还回额度并摘句柄。"""
        try:
            await run_session_env(prompt=request.task, entry=ENTRY_SUBAGENT, env=env, cancel=cancel)
        finally:
            delegation.active -= 1
            delegation.member_tasks.pop(env.log.session_id, None)
            finished = delegation.on_child_finished
            if finished is not None:
                with contextlib.suppress(Exception):
                    finished(env)


class SubagentArgs(ToolArgs):
    """`subagent` 的入参：`task` 必须自足（spawn 不继承父会话的历史）。

    `agent_preset` 只在部署配了白名单时由 `_args_model` 动态加上；没有任意工具名列表。
    """

    model_config = ConfigDict(extra="forbid")

    task: str = Field(description="自足的任务提示词：子会话看不到父会话的历史")
    max_steps: int | None = Field(default=None, ge=1, description="子会话的步上限")
    sandbox: SandboxLevel | None = Field(
        default=None, description="子会话的围栏档位：只能比父会话更窄"
    )

    @field_validator("task")
    @classmethod
    def _task_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("task 不能是空白")
        return value


def _args_model(policy: SubagentPolicy | None) -> type[SubagentArgs]:
    """有白名单时把 `agent_preset` 加成枚举；没有白名单时字段不出现（模型不能选）。"""
    allowed = () if policy is None else policy.allowed_presets()
    if not allowed:
        return SubagentArgs
    literal = Literal[allowed]  # type: ignore[valid-type]
    annotation: Any = literal | None
    return create_model(
        "SubagentArgsWithPreset",
        __base__=SubagentArgs,
        agent_preset=(
            annotation,
            Field(default=None, description="子会话的 preset id，取值是部署给的白名单"),
        ),
    )


def subagent_tool_definitions(policy: SubagentPolicy | None = None) -> list[ToolDefinition]:
    """一个 `subagent` 定义；`parallel` 类别让同批的多个子代理真并发（design D5）。

    `policy` 只用来生成 `agent_preset` 枚举；`run` 在调用时从会话组件取策略，
    不闭包捕获它——组合期替换策略才能生效。
    """
    args_model = _args_model(policy)

    async def run(args: SubagentArgs, context: DispatchContext) -> ToolResult:
        session = context.session
        if session is None:
            return ToolResult(
                "TOOL_IO_FAILED", "当前派发上下文没有会话运行时：subagent 只能在会话里调用"
            )
        started_at = time.monotonic()
        outcome = await session.components.subagent.spawn(
            _to_request(args), session, parent_tool_call_id=context.tool_call_id
        )
        return _to_tool_result(outcome, session.log.path, started_at)

    return [
        ToolDefinition(
            name="subagent",
            description=(
                "把一个自足的任务交给独立子会话执行，只取回它的最终文本（spawn）。"
                "子会话看不到父会话的历史，也不会继承审批放行；工具面由部署的 preset 决定。"
            ),
            args_model=args_model,
            mutates=False,
            run=run,
            concurrency="parallel",
            requires_network=True,
        )
    ]


def _to_request(args: SubagentArgs) -> SubagentRequest:
    explicit = getattr(args, "agent_preset", None)
    preset = explicit if isinstance(explicit, str) and explicit else None
    return SubagentRequest(
        task=args.task, max_steps=args.max_steps, sandbox=args.sandbox, preset=preset
    )


RECEIPT_VERSION = 1


def _child_counts(child_session_id: str, parent_log_path: FilePath) -> tuple[int, int]:
    """子日志里的轮/步数；读不出或没派发过就 `-1`（`0` 会被读成「一轮都没跑」）。"""
    if not child_session_id:
        return -1, -1
    records = read_events(parent_log_path.with_name(f"{child_session_id}.jsonl"))
    if isinstance(records, LogReadFailure):
        return -1, -1
    return (
        sum(1 for record in records if record.type == "turn/start"),
        sum(1 for record in records if record.type == "step/start"),
    )


def _receipt(
    outcome: SubagentOutcome, parent_log_path: FilePath, started_at: float
) -> dict[str, Any]:
    """结构化回执（ADR-0074）：id、词、计数、毫秒；不含入参、文件内容与环境值。"""
    turns, steps = _child_counts(outcome.session_id, parent_log_path)
    return {
        "subagent": {
            "receipt": RECEIPT_VERSION,
            "child_session_id": outcome.session_id,
            "status": outcome.status,
            "stop_reason": outcome.stop_reason,
            "turns": turns,
            "steps": steps,
            "duration_ms": int((time.monotonic() - started_at) * 1000),
            "failure_code": outcome.failure_code,
        }
    }


def _to_tool_result(
    outcome: SubagentOutcome, parent_log_path: FilePath, started_at: float
) -> ToolResult:
    # 被取消的子会话不带结构化回执：收尾原因只住在子日志里，父结果词沿用既有映射（C-02）。
    meta = (
        None
        if outcome.stop_reason == STOP_ABORTED
        else _receipt(outcome, parent_log_path, started_at)
    )
    code = outcome.failure_code or outcome.stop_reason or outcome.status
    if outcome.session_id:
        verb = "结束" if outcome.status == "ok" else "失败"
        summary = f"子会话 {outcome.session_id} {verb}（{code}）"
    else:
        # 派发前就被拒（深度 / 容量 / preset）：没有子会话可指，摘要只说没派出去。
        summary = f"子会话没有派出（{code}）"
    closing = (
        f"子会话最后的文本：\n{outcome.final_text}"
        if outcome.final_text
        else "它没有留下收尾文本。"
    )
    segments = [summary, closing]
    # 诊断段只在「没正常收尾」且确有诊断时出现：成功的委派不该带一行空诊断。
    if outcome.stop_reason != "MODEL_COMPLETED" and outcome.detail:
        segments.append(outcome.detail)
    content = "\n".join(segments)
    if outcome.failure_code in NETWORK_FAILURE_CODES or outcome.failure_code == STOP_NETWORK_ERROR:
        # 子会话的模型调用断网：父拿到网络结果词，步循环据此直接停轮。
        return ToolResult("NETWORK_ERROR", f"无法联网：{content}", meta=meta)
    return ToolResult(_RESULT_WORDS[outcome.status], content, meta=meta)


def _final_text(log_path: FilePath) -> str:
    """子会话的最终文本 = 最后一条非摘要 `model/response` 的正文；不把子日志交给父。"""
    records = read_events(log_path)
    if isinstance(records, LogReadFailure):
        return ""
    for record in reversed(records):
        if record.type == "model/response" and record.payload.get("purpose") is None:
            content = record.payload.get("content")
            return content if isinstance(content, str) else ""
    return ""


def _child_outcome(env: SessionEnv, outcome: RunOutcome) -> SubagentOutcome:
    """子会话收尾 → 父的结果。内核失败与模型失败都是失败，不能读成「成功了但没说话」。

    `status` 只由共用表 `subagent_status_of` 给出（BL-08）：宿主通知里的 `status` 与这里的
    逐字相等，两处不再各算一份。各分支只负责 `detail` / `failure_code` / `final_text`。
    """
    session_id = env.log.session_id
    status = subagent_status_of(outcome.stop_reason, outcome.failure_code)
    if outcome.stop_reason == STOP_NETWORK_ERROR:
        code = outcome.failure_code or STOP_NETWORK_ERROR
        reason = outcome.detail.removeprefix("无法联网：")
        return SubagentOutcome(
            status=status,
            session_id=session_id,
            stop_reason=outcome.stop_reason,
            failure_code=code,
            detail=f"子会话 {session_id} 的模型调用断网（{code}）：{reason}",
        )
    if outcome.stop_reason == STOP_PROVIDER_ERROR:
        return SubagentOutcome(
            status=status,
            session_id=session_id,
            stop_reason=outcome.stop_reason,
            failure_code=outcome.failure_code,
            detail=(
                f"子会话 {session_id} 的模型调用失败（{outcome.failure_code}）：{outcome.detail}"
            ),
        )
    if outcome.stop_reason == STOP_FENCE_DENIED:
        # 子会话被围栏拒绝：父拿到的也是拒绝结果词，不能读成「成功了但没做成」。
        # 父自己的步不因此终止——被拒的是子会话，父还能决定换个做法。
        code = outcome.failure_code or "DENIED_BY_FENCE"
        return SubagentOutcome(
            status=status,
            session_id=session_id,
            final_text=_final_text(env.log.path),
            stop_reason=outcome.stop_reason,
            failure_code=code,
            detail=f"子会话 {session_id} 被围栏拒绝（{code}）：{outcome.detail or code}",
        )
    if outcome.stop_reason == STOP_TEAM_BUDGET_EXCEEDED:
        # 子会话被团队预算熔断：父拿到的必须是失败语义，不能读成「成功了但没说话」
        # （C-08 / F2 裁定：复用既有 `io_failed`，不新造状态词）。
        detail = outcome.detail or STOP_TEAM_BUDGET_EXCEEDED
        return SubagentOutcome(
            status=status,
            session_id=session_id,
            stop_reason=outcome.stop_reason,
            failure_code=outcome.failure_code or STOP_TEAM_BUDGET_EXCEEDED,
            detail=f"子会话 {session_id} 被团队预算熔断（{detail}）",
        )
    if outcome.stop_reason not in STOP_REASONS:
        return SubagentOutcome(
            status=status,
            session_id=session_id,
            stop_reason=outcome.stop_reason,
            failure_code=outcome.failure_code,
            detail=f"子会话 {session_id} 内核失败（{outcome.stop_reason}）：{outcome.detail}",
        )
    return SubagentOutcome(
        status=status,
        session_id=session_id,
        final_text=_final_text(env.log.path),
        stop_reason=outcome.stop_reason,
    )
