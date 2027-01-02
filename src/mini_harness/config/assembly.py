"""工具表从装配来：内置定义按配置白名单筛，子代理 preset 在这里编译（design D4 / D3）。

preset 的校验与编译只发生在装配期：名字、引用、`allowed_presets` 的白名单关系在这里判掉，
失败与别的配置错误同形（`INVALID_ARGUMENT`、退出码 2、不建日志）。运行期只按 id 取
已经编译好的子工具表——不读磁盘、不读父会话的注册表。
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mini_harness.components import config_hash
from mini_harness.config.load import ConfigCode, ConfigFailure, load_config
from mini_harness.goals import (
    DEFAULT_BLOCKED_AFTER,
    DEFAULT_MAX_ROUNDS,
    DEFAULT_STALL_ROUNDS,
    GoalPolicy,
)
from mini_harness.loop.settings import DEFAULT_TEAM_MAX_MEMBERS, TeamBudget
from mini_harness.skills import Skill
from mini_harness.tools import ToolRegistry
from mini_harness.tools.assistant import assistant_tool_definitions
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.goal import goal_tool_definitions
from mini_harness.tools.memory import memory_tool_definitions
from mini_harness.tools.recall import recall_tool_definitions
from mini_harness.tools.schedule_tools import normalize_schedule_url, schedule_tool_definitions
from mini_harness.tools.skill import skill_tool_definitions
from mini_harness.tools.subagent import (
    DefaultSubagentPolicy,
    TeamPresetEntry,
    TeamPresetSource,
    TeamPresetTable,
    subagent_tool_definitions,
)

_SUBAGENT_KEYS = frozenset({"preset", "allowed_presets", "presets"})
# `model` 只属于成员表 `[team.presets.*]`（D4）：**preset 表即白名单**——写进来的模型名
# 就是被授权的集合，不另立 `[team] allowed_models`；`[subagent.presets.*].model` 是迁移提示。
_PRESET_KEYS = frozenset({"tools", "persona", "skills", "model"})
# preset 的 skills 是一张挂 provider 的表；现在只有 filesystem 一种（ADR-0040）。
_PRESET_SKILL_KEYS = frozenset({"kind", "dirs"})
SKILL_KINDS = frozenset({"filesystem"})
_MEMORY_KEYS = frozenset({"recall"})
# `[integrations]` 只认 `schedule` 子段；子段只认三键（已裁 P-1..P-4，2026-12-30）。
_INTEGRATIONS_KEYS = frozenset({"schedule"})
_SCHEDULE_KEYS = frozenset({"enabled", "url", "timeout"})
DEFAULT_SCHEDULE_TIMEOUT = 10.0
# `[team.budget]` 的三个上限：0 一律表示该维度关闭（C-08）。
_TEAM_BUDGET_KEYS: tuple[str, ...] = ("max_tokens", "max_wall_seconds", "max_steps")
# `[team]` 允许的键：未知键闸门在 `build_team_budget` 里（历史位置，C-08），新键必须登记。
_TEAM_KEYS = frozenset(
    {"enabled", "budget", "idle_timeout_seconds", "presets", "max_members", "question_routing"}
)
# `[team] question_routing` 的三档（S3-B）：Lead 自决 / 一律上人 / 关闭。
TEAM_QUESTION_ROUTINGS: tuple[str, ...] = ("lead", "human", "off")
# D1 的迁移窗口：v1 旧表与 v2 规范表的键路径，写进告警行，别只活在文档里。
_LEGACY_PRESET_SECTION = "[subagent.presets]"
_TEAM_PRESET_SECTION = "[team.presets]"


@dataclass(frozen=True)
class MemoryOptions:
    """`[memory]` 节的有效值；目前只有召回开关，默认关闭。"""

    recall: bool = False


@dataclass(frozen=True)
class ScheduleIntegration:
    """`[integrations.schedule]` 的有效值。

    `url` 是**配置文件显式给出**的地址（已按 loopback 规则归一化）；`None` 是「没给」——
    迁移窗口内由 `MINIHNS_SCHEDULE_URL` 兜底，两者都没有才取缺省（已裁 P-4，2026-12-30）。
    """

    enabled: bool = True
    url: str | None = None
    timeout: float = DEFAULT_SCHEDULE_TIMEOUT


def _invalid(detail: str, code: ConfigCode = "CONFIG_INVALID_VALUE") -> ConfigFailure:
    return ConfigFailure(code, detail)


def _names_joined(names: Sequence[str]) -> str:
    return " / ".join(names)


def _stderr_event(event: dict[str, Any]) -> None:
    """进程级结构化日志：一行 JSON 到 stderr；不写 session 日志、不新增 durable 事件。"""
    print(json.dumps(event, ensure_ascii=False), file=sys.stderr)


def _catalog(
    skills: Sequence[Skill],
    *,
    presets: DefaultSubagentPolicy | None = None,
    recall_enabled: bool = False,
    capabilities: frozenset[str] | None = None,
    schedule: ScheduleIntegration | None = None,
) -> list[Any]:
    """内置工具目录的唯一拼装点；preset 校验、白名单与默认工具表都从这里取，保证同源。

    `capabilities` 为 None 时不裁宿主工具；preset registry 一律传空集合（子会话没有壳）。
    `schedule` 为 None 时按缺省集成（启用、地址回落到环境变量、10.0 秒）取六个日程工具。
    """
    subagent_definitions = (
        subagent_tool_definitions() if presets is None else subagent_tool_definitions(presets)
    )
    integration = ScheduleIntegration() if schedule is None else schedule
    return [
        *file_tool_definitions(),
        *bash_tool_definitions(),
        *subagent_definitions,
        *skill_tool_definitions(skills),
        *assistant_tool_definitions(capabilities),
        *goal_tool_definitions(),
        *memory_tool_definitions(),
        *(
            schedule_tool_definitions(base_url=integration.url, timeout=integration.timeout)
            if integration.enabled
            else ()
        ),
        *(recall_tool_definitions() if recall_enabled else ()),
    ]


def _preset_entries(
    raw_presets: Mapping[str, Any],
    known_tools: frozenset[str],
    *,
    section: str,
    bracketed_keys: bool = False,
    models_allowed: bool = False,
) -> (
    tuple[
        dict[str, tuple[str, ...]],
        dict[str, str],
        dict[str, tuple[str, ...]],
        dict[str, str],
    ]
    | ConfigFailure
):
    """一张 preset 表 → 工具名 / persona / 技能目录 / 模型；两处 preset 表共用同一套校验。

    `section` 只影响错误里的键路径（`[subagent.presets]` 或 `[team.presets]`）：两处
    不允许出现第二套规则，否则同一个坏表在两个入口会给出不同的判据。`models_allowed`
    是唯一的表间差异：模型位只在成员表上成立，写在 `[subagent.presets]` 是迁移提示。
    `bracketed_keys` 只还原旧键的 C-10 键路径写法（`[subagent.presets.worker]`，整条路径
    带方括号）：文案是冻结的既有行为，不是第二套校验规则；新表用 `[team.presets].worker`。
    """
    tool_names: dict[str, tuple[str, ...]] = {}
    personas: dict[str, str] = {}
    skill_dirs: dict[str, tuple[str, ...]] = {}
    models: dict[str, str] = {}
    for preset_id, spec in raw_presets.items():
        if not isinstance(preset_id, str) or not preset_id:
            return _invalid(f"{section} 的 id 必须是非空字符串")
        key = f"[{section.strip('[]')}.{preset_id}]" if bracketed_keys else f"{section}.{preset_id}"
        if not isinstance(spec, dict):
            return _invalid(f"{key} 必须是一张表")
        extra = sorted(set(spec) - _PRESET_KEYS)
        if extra:
            return _invalid(
                f"{key} 里有未知的键：{_names_joined(extra)}",
                "CONFIG_UNKNOWN_KEY",
            )
        tools = spec.get("tools")
        if not isinstance(tools, list) or not all(isinstance(item, str) for item in tools):
            return _invalid(f"{key}.tools 必须是字符串数组")
        unknown_tools = sorted({name for name in tools if name not in known_tools})
        if unknown_tools:
            # Team 表的失败码一律是 `CONFIG_*`（重载的 rejected 行按配置码分类，UAT ISSUE-3），
            # detail 带完整键路径，与未知键那一类同形；`[subagent].presets` 维持 C-10 的码与
            # 措辞不变（冻结的既有行为），键路径写法见 `bracketed_keys`。
            if section.startswith("[team.presets"):
                return _invalid(
                    f"{key}.tools 里有未注册的工具名：{_names_joined(unknown_tools)}",
                    "CONFIG_INVALID_VALUE",
                )
            return _invalid(
                f"preset {preset_id} 里有未注册的工具名：{_names_joined(unknown_tools)}",
                "UNKNOWN_TOOL_NAME",
            )
        skills_spec = spec.get("skills")
        if skills_spec is not None and not isinstance(skills_spec, dict):
            return _invalid(f"{key}.skills 必须是一张表")
        if isinstance(skills_spec, dict):
            extra_skill_keys = sorted(set(skills_spec) - _PRESET_SKILL_KEYS)
            if extra_skill_keys:
                return _invalid(
                    f"{key}.skills 里有未知的键：{_names_joined(extra_skill_keys)}",
                    "CONFIG_UNKNOWN_KEY",
                )
            kind = skills_spec.get("kind")
            if kind not in SKILL_KINDS:
                return _invalid(f"{key}.skills.kind 只接受 {_names_joined(sorted(SKILL_KINDS))}")
            dirs = skills_spec.get("dirs")
            if not isinstance(dirs, list) or not all(isinstance(item, str) for item in dirs):
                return _invalid(f"{key}.skills.dirs 必须是字符串数组")
            skill_dirs[preset_id] = tuple(dirs)
        persona = spec.get("persona")
        if persona is not None and not isinstance(persona, str):
            return _invalid(f"{key}.persona 必须是字符串")
        if isinstance(persona, str) and persona:
            personas[preset_id] = persona
        model = spec.get("model")
        if model is not None:
            if not models_allowed:
                # 旧键不静默丢弃：模型位从 `[subagent.presets]` 迁到成员表（O1）。
                return _invalid(
                    f"{key} 不接受 model：成员模型写在 "
                    f"[team.presets.{preset_id}].model，[subagent.presets] 只服务普通 subagent"
                )
            if not isinstance(model, str) or not model.strip():
                # 空串 / 纯空白与 `persona` 不同：模型名没有「留空即不配」的语义。
                return _invalid(f"{key}.model 必须是非空字符串")
            models[preset_id] = model
        tool_names[preset_id] = tuple(tools)
    return tool_names, personas, skill_dirs, models


def _presets(
    value: Mapping[str, Any],
    known_tools: frozenset[str],
    skills: Sequence[Skill],
    *,
    recall_enabled: bool,
    team_presets: TeamPresetSource | None = None,
    schedule: ScheduleIntegration | None = None,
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
    parsed = _preset_entries(
        raw_presets, known_tools, section="[subagent.presets]", bracketed_keys=True
    )
    if isinstance(parsed, ConfigFailure):
        return parsed
    tool_names, personas, skill_dirs, _ = parsed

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
        team_presets=team_presets,
    )
    # preset registry 是给子会话编译的：子会话没有壳，宿主能力一律按空集裁。
    catalog = _catalog(
        skills,
        presets=presets,
        recall_enabled=recall_enabled,
        capabilities=frozenset(),
        schedule=schedule,
    )
    for preset_id, names in tool_names.items():
        registries[preset_id] = ToolRegistry([tool for tool in catalog if tool.name in names])
    return presets


def _known_tools(
    skills: Sequence[Skill],
    *,
    recall_enabled: bool,
    schedule: ScheduleIntegration | None = None,
) -> frozenset[str]:
    """内置目录里的全部工具名；preset 的工具名校验与 registry 白名单共用这一份。"""
    return frozenset(
        definition.name
        for definition in _catalog(skills, recall_enabled=recall_enabled, schedule=schedule)
    )


def build_subagent_policy(
    raw: Mapping[str, Any] | None,
    skills: Sequence[Skill] = (),
    *,
    recall_enabled: bool = False,
    team_presets: TeamPresetSource | None = None,
    schedule: ScheduleIntegration | None = None,
) -> DefaultSubagentPolicy | ConfigFailure:
    """`[subagent]` 节 → 子代理策略；未配置时是「继承父组合」的默认策略。

    `team_presets` 是成员派生消费的 `[team.presets.*]`（O1）：挂到同一份策略上，
    普通 `subagent` 不读它。
    """
    if raw is None:
        return DefaultSubagentPolicy(team_presets=team_presets)
    return _presets(
        raw,
        _known_tools(skills, recall_enabled=recall_enabled, schedule=schedule),
        skills,
        recall_enabled=recall_enabled,
        team_presets=team_presets,
        schedule=schedule,
    )


def _legacy_fallback(
    legacy: Mapping[str, Any] | None,
    taken: Sequence[str],
) -> Mapping[str, Any]:
    """v1 表里**能补进合并表**的条目：不在 v2 里、且在 `[subagent] allowed_presets` 白名单内。

    双读不扩大授权：`[subagent].presets` 的可选面一直是 `allowed_presets`（C-10），v1 独有的
    id 只有在白名单里才进合并表；不在白名单里的保持不可选（不是配置失败）。`presets` 形状
    坏掉时不在这里报——`build_subagent_policy` 会给出与 C-10 逐字相同的失败。
    """
    if legacy is None:
        return {}
    presets = legacy.get("presets")
    if not isinstance(presets, dict):
        return {}
    allowed = legacy.get("allowed_presets")
    if not isinstance(allowed, list):
        return {}
    permitted = {item for item in allowed if isinstance(item, str) and item}
    return {
        preset_id: spec
        for preset_id, spec in presets.items()
        if isinstance(preset_id, str) and preset_id not in taken and preset_id in permitted
    }


def build_team_presets(
    raw: Mapping[str, Any] | None,
    skills: Sequence[Skill] = (),
    *,
    recall_enabled: bool = False,
    provider: str | None = None,
    legacy: Mapping[str, Any] | None = None,
    on_warning: Callable[[dict[str, Any]], None] | None = _stderr_event,
    schedule: ScheduleIntegration | None = None,
) -> TeamPresetTable | ConfigFailure | None:
    """`[team]` 节里的 `presets` → 已编译的 Team 预设表；没有这张表时返回 `None`。

    校验与 `[subagent].presets` 共用 `_preset_entries`（同一个校验器）；`model` 只在这张
    成员表上成立。表的内容哈希 `revision` 是这张表的规范身份，也覆盖每条 preset 的模型：
    只改模型也要换 hash，新派生用新模型、已派生成员不变。

    `legacy` 是 `[subagent]` 节（D1 的迁移窗口）：v1 旧表仍在用，但**双读**——v2 优先，
    v1 只补 `allowed_presets` 白名单内的缺口（见 `_legacy_fallback`），所以同名 id 一定取
    v2。告警走 `on_warning`（默认一行 JSON 到 stderr）：v1 有东西就告警一次 deprecated，
    同名 id 各告警一次 conflict；`None` 表示这次不告警（热重载候选）。没有 v2 表时不造
    合并表——C-10 的回落路径（成员按 v1 策略派生）逐点不变，但 deprecated 照样告警。

    `provider` 是父会话的端点事实：`mock` 没有端点，模型名在那里没有可替换的对象，
    因此写了 `model` 是配置失败（不是静默忽略）。为 `None` 表示调用方没有这份事实，不判。
    """
    legacy_presets = {} if legacy is None else legacy.get("presets")
    if isinstance(legacy_presets, dict) and legacy_presets and on_warning is not None:
        on_warning(
            {
                "event": "config.preset_deprecated",
                "key": _LEGACY_PRESET_SECTION,
                "presets": sorted(key for key in legacy_presets if isinstance(key, str)),
                "replacement": _TEAM_PRESET_SECTION,
            }
        )
    if raw is None:
        return None
    raw_presets = raw.get("presets")
    if raw_presets is None:
        return None
    if not isinstance(raw_presets, dict):
        return _invalid("[team] presets 必须是一张表")
    known_tools = _known_tools(skills, recall_enabled=recall_enabled, schedule=schedule)
    parsed = _preset_entries(
        raw_presets,
        known_tools,
        section="[team.presets]",
        models_allowed=True,
    )
    if isinstance(parsed, ConfigFailure):
        return parsed
    tool_names, personas, skill_dirs, models = parsed
    if isinstance(legacy_presets, dict) and on_warning is not None:
        for preset_id in sorted(set(legacy_presets) & set(tool_names)):
            on_warning(
                {
                    "event": "config.preset_conflict",
                    "preset": preset_id,
                    "winner": _TEAM_PRESET_SECTION,
                    "shadowed": _LEGACY_PRESET_SECTION,
                }
            )
    fallback = _legacy_fallback(legacy, taken=tuple(tool_names))
    parsed_legacy = _preset_entries(
        fallback, known_tools, section="[subagent.presets]", bracketed_keys=True
    )
    if isinstance(parsed_legacy, ConfigFailure):
        return parsed_legacy
    legacy_tools, legacy_personas, legacy_dirs, _ = parsed_legacy
    if models and provider == "mock":
        # mock 的端点恒为 `None`（`session/assembly.build_provider`），模型名无处生效。
        return _invalid(
            f"[team.presets] 不能在 provider=mock 下绑定模型："
            f"{_names_joined(sorted(models))} 的 model 没有可生效的端点"
        )
    # 成员的工具面也从内置目录编译：子会话没有壳，宿主能力一律按空集裁。
    catalog = _catalog(
        skills, recall_enabled=recall_enabled, capabilities=frozenset(), schedule=schedule
    )

    def _entry(
        names: tuple[str, ...], persona: str | None, dirs: tuple[str, ...], model: str | None
    ) -> TeamPresetEntry:
        return TeamPresetEntry(
            tools=names,
            persona=persona,
            skill_dirs=dirs,
            model=model,
            registry=ToolRegistry([tool for tool in catalog if tool.name in names]),
        )

    entries = {
        preset_id: _entry(
            names, personas.get(preset_id), skill_dirs.get(preset_id, ()), models.get(preset_id)
        )
        for preset_id, names in tool_names.items()
    }
    # v1 缺口补进来：没有模型位（`[subagent.presets.*].model` 是迁移提示，见 `_preset_entries`）。
    for preset_id, names in legacy_tools.items():
        entries[preset_id] = _entry(
            names, legacy_personas.get(preset_id), legacy_dirs.get(preset_id, ()), None
        )
    return TeamPresetTable(
        # revision 覆盖整张表的部署事实（含 v1 补进来的条目）：只改一条也必须换 hash。
        revision=config_hash({preset_id: entry.facts() for preset_id, entry in entries.items()}),
        entries=entries,
    )


class TeamPresetCatalog:
    """一个 Lead 会话一份的 Team 预设表：成员派生门上的懒检查（design §4）。

    `snapshot()` 是同步的（无 `await`），所以单事件循环里两个派生不会在它内部交错：
    先到的完成整表交换，后到的直接读新表。交换点只有 `_table` 这一处赋值，旧表事后
    不被修改；授权集合 `allowed`（装配期可选 id）不随重载变化。版本判据是**字节哈希**，
    不看 stat（UAT I3：mtime 精度不足以区分同尺寸快改）。
    """

    def __init__(
        self,
        path: Path,
        *,
        allowed: tuple[str, ...],
        table: TeamPresetTable,
        skills: Sequence[Skill] = (),
        recall_enabled: bool = False,
        provider: str | None = None,
        on_event: Callable[[dict[str, Any]], None] | None = None,
        schedule: ScheduleIntegration | None = None,
    ) -> None:
        self._path = path
        self._allowed = allowed
        self._table = table
        self._skills = skills
        self._recall_enabled = recall_enabled
        # 重载候选与装配期用同一份 provider 事实：mock 下写 `model` 在两边都失败。
        self._provider = provider
        # 日程集成开关同样是装配期事实：重载只换 `[team.presets]`，不重新读 `[integrations]`。
        self._schedule = schedule
        self._on_event = _stderr_event if on_event is None else on_event
        self._digest: str | None = None
        # 已记过的事件键（内容哈希或 missing/unreadable）：同一版本只记一行。
        self._reported: set[str] = set()

    @property
    def allowed(self) -> tuple[str, ...]:
        return self._allowed

    @property
    def revision(self) -> str:
        return self._table.revision

    def facts(self) -> dict[str, Any]:
        return self._table.facts()

    def snapshot(self) -> TeamPresetTable:
        """当前表；字节内容版本变了才重新校验，失败保持旧表并只记一行。

        版本判据只看字节哈希，**不看 stat**：同尺寸、间隔极短（mtime 精度不足）的原地
        改写会得到相同的 `(mtime_ns, size, ino)`，用 stat 做短路会漏掉换表（UAT I3）。
        文件都很小，「每次派生读一次字节」比漏检便宜。
        """
        try:
            raw = self._path.read_bytes()
        except FileNotFoundError:
            return self._reject(
                "missing",
                ConfigFailure("CONFIG_NOT_FOUND", f"读不到配置文件：{self._path}"),
            )
        except OSError as error:
            return self._reject(
                "unreadable",
                ConfigFailure("CONFIG_NOT_FOUND", f"读不到配置文件：{self._path}（{error}）"),
            )
        digest = hashlib.sha256(raw).hexdigest()
        if digest == self._digest:
            # 同一份字节：不重新校验、不重复记（touch 不改内容就是零行）。
            return self._table
        self._digest = digest
        candidate = self._candidate()
        if isinstance(candidate, ConfigFailure):
            return self._reject(digest, candidate)
        if candidate.revision == self._table.revision:
            # 字节变了但整表逐点相同（如只调换条目顺序）：不交换、不记，报告没有变化。
            return self._table
        previous = self._table
        self._table = candidate
        self._emit(
            {
                "event": "team.presets.reload",
                "outcome": "applied",
                "old_revision": previous.revision,
                "new_revision": candidate.revision,
                "presets": len(candidate.entries),
                "candidate_hash": digest,
            }
        )
        return candidate

    def _candidate(self) -> TeamPresetTable | ConfigFailure:
        """整表候选：TOML + `[team]` 段 + 整张 preset 表，全部通过才返回。

        候选与装配期同一把尺，包括 D1 的双读：v1 缺口照旧补进来，否则一次重载就会静默
        丢掉它们在派生门上的可用性。告警只出在装配期那一份（`on_warning=None`），重载不重复。
        """
        values = load_config(self._path)
        if isinstance(values, ConfigFailure):
            return values
        team = values.get("team")
        if team is not None and not isinstance(team, Mapping):
            return _invalid("[team] 必须是一张表")
        # 与装配期同一把尺：未知键、坏 budget、坏 preset 都在这里被判掉。
        budget = build_team_budget(team)
        if isinstance(budget, ConfigFailure):
            return budget
        table = build_team_presets(
            team,
            self._skills,
            recall_enabled=self._recall_enabled,
            provider=self._provider,
            legacy=values.get("subagent"),
            on_warning=None,
            schedule=self._schedule,
        )
        if isinstance(table, ConfigFailure):
            return table
        if table is None:
            return _invalid("[team] presets 表在重载候选里消失了：保持旧表")
        missing = [preset_id for preset_id in self._allowed if preset_id not in table.entries]
        if missing:
            return _invalid(f"重载候选删掉了装配期已授权的 preset：{_names_joined(missing)}")
        return table

    def _reject(self, key: str, failure: ConfigFailure) -> TeamPresetTable:
        if key not in self._reported:
            self._reported.add(key)
            self._emit(
                {
                    "event": "team.presets.reload",
                    "outcome": "rejected",
                    "code": failure.code,
                    "detail": failure.detail,
                    "active_revision": self._table.revision,
                    "candidate_hash": key,
                }
            )
        return self._table

    def _emit(self, event: dict[str, Any]) -> None:
        self._on_event(event)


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


def build_schedule_integration(
    raw: Mapping[str, Any] | None,
) -> ScheduleIntegration | ConfigFailure:
    """`[integrations]` 节 → 日程集成开关；未知子段/键与坏形状都是配置失败。

    只认 `schedule` 子段的 `enabled` / `url` / `timeout` 三键。`enabled = false` 时
    `url` 与 `timeout` 照样校验形状——关了不报、开了才炸不是这条配置的语义。
    `url` 复用 `normalize_schedule_url` 的 loopback 规则，但失败从运行期前移到配置期。
    """
    if raw is None:
        return ScheduleIntegration()
    if not isinstance(raw, Mapping):
        return _invalid("[integrations] 必须是一张表（CONFIG_INVALID_VALUE）")
    unknown = sorted(set(raw) - _INTEGRATIONS_KEYS)
    if unknown:
        return _invalid(
            f"[integrations] 里有未知的子段：{_names_joined(unknown)}（CONFIG_UNKNOWN_KEY）",
            "CONFIG_UNKNOWN_KEY",
        )
    section = raw.get("schedule")
    if section is None:
        return ScheduleIntegration()
    if not isinstance(section, Mapping):
        return _invalid("[integrations.schedule] 必须是一张表（CONFIG_INVALID_VALUE）")
    unknown = sorted(set(section) - _SCHEDULE_KEYS)
    if unknown:
        return _invalid(
            f"[integrations.schedule] 里有未知的键：{_names_joined(unknown)}（CONFIG_UNKNOWN_KEY）",
            "CONFIG_UNKNOWN_KEY",
        )
    enabled = section.get("enabled", True)
    if not isinstance(enabled, bool):
        return _invalid(
            "[integrations.schedule] enabled 必须是 true 或 false（CONFIG_INVALID_VALUE）"
        )
    url = section.get("url")
    if url is not None:
        if not isinstance(url, str):
            return _invalid("[integrations.schedule] url 必须是字符串（CONFIG_INVALID_VALUE）")
        try:
            url = normalize_schedule_url(url)
        except ValueError as exc:
            return _invalid(f"[integrations.schedule] url 无效：{exc}（CONFIG_INVALID_VALUE）")
    timeout = section.get("timeout", DEFAULT_SCHEDULE_TIMEOUT)
    numeric = not isinstance(timeout, bool) and isinstance(timeout, int | float)
    if not numeric or not math.isfinite(timeout) or timeout <= 0:
        return _invalid("[integrations.schedule] timeout 必须是正有限秒数（CONFIG_INVALID_VALUE）")
    return ScheduleIntegration(enabled=enabled, url=url, timeout=float(timeout))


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
    unknown = sorted(set(raw) - _TEAM_KEYS)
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


def build_team_idle_timeout(raw: Mapping[str, Any] | None) -> float | ConfigFailure:
    """`[team] idle_timeout_seconds` → 成员在轮边界等消息的存活上限（秒）。

    缺省 `0.0` = 关闭（等待退化成「直到消息、取消或预算熔断」，判据 I2 钉住逐点等价）。
    数字口径照 `[team.budget]`：`bool` 是 `int` 的子类，`true` 是类型不对，不是 1 秒。
    """
    if raw is None:
        return 0.0
    value = raw.get("idle_timeout_seconds", 0.0)
    numeric = not isinstance(value, bool) and isinstance(value, int | float)
    if not numeric or not math.isfinite(value) or value < 0:
        return _invalid("[team] idle_timeout_seconds 必须是 0 或正数（0 表示关闭）")
    return float(value)


def build_team_max_members(raw: Mapping[str, Any] | None) -> int | ConfigFailure:
    """`[team] max_members` → 同时在世的成员数上限（S3-C1）。

    缺省取 `DEFAULT_TEAM_MAX_MEMBERS`（与委派额度 `MAX_MEMBERS` 同值）；必须是正整数——
    `0` 不是「关闭」，而是让任何成员都续不上，`bool` 是类型不对而不是 1。
    """
    if raw is None:
        return DEFAULT_TEAM_MAX_MEMBERS
    value = raw.get("max_members", DEFAULT_TEAM_MAX_MEMBERS)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return _invalid("[team] max_members 必须是正整数")
    return value


def build_team_question_routing(raw: Mapping[str, Any] | None) -> str | ConfigFailure:
    """`[team] question_routing` → 成员问题的分流档（S3-B）：`lead` / `human` / `off`。

    缺省 `lead`：成员的问题进 Lead 的收件箱，能决就由 Lead 用 `answer_question` 作答；
    `human` 一律上人（宿主直接把问题投给根会话的问答门，不问 Lead 模型）；
    `off` 关闭通道，成员的 `ask_lead` 不挂起、立刻以 `QUESTION_UNAVAILABLE` 收尾。
    三档是闭集：别的值不是「运行期再说」，是配置失败。
    """
    if raw is None:
        return "lead"
    value = raw.get("question_routing", "lead")
    if not isinstance(value, str) or value not in TEAM_QUESTION_ROUTINGS:
        return _invalid(
            f"[team] question_routing 只接受 {_names_joined(TEAM_QUESTION_ROUTINGS)}，收到 {value}"
        )
    return value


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
    schedule: ScheduleIntegration | None = None,
) -> ToolRegistry | ConfigFailure:
    """内置定义；`None` 是全开，给了白名单就按内置顺序筛。

    白名单里的未知名是一条配置失败：工具表不会悄悄少一个，也不会悄悄多一个。
    `subagent` 是 `[subagent]` 节：给了就编译成 preset 表并挂到 `subagent` 工具上；
    装配路径可以传已构建的 `subagent_policy`，两条路径共享同一份 `_known_tools`。
    `recall_enabled` 只控制 `recall` 是否进目录：关闭时白名单与 preset 引用它都是
    `UNKNOWN_TOOL_NAME`。`schedule` 同理控制六个 `schedule_*` 是否进目录。
    `capabilities` 为 None 时不裁宿主工具；装配路径传入口声明的集合。
    """
    policy = subagent_policy
    if policy is None and subagent is not None:
        parsed = build_subagent_policy(
            subagent, skills, recall_enabled=recall_enabled, schedule=schedule
        )
        if isinstance(parsed, ConfigFailure):
            return parsed
        policy = parsed

    definitions = _catalog(skills, presets=policy, recall_enabled=recall_enabled, schedule=schedule)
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
