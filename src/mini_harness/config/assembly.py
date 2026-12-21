"""工具表从装配来：内置定义按配置白名单筛，子代理 preset 在这里编译（design D4 / D3）。

preset 的校验与编译只发生在装配期：名字、引用、`allowed_presets` 的白名单关系在这里判掉，
失败与别的配置错误同形（`INVALID_ARGUMENT`、退出码 2、不建日志）。运行期只按 id 取
已经编译好的子工具表——不读磁盘、不读父会话的注册表。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from mini_harness.config.load import ConfigCode, ConfigFailure
from mini_harness.goals import (
    DEFAULT_BLOCKED_AFTER,
    DEFAULT_MAX_ROUNDS,
    DEFAULT_STALL_ROUNDS,
    GoalPolicy,
)
from mini_harness.loop.settings import TeamBudget
from mini_harness.skills import Skill
from mini_harness.tools import ToolRegistry
from mini_harness.tools.assistant import assistant_tool_definitions
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.goal import goal_tool_definitions
from mini_harness.tools.memory import memory_tool_definitions
from mini_harness.tools.recall import recall_tool_definitions
from mini_harness.tools.skill import skill_tool_definitions
from mini_harness.tools.subagent import DefaultSubagentPolicy, subagent_tool_definitions

_SUBAGENT_KEYS = frozenset({"preset", "allowed_presets", "presets"})
# `model` 只属于成员表 `[team.presets.*]`（O1 的规范名）：**preset 表即白名单**——
# 写进来的模型名就是被授权的集合，不另立第二处白名单键；`tier` / `auto` 仍是未知键。
_PRESET_KEYS = frozenset({"tools", "persona", "skills", "model"})
# preset 的 skills 是一张挂 provider 的表；现在只有 filesystem 一种（ADR-0040）。
_PRESET_SKILL_KEYS = frozenset({"kind", "dirs"})
SKILL_KINDS = frozenset({"filesystem"})
_MEMORY_KEYS = frozenset({"recall"})
# `[team.budget]` 的三个上限：0 一律表示该维度关闭（C-08）。
_TEAM_BUDGET_KEYS: tuple[str, ...] = ("max_tokens", "max_wall_seconds", "max_steps")


@dataclass(frozen=True)
class MemoryOptions:
    """`[memory]` 节的有效值；目前只有召回开关，默认关闭。"""

    recall: bool = False


def _invalid(detail: str, code: ConfigCode = "CONFIG_INVALID_VALUE") -> ConfigFailure:
    return ConfigFailure(code, detail)


def _names_joined(names: Sequence[str]) -> str:
    return " / ".join(names)


def _catalog(
    skills: Sequence[Skill],
    *,
    presets: DefaultSubagentPolicy | None = None,
    recall_enabled: bool = False,
    capabilities: frozenset[str] | None = None,
) -> list[Any]:
    """内置工具目录的唯一拼装点；preset 校验、白名单与默认工具表都从这里取，保证同源。

    `capabilities` 为 None 时不裁宿主工具；preset registry 一律传空集合（子会话没有壳）。
    """
    subagent_definitions = (
        subagent_tool_definitions() if presets is None else subagent_tool_definitions(presets)
    )
    return [
        *file_tool_definitions(),
        *bash_tool_definitions(),
        *subagent_definitions,
        *skill_tool_definitions(skills),
        *assistant_tool_definitions(capabilities),
        *goal_tool_definitions(),
        *memory_tool_definitions(),
        *(recall_tool_definitions() if recall_enabled else ()),
    ]


def _presets(
    value: Mapping[str, Any],
    known_tools: frozenset[str],
    skills: Sequence[Skill],
    *,
    recall_enabled: bool,
    provider: str | None = None,
) -> DefaultSubagentPolicy | ConfigFailure:
    """`[subagent]` 节 → 已编译的 preset 表；任何形状/引用错误都是配置失败。"""
    unknown = sorted(set(value) - _SUBAGENT_KEYS)
    if unknown:
        return _invalid(f"[subagent] 里有未知的键：{_names_joined(unknown)}", "CONFIG_UNKNOWN_KEY")

    default = value.get("preset")
    if default is not None and not isinstance(default, str):
        return _invalid("[subagent] preset 必须是字符串")
    if isinstance(default, str) and not default:
        return _invalid("[subagent] preset 不能是空字符串")

    allowed_raw = value.get("allowed_presets")
    if allowed_raw is not None and (
        not isinstance(allowed_raw, list)
        or not allowed_raw
        or not all(isinstance(item, str) and item for item in allowed_raw)
    ):
        return _invalid("[subagent] allowed_presets 必须是非空字符串数组")

    raw_presets = value.get("presets", {})
    if not isinstance(raw_presets, dict):
        return _invalid("[subagent] presets 必须是一张表")
    tool_names: dict[str, tuple[str, ...]] = {}
    personas: dict[str, str] = {}
    skill_dirs: dict[str, tuple[str, ...]] = {}
    models: dict[str, str] = {}
    for preset_id, spec in raw_presets.items():
        if not isinstance(preset_id, str) or not preset_id:
            return _invalid("[subagent.presets] 的 id 必须是非空字符串")
        if not isinstance(spec, dict):
            return _invalid(f"[subagent.presets.{preset_id}] 必须是一张表")
        extra = sorted(set(spec) - _PRESET_KEYS)
        if extra:
            return _invalid(
                f"[subagent.presets.{preset_id}] 里有未知的键：{_names_joined(extra)}",
                "CONFIG_UNKNOWN_KEY",
            )
        tools = spec.get("tools")
        if not isinstance(tools, list) or not all(isinstance(item, str) for item in tools):
            return _invalid(f"[subagent.presets.{preset_id}].tools 必须是字符串数组")
        unknown_tools = sorted({name for name in tools if name not in known_tools})
        if unknown_tools:
            return _invalid(
                f"preset {preset_id} 里有未注册的工具名：{_names_joined(unknown_tools)}",
                "UNKNOWN_TOOL_NAME",
            )
        skills_spec = spec.get("skills")
        if skills_spec is not None and not isinstance(skills_spec, dict):
            return _invalid(f"[subagent.presets.{preset_id}].skills 必须是一张表")
        if isinstance(skills_spec, dict):
            extra_skill_keys = sorted(set(skills_spec) - _PRESET_SKILL_KEYS)
            if extra_skill_keys:
                return _invalid(
                    f"[subagent.presets.{preset_id}].skills 里有未知的键："
                    f"{_names_joined(extra_skill_keys)}",
                    "CONFIG_UNKNOWN_KEY",
                )
            kind = skills_spec.get("kind")
            if kind not in SKILL_KINDS:
                return _invalid(
                    f"[subagent.presets.{preset_id}].skills.kind 只接受 "
                    f"{_names_joined(sorted(SKILL_KINDS))}"
                )
            dirs = skills_spec.get("dirs")
            if not isinstance(dirs, list) or not all(isinstance(item, str) for item in dirs):
                return _invalid(f"[subagent.presets.{preset_id}].skills.dirs 必须是字符串数组")
            skill_dirs[preset_id] = tuple(dirs)
        persona = spec.get("persona")
        if persona is not None and not isinstance(persona, str):
            return _invalid(f"[subagent.presets.{preset_id}].persona 必须是字符串")
        if isinstance(persona, str) and persona:
            personas[preset_id] = persona
        model = spec.get("model")
        if model is not None:
            # 空串 / 纯空白与 `persona` 不同：模型名没有「留空即不配」的语义，
            # 静默当没写会让「配了却没生效」不可观察，所以它是一个配置失败。
            if not isinstance(model, str) or not model.strip():
                return _invalid(f"[subagent.presets.{preset_id}].model 必须是非空字符串")
            models[preset_id] = model
        tool_names[preset_id] = tuple(tools)

    if models and provider == "mock":
        # mock 没有端点（`session/assembly.build_provider` 只对它返回端点 `None`），
        # 模型名在那里没有可替换的对象；静默忽略等于让分层配置看起来生效了。
        return _invalid(
            f"[subagent.presets] 不能在 provider=mock 下绑定模型："
            f"{_names_joined(sorted(models))} 的 model 没有可生效的端点"
        )

    if default is not None and default not in tool_names:
        return _invalid(f"[subagent] preset {default} 不在 presets 里")
    allowed: tuple[str, ...] = tuple(allowed_raw or ())
    missing = [item for item in allowed if item not in tool_names]
    if missing:
        return _invalid(f"allowed_presets 里有未定义的 preset：{_names_joined(missing)}")
    if default is not None and allowed and default not in allowed:
        return _invalid(f"[subagent] preset {default} 不在 allowed_presets 里")

    # registries 先建空表再填充：subagent 自己的定义持有同一个 dict 的引用，递归包含
    # `subagent` 的 preset 因此也能建出（深度上限仍会挡住真正的递归调用）。
    registries: dict[str, ToolRegistry] = {}
    presets = DefaultSubagentPolicy(
        default=default,
        allowed=allowed,
        registries=registries,
        personas=personas,
        skill_dirs=skill_dirs,
        models=models,
    )
    # preset registry 是给子会话编译的：子会话没有壳，宿主能力一律按空集裁。
    catalog = _catalog(
        skills, presets=presets, recall_enabled=recall_enabled, capabilities=frozenset()
    )
    for preset_id, names in tool_names.items():
        registries[preset_id] = ToolRegistry([tool for tool in catalog if tool.name in names])
    return presets


def _known_tools(skills: Sequence[Skill], *, recall_enabled: bool) -> frozenset[str]:
    """内置目录里的全部工具名；preset 的工具名校验与 registry 白名单共用这一份。"""
    return frozenset(
        definition.name for definition in _catalog(skills, recall_enabled=recall_enabled)
    )


def build_subagent_policy(
    raw: Mapping[str, Any] | None,
    skills: Sequence[Skill] = (),
    *,
    recall_enabled: bool = False,
    provider: str | None = None,
) -> DefaultSubagentPolicy | ConfigFailure:
    """`[subagent]` 节 → 子代理策略；未配置时是「继承父组合」的默认策略。

    `provider` 是父会话的端点事实：`mock` 没有端点，preset 里写 `model` 在那里没有可替换的
    对象，因此那一档是配置失败（不是静默忽略）。为 `None` 表示调用方没有这份事实，不判。
    """
    if raw is None:
        return DefaultSubagentPolicy()
    return _presets(
        raw,
        _known_tools(skills, recall_enabled=recall_enabled),
        skills,
        recall_enabled=recall_enabled,
        provider=provider,
    )


def build_memory_options(raw: Mapping[str, Any] | None) -> MemoryOptions | ConfigFailure:
    """`[memory]` 节 → 记忆开关；未知键与非 bool 都是配置失败。"""
    if raw is None:
        return MemoryOptions()
    unknown = sorted(set(raw) - _MEMORY_KEYS)
    if unknown:
        return _invalid(f"[memory] 里有未知的键：{_names_joined(unknown)}", "CONFIG_UNKNOWN_KEY")
    recall = raw.get("recall", False)
    if not isinstance(recall, bool):
        return _invalid("[memory] recall 必须是布尔值")
    return MemoryOptions(recall=recall)


def build_team_enabled(raw: Mapping[str, Any] | None) -> bool | ConfigFailure:
    """`[team] enabled`：本会话是不是团队 Lead（C-07 的 Team preset 开关）。

    缺省 `false`：不写这一节就没有 Team 通道，也没有 `send_message` / `list_agents` /
    `wait_agent` / `interrupt_agent` 四个工具（D2：Team 面是 opt-in，不是所有宿主会话的
    默认能力）。只认布尔——`1` 是类型不对，不是 `true`。
    """
    if raw is None:
        return False
    value = raw.get("enabled", False)
    if not isinstance(value, bool):
        return _invalid("[team] enabled 必须是 true 或 false")
    return value


def build_team_budget(raw: Mapping[str, Any] | None) -> TeamBudget | ConfigFailure:
    """`[team.budget]` 节 → `TeamBudget`；未知键与非负整数以外的值都是配置失败。

    三个上限缺省都是 `0`（该维度关闭）。负数与 `bool` 在这里拒掉——`bool` 是 `int`
    的子类，`max_tokens = true` 是类型不对，不是「1 个 token」。成员数上限不在这张表里：
    它是 C-06 的 `MAX_MEMBERS`，部署改不了（ADR-0036 的默认 8）。
    """
    if raw is None:
        return TeamBudget()
    unknown = sorted(set(raw) - {"budget", "enabled"})
    if unknown:
        return _invalid(f"[team] 里有未知的键：{_names_joined(unknown)}", "CONFIG_UNKNOWN_KEY")
    section = raw.get("budget", {})
    if not isinstance(section, Mapping):
        return _invalid("[team.budget] 必须是一张表")
    unknown = sorted(set(section) - set(_TEAM_BUDGET_KEYS))
    if unknown:
        return _invalid(
            f"[team.budget] 里有未知的键：{_names_joined(unknown)}", "CONFIG_UNKNOWN_KEY"
        )
    values: dict[str, int] = {}
    for name in _TEAM_BUDGET_KEYS:
        value = section.get(name, 0)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return _invalid(f"[team.budget] {name} 必须是 0 或正整数（0 表示关闭）")
        values[name] = value
    return TeamBudget(**values)


def build_goal_policy(raw: Mapping[str, Any] | None) -> GoalPolicy | ConfigFailure:
    """`[goal]` 节 → `GoalPolicy`；未知键、非正数、非布尔、门槛大于上限都是配置失败。

    门槛大于上限会让「合法阻塞」那条路径永远走不到（只能等 `round-limit`），
    这里直接拒，不留给部署者一个静默自废的配置。
    """
    if raw is None:
        return GoalPolicy()
    known = {
        "max_rounds",
        "blocked_after_consecutive_rounds",
        "allow_parallel_in_progress",
        "stall_rounds",
    }
    unknown = sorted(set(raw) - known)
    if unknown:
        return _invalid(f"[goal] 里有未知的键：{_names_joined(unknown)}", "CONFIG_UNKNOWN_KEY")
    max_rounds = raw.get("max_rounds", DEFAULT_MAX_ROUNDS)
    threshold = raw.get("blocked_after_consecutive_rounds", DEFAULT_BLOCKED_AFTER)
    parallel = raw.get("allow_parallel_in_progress", True)
    stall_rounds = raw.get("stall_rounds", DEFAULT_STALL_ROUNDS)
    for name, value in (
        ("max_rounds", max_rounds),
        ("blocked_after_consecutive_rounds", threshold),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            return _invalid(f"[goal] {name} 必须是正整数")
    # 0 是合法值：它表示关闭停滞闸门（默认，对齐 DSH）。
    if isinstance(stall_rounds, bool) or not isinstance(stall_rounds, int) or stall_rounds < 0:
        return _invalid("[goal] stall_rounds 必须是 0 或正整数（0 表示关闭）")
    if not isinstance(parallel, bool):
        return _invalid("[goal] allow_parallel_in_progress 必须是布尔值")
    if threshold > max_rounds:
        return _invalid(
            "[goal] blocked_after_consecutive_rounds 不能大于 max_rounds："
            "否则阻塞门槛永远够不到，目标只能走到 round-limit"
        )
    return GoalPolicy(
        max_rounds=max_rounds,
        blocked_after_consecutive_rounds=threshold,
        allow_parallel_in_progress=parallel,
        stall_rounds=stall_rounds,
    )


def build_registry(
    whitelist: Sequence[str] | None,
    subagent: Mapping[str, Any] | None = None,
    skills: Sequence[Skill] = (),
    *,
    subagent_policy: DefaultSubagentPolicy | None = None,
    recall_enabled: bool = False,
    capabilities: frozenset[str] | None = None,
) -> ToolRegistry | ConfigFailure:
    """内置定义；`None` 是全开，给了白名单就按内置顺序筛。

    白名单里的未知名是一条配置失败：工具表不会悄悄少一个，也不会悄悄多一个。
    `subagent` 是 `[subagent]` 节：给了就编译成 preset 表并挂到 `subagent` 工具上；
    装配路径可以传已构建的 `subagent_policy`，两条路径共享同一份 `_known_tools`。
    `recall_enabled` 只控制 `recall` 是否进目录：关闭时白名单与 preset 引用它都是
    `UNKNOWN_TOOL_NAME`。`capabilities` 为 None 时不裁宿主工具；装配路径传入口声明的集合。
    """
    policy = subagent_policy
    if policy is None and subagent is not None:
        parsed = build_subagent_policy(subagent, skills, recall_enabled=recall_enabled)
        if isinstance(parsed, ConfigFailure):
            return parsed
        policy = parsed

    definitions = _catalog(skills, presets=policy, recall_enabled=recall_enabled)
    # 白名单按**全量目录**校验：同一份配置要能跨入口复用，缺能力只裁不报错。
    if whitelist is not None:
        known = {tool.name for tool in definitions}
        for name in whitelist:
            if name not in known:
                return ConfigFailure("UNKNOWN_TOOL_NAME", f"工具白名单里有未注册的名字：{name}")
        kept = set(whitelist)
        definitions = [tool for tool in definitions if tool.name in kept]
    if capabilities is not None:
        definitions = [
            tool
            for tool in definitions
            if tool.capability is None or tool.capability in capabilities
        ]
    return ToolRegistry(definitions)
