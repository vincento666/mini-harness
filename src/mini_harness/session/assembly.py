"""装配：把「请求 + 环境」塌成一次会话的材料（H1 design D2）。

`run` / `chat` / `serve` / `host` 四个入口共用这一条路。它只回答两件事：材料齐了（`Prepared`），
或者在哪一步失败（`Failure`）。失败是结果不是异常（不变量 B）；所有失败都在 `EventLog.start`
之前，调用方把 `Failure` 映射成 stderr 与退出码，或映射成宿主层的 400 JSON。
"""

from __future__ import annotations

import os
import uuid
from argparse import Namespace
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path
from typing import Any, Literal

from mini_harness.attachments import read_from_root
from mini_harness.components import SessionComponents, compose_components
from mini_harness.config import (
    ConfigFailure,
    TeamPresetCatalog,
    build_goal_policy,
    build_memory_options,
    build_registry,
    build_schedule_integration,
    build_subagent_policy,
    build_team_budget,
    build_team_enabled,
    build_team_idle_timeout,
    build_team_max_members,
    build_team_presets,
    build_team_question_routing,
    discover_config,
    layer_settings,
    load_config,
)
from mini_harness.context.budget import pressure_budget
from mini_harness.credentials import CredentialFailure, Credentials, detect_keychain
from mini_harness.events import EventLog, LogReadFailure, LogWriteFailure, read_events
from mini_harness.loop import (
    APPROVAL_MODES,
    ENTRY_RUN,
    PROVIDER_NAMES,
    REASONING_EFFORTS,
    SANDBOX_LEVELS,
    ProviderEndpoint,
    SessionEntry,
    SessionSettings,
    capabilities_for_entry,
)
from mini_harness.loop.settings import ApprovalMode, ReasoningEffort
from mini_harness.memory import default_memory_store
from mini_harness.provider import FixtureLoadFailure, load_fixture_provider
from mini_harness.provider.contract import Provider
from mini_harness.provider.openai_compat import (
    OpenAICompatProvider,
    validate_base_url,
    validate_proxy,
)
from mini_harness.skill_providers import FilesystemProvider, FilesystemSkillCatalog, SkillRegistry
from mini_harness.skills import load_skill_toggles
from mini_harness.tools.bash_tools import platform_facts
from mini_harness.tools.command_runner import SandboxUnavailable
from mini_harness.tools.write_deny import (
    WriteDenyProvider,
    write_deny_provider_for,
)

EXIT_INTERNAL_ERROR = 1
EXIT_INVALID_ARGUMENT = 2


@dataclass(frozen=True)
class AssemblyRequest:
    """一次装配的输入：CLI flag 或宿主请求体，还没有经过层叠与校验。

    哨兵一律是 `None`：`None` 是「这一层没给」，与「显式给了内置默认值」是两层不同的事实。
    `auto_approve` 是 CLI 的 `--yes`；宿主用请求体的 `approval: "auto"` 走同一条判定。
    """

    workspace: str | None = None
    config: str | None = None
    session_dir: str | None = None
    provider: str | None = None
    fixture: str | None = None
    base_url: str | None = None
    model: str | None = None
    api_key_env: str | None = None
    # 密钥文件（`--api-key-file`）：`None` 是没给，落到 `$MINIHNS_HOME/.env`；显式给了就必须能读。
    api_key_file: str | None = None
    # 显式 HTTP 代理（`add-http-proxy`）：`None` 是直连，与加这个字段之前一致。
    proxy: str | None = None
    max_steps: int | None = None
    window: int | None = None
    reserve: int | None = None
    append_system_prompt: str | None = None
    sandbox: str | None = None
    approval: str | None = None
    # 只由配置文件给（CLI 没有 flag）；跨重启 resume 从日志恢复它的唯一通路。
    reasoning_effort: str | None = None
    auto_approve: bool = False
    resume: str | None = None
    # OS 写拒绝开关（m15b）：CLI 的 `--os-write-deny`，默认关。
    os_write_deny: bool = False
    # 工具联网权限：`None` 是「这一层没给」，落到配置文件或内置默认（开）。
    network_access: bool | None = None
    # Team 面（C-07 / D2）：`None` 是「这一层没给」，落到 `[team] enabled`（缺省关）。
    # 置 True 的会话才挂通道与四个 Team 工具；宿主测试与造场脚本走这一条。
    # 字段名不能叫 `team`——那是配置层的节名，`layer_settings` 按属性名取值会撞车。
    team_enabled: bool | None = None
    # 视觉能力（composer-attachments-vision）：`None` 是「这一层没给」，落到配置文件或 `False`。
    vision: bool | None = None


def request_from_args(args: Namespace, *, auto_approve: bool = False) -> AssemblyRequest:
    """CLI 与 host 的 argparse 命名空间到装配请求：只搬字段，不做判断。

    `auto_approve` 只给 CLI 的 `--yes`；host 用请求体的 `approval: "auto"`，不从这里放行。
    """
    return AssemblyRequest(
        workspace=args.workspace,
        config=args.config,
        session_dir=args.session_dir,
        provider=args.provider,
        fixture=args.fixture,
        base_url=args.base_url,
        model=args.model,
        api_key_env=args.api_key_env,
        api_key_file=getattr(args, "api_key_file", None),
        proxy=getattr(args, "proxy", None),
        max_steps=args.max_steps,
        window=args.window,
        reserve=args.reserve,
        append_system_prompt=args.append_system_prompt,
        sandbox=args.sandbox,
        approval=None,
        reasoning_effort=getattr(args, "reasoning_effort", None),
        auto_approve=auto_approve,
        resume=getattr(args, "resume", None),
        os_write_deny=getattr(args, "os_write_deny", False),
        network_access=getattr(args, "network_access", None),
    )


@dataclass(frozen=True)
class Prepared:
    """装配好的会话材料：provider、有效设置、日志、工具表。"""

    provider: Provider
    settings: SessionSettings
    log: EventLog
    components: SessionComponents
    resumed: bool = False


@dataclass(frozen=True)
class Failure:
    """装配路上的失败：码、面向人的 detail、CLI 退出码。

    宿主层只读 `code` 与 `detail`；`exit_code` 是 CLI 的映射，不是宿主的状态码。
    """

    code: str
    detail: str
    exit_code: int


ProviderBuildKind = Literal["invalid", "unavailable"]


@dataclass(frozen=True)
class ProviderBuildFailure:
    """建 provider 的两类失败：形状不对（`invalid`）与模型不可用（`unavailable`）。

    装配层把两类都映射成 `INVALID_ARGUMENT`（既有口径不变）；会话内切换把 `unavailable`
    映射成 `MODEL_UNAVAILABLE`（host-api「会话内模型选择端点」）。
    """

    kind: ProviderBuildKind
    code: str
    detail: str


def build_provider(
    provider_name: str,
    *,
    base_url: str | None,
    model: str | None,
    api_key_env: str | None,
    proxy: str | None,
    reasoning_effort: ReasoningEffort | None,
    fixture: str | None,
    environ: Mapping[str, str],
    vision: bool = False,
    attachment_root: Path | None = None,
    api_key_file: str | None = None,
) -> tuple[Provider, ProviderEndpoint | None] | ProviderBuildFailure:
    """按解析好的值建一个 provider：装配期与会话内切换共用这一条（design §2）。

    `provider_name` 的词表判定由调用方做（装配期在更早处判过，切换期自己判）。
    `vision` 与 `attachment_root` 只对 openai 兼容适配器有意义：mock 不回图，也不读附件。
    `attachment_root` 在这一层换成「按 id 读字节」的能力注入 provider：存储布局只有
    `attachments` 一处真源，provider 不依赖它（依赖方向只允许 events 与 contracts）。
    """
    if provider_name != "mock":
        if fixture is not None:
            return ProviderBuildFailure(
                "invalid", "INVALID_ARGUMENT", f"--provider {provider_name} 不使用 --fixture"
            )
        if base_url is None or api_key_env is None:
            return ProviderBuildFailure(
                "unavailable",
                "INVALID_ARGUMENT",
                f"--provider {provider_name} 缺少 base_url 或 api_key_env",
            )
        invalid = validate_base_url(base_url)
        if invalid is not None:
            return ProviderBuildFailure("invalid", "INVALID_ARGUMENT", invalid)
        # 代理的形状也在装配期判掉（design D4）：坏值不该先建日志、先花钱再报错。
        if proxy is not None:
            invalid_proxy = validate_proxy(proxy)
            if invalid_proxy is not None:
                return ProviderBuildFailure("invalid", "INVALID_ARGUMENT", invalid_proxy)
        # 密钥是装配的必需项：三层里都没有、或受管文件坏了，都在这里当场失败，一个请求都不发。
        credentials = Credentials(
            environ=environ, api_key_file=api_key_file, keychain=detect_keychain()
        )
        resolved = credentials.resolve(api_key_env)
        if isinstance(resolved, CredentialFailure):
            return ProviderBuildFailure("invalid", resolved.code, resolved.detail)
        if resolved is None:
            return ProviderBuildFailure(
                "unavailable",
                "INVALID_ARGUMENT",
                f"环境变量 {api_key_env} 未设置或为空：--provider {provider_name} 需要密钥"
                f"（已查继承环境、受管凭据文件 {credentials.path}、"
                f"密钥文件 {credentials.env_path}）",
            )
        if model is None:
            return ProviderBuildFailure(
                "unavailable",
                "INVALID_ARGUMENT",
                f"--provider {provider_name} 需要 --model：{provider_name} 预设不给 model 默认",
            )

        def current_key() -> str | None:
            """每次请求重新解析（F4）：已建会话也换 key；解析不到就不带 Authorization。"""
            value = credentials.resolve(api_key_env)
            return value if isinstance(value, str) else None

        endpoint = ProviderEndpoint(base_url=base_url, model=model, api_key_env=api_key_env)
        read_attachment = (
            None if attachment_root is None else partial(read_from_root, attachment_root)
        )
        provider = OpenAICompatProvider(
            base_url=endpoint.base_url,
            model=endpoint.model,
            api_key=current_key,
            proxy=proxy,
            reasoning_effort=reasoning_effort,
            # 强度的线上形态按 provider 分流：`off` 在 DeepSeek / OpenRouter 上要发 `none`。
            provider_name=provider_name,
            vision=vision,
            read_attachment=read_attachment,
        )
        return provider, endpoint
    if fixture is None:
        return ProviderBuildFailure(
            "unavailable",
            "INVALID_ARGUMENT",
            "--provider mock 需要 --fixture 指向 JSON 数组",
        )
    loaded = load_fixture_provider(Path(fixture))
    if isinstance(loaded, FixtureLoadFailure):
        return ProviderBuildFailure("invalid", loaded.code, loaded.detail)
    return loaded, None


def _session_dir(value: str | None) -> Path:
    if value is not None:
        return Path(value)
    return Path.cwd() / "sessions"


# 用户目录：`MINIHNS_HOME` 未设时与契约/技能同一处默认（`~/.mini-harness`）。
HOME_ENV = "MINIHNS_HOME"
HOME_DIR = ".mini-harness"


def default_workspace(session_id: str, environ: Mapping[str, str]) -> Path:
    """默认工作区：用户目录下的会话专属子目录（本 change 的核心默认值）。"""
    raw = environ.get(HOME_ENV)
    home = Path(raw) if raw else Path.home() / HOME_DIR
    return home / "workspaces" / session_id


def _workspace_from_log(session_dir: Path, session_id: str) -> Path | Failure:
    """resume：从 `session/start.workspace` 读回工作区（显式 `--workspace` 优先，不走到这里）。

    缺字段按「没给工作区」处理（不做 schema 迁移）；目录被人删掉时报 `WORKSPACE_MISSING`，
    不静默重建——否则人会以为产物还在。
    """
    records = read_events(session_dir / f"{session_id}.jsonl")
    if isinstance(records, LogReadFailure):
        # 日志本身的问题沿用既有码与退出码（`LOG_NOT_FOUND` 等），不在这里改口径。
        return Failure(records.code, records.detail, EXIT_INTERNAL_ERROR)
    start = next((record for record in records if record.type == "session/start"), None)
    raw = start.payload.get("workspace") if start is not None else None
    if not isinstance(raw, str) or not raw:
        return Failure(
            "INVALID_ARGUMENT",
            "日志里没有 session/start.workspace，无法恢复默认工作区：请显式给 --workspace",
            EXIT_INVALID_ARGUMENT,
        )
    workspace = Path(raw)
    if not workspace.is_dir():
        return Failure(
            "WORKSPACE_MISSING",
            f"恢复的工作区不存在：{workspace}（目录被删时不静默重建，请显式给 --workspace）",
            EXIT_INTERNAL_ERROR,
        )
    return workspace


def _resolve_workspace(
    request: AssemblyRequest, layered: Any, session_id: str, environ: Mapping[str, str]
) -> Path | Failure:
    """围栏根：显式 workspace 走旧逻辑；resume 读日志；否则落到会话专属目录并创建。"""
    if layered.workspace is not None:
        # 显式给时逐点同旧：绝对化，不自动创建。
        return Path(os.path.abspath(layered.workspace))
    if request.resume is not None:
        return _workspace_from_log(_session_dir(layered.session_dir), request.resume)
    workspace = default_workspace(session_id, environ)
    try:
        workspace.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return Failure(
            "INVALID_ARGUMENT",
            f"默认工作区无法创建：{workspace}: {exc}",
            EXIT_INVALID_ARGUMENT,
        )
    return workspace


def assemble(
    request: AssemblyRequest,
    environ: Mapping[str, str],
    *,
    entry: SessionEntry = ENTRY_RUN,
    allow_danger_full_access: bool = True,
    allow_auto_approval: bool = True,
    write_deny_provider: WriteDenyProvider | None = None,
    attachment_root: Path | None = None,
) -> Prepared | Failure:
    """参数校验 → 配置层叠 → 装配 → 开日志。

    校验顺序固定：配置 → 窗口 → 工具 → provider/密钥 → 开日志。任何一步失败都不建日志。
    `allow_*` 两个开关是宿主的服务器级许可：CLI 默认全允许（flag 本身就是显式选择），
    host 从 `--allow-danger-full-access` / `--allow-auto-approval` 传进来。
    """
    # 配置文件发现用的工作区是「`--workspace` 或当前目录」这一层，不来自配置文件（design D7）。
    discovery_workspace = Path(request.workspace) if request.workspace is not None else Path.cwd()
    config: dict[str, Any] = {}
    config_path = discover_config(discovery_workspace, request.config)
    if config_path is not None:
        loaded_config = load_config(config_path)
        if isinstance(loaded_config, ConfigFailure):
            return Failure("INVALID_ARGUMENT", loaded_config.detail, EXIT_INVALID_ARGUMENT)
        config = loaded_config
    # 三层塌成一份有效设置：之后的校验与装配只认这一份。`layer_settings` 的入参是
    # 「一层可选字段的袋子」，请求体与 argparse 的 Namespace 同形。
    layered = layer_settings(Namespace(**asdict(request)), config, environ)
    max_steps = layered.max_steps
    provider_name = layered.provider
    if max_steps < 1:
        return Failure(
            "INVALID_ARGUMENT", f"--max-steps 至少为 1，收到 {max_steps}", EXIT_INVALID_ARGUMENT
        )
    # 压缩参数的取值域在 session 开始之前判掉（context-budget）。
    for name, value in (
        ("compaction_threshold_ratio", layered.compaction_threshold_ratio),
        ("compaction_retain_ratio", layered.compaction_retain_ratio),
    ):
        if not (0 < value <= 1):
            return Failure(
                "INVALID_ARGUMENT",
                f"{name} 必须在 (0, 1] 内，收到 {value}",
                EXIT_INVALID_ARGUMENT,
            )
    for name, value in (
        ("compaction_headroom_tokens", layered.compaction_headroom_tokens),
        ("compaction_retain_tokens", layered.compaction_retain_tokens),
    ):
        if value < 0:
            return Failure(
                "INVALID_ARGUMENT", f"{name} 至少为 0，收到 {value}", EXIT_INVALID_ARGUMENT
            )
    goal_policy = build_goal_policy(layered.goal)
    if isinstance(goal_policy, ConfigFailure):
        return Failure("INVALID_ARGUMENT", goal_policy.detail, EXIT_INVALID_ARGUMENT)
    memory_options = build_memory_options(layered.memory)
    if isinstance(memory_options, ConfigFailure):
        return Failure("INVALID_ARGUMENT", memory_options.detail, EXIT_INVALID_ARGUMENT)
    # 日程集成开关（`[integrations.schedule]`）：同时门控六个 `schedule_*` 工具与宿主
    # `/schedule/*` 代理；关闭时 url / timeout 照样校验形状（已裁 P-1..P-4，2026-12-30）。
    schedule_integration = build_schedule_integration(layered.integrations)
    if isinstance(schedule_integration, ConfigFailure):
        return Failure("INVALID_ARGUMENT", schedule_integration.detail, EXIT_INVALID_ARGUMENT)
    team_budget = build_team_budget(layered.team)
    if isinstance(team_budget, ConfigFailure):
        return Failure("INVALID_ARGUMENT", team_budget.detail, EXIT_INVALID_ARGUMENT)
    team_idle = build_team_idle_timeout(layered.team)
    if isinstance(team_idle, ConfigFailure):
        return Failure("INVALID_ARGUMENT", team_idle.detail, EXIT_INVALID_ARGUMENT)
    team_max_members = build_team_max_members(layered.team)
    if isinstance(team_max_members, ConfigFailure):
        return Failure("INVALID_ARGUMENT", team_max_members.detail, EXIT_INVALID_ARGUMENT)
    team_routing = build_team_question_routing(layered.team)
    if isinstance(team_routing, ConfigFailure):
        return Failure("INVALID_ARGUMENT", team_routing.detail, EXIT_INVALID_ARGUMENT)
    team_enabled = build_team_enabled(layered.team)
    if isinstance(team_enabled, ConfigFailure):
        return Failure("INVALID_ARGUMENT", team_enabled.detail, EXIT_INVALID_ARGUMENT)
    if request.team_enabled is not None:
        team_enabled = request.team_enabled
    if provider_name not in PROVIDER_NAMES:
        return Failure(
            "UNKNOWN_PROVIDER",
            f"--provider 只接受 {' / '.join(PROVIDER_NAMES)}，收到 {provider_name}",
            EXIT_INVALID_ARGUMENT,
        )
    # 围栏两条轴的取值词表由围栏规定：配置文件写错档位不是「运行期再说」，是参数错误。
    for key, level, allowed in (
        ("sandbox", layered.sandbox, SANDBOX_LEVELS),
        ("approval", layered.approval, APPROVAL_MODES),
    ):
        if level not in allowed:
            return Failure(
                "INVALID_ARGUMENT",
                f"{key} 只接受 {' / '.join(allowed)}，收到 {level}",
                EXIT_INVALID_ARGUMENT,
            )
    if layered.reasoning_effort not in REASONING_EFFORTS:
        return Failure(
            "UNSUPPORTED_REASONING_EFFORT",
            f"reasoning_effort 只接受 {' / '.join(REASONING_EFFORTS)}，"
            f"收到 {layered.reasoning_effort}",
            EXIT_INVALID_ARGUMENT,
        )
    # 宿主层的服务器级许可：只有服务器启动时显式给了，才允许请求体里的这两档。
    if layered.sandbox == "danger-full-access" and not allow_danger_full_access:
        return Failure(
            "INVALID_ARGUMENT",
            "danger-full-access 需要服务器启动时显式给 --allow-danger-full-access",
            EXIT_INVALID_ARGUMENT,
        )
    approval: ApprovalMode = "auto" if request.auto_approve else layered.approval
    if approval == "auto" and not allow_auto_approval:
        return Failure(
            "INVALID_ARGUMENT",
            "approval: auto 需要服务器启动时显式给 --allow-auto-approval",
            EXIT_INVALID_ARGUMENT,
        )
    # 窗口预算的两个参数在 session 开始之前判掉：非法取值不产生日志（context-budget 规格）。
    for flag, value in (("--window", layered.window), ("--reserve", layered.reserve)):
        if value < 1:
            return Failure(
                "INVALID_ARGUMENT", f"{flag} 至少为 1，收到 {value}", EXIT_INVALID_ARGUMENT
            )
    # 压力预算 `W - O` 非正时没有任何装得下的上下文：照 DSH 这是配置解析期的错误，
    # 不是运行期才发现的溢出（ADR-0019）。触发线为 0 不是配置错误——它只意味着每次装配
    # 都尝试压缩，装得下的读数照样跑完。
    if pressure_budget(layered.window, layered.reserve) <= 0:
        return Failure(
            "INVALID_ARGUMENT",
            f"--window {layered.window} 减去 --reserve {layered.reserve} 之后没有压力预算",
            EXIT_INVALID_ARGUMENT,
        )

    # 会话 id 先于工作区生成：默认工作区的路径里含它（design D1）。resume 沿用日志里的 id。
    session_id = request.resume or uuid.uuid4().hex
    # 围栏根：显式 workspace 逐点同旧；resume 读回日志值；否则是会话专属目录（本 change）。
    resolved = _resolve_workspace(request, layered, session_id, environ)
    if isinstance(resolved, Failure):
        return resolved
    workspace = resolved
    # 发现根：`mini.config.toml` / 技能项目两级根 / `AGENTS.md` 项目契约锚**启动目录**
    # （显式 workspace 时为它），与围栏根分离——默认模式下从项目根启动仍带着项目的技能与契约。
    discovery_workspace = (
        Path(os.path.abspath(layered.workspace)) if layered.workspace is not None else Path.cwd()
    )
    # 全局 provider + 分层技能目录：目录消息、命令面与 tool 都从组件快照取。
    # 启用开关（`~/.mini-harness/skills.json`）在目录组件里过滤，装配期读一次。
    skill_catalog = FilesystemSkillCatalog(
        SkillRegistry(FilesystemProvider.global_roots(discovery_workspace, environ)),
        disabled=load_skill_toggles(environ).disabled,
    )
    discovery = skill_catalog.snapshot()
    skills = discovery.skills
    # 工具表从装配来：内置定义按配置的白名单筛，未知名与别的配置失败同形；
    # 再按入口声明的宿主能力裁掉 present / ask_user（host-tool-gating）。
    capabilities = capabilities_for_entry(entry)
    # 成员 preset 的规范源（O1）：`[team.presets.*]`；没有这张表时特性关闭、行为逐点同 C-10。
    # `legacy` 是 D1 的迁移窗口（ADR-0079）：v2 优先，v1 只补白名单内的缺口并告警 deprecated。
    team_table = build_team_presets(
        layered.team,
        skills,
        recall_enabled=memory_options.recall,
        # 成员模型在 mock 下无处生效：装配期就拒，不等派发期（D4）。
        provider=provider_name,
        legacy=layered.subagent,
        schedule=schedule_integration,
    )
    if isinstance(team_table, ConfigFailure):
        return Failure("INVALID_ARGUMENT", team_table.detail, EXIT_INVALID_ARGUMENT)
    # 一个 Lead 会话一份 catalog：重载在派生门懒检查，授权集合取装配那一刻的 id 集合。
    team_catalog: TeamPresetCatalog | None = None
    if team_table is not None and config_path is not None:
        team_catalog = TeamPresetCatalog(
            config_path,
            allowed=team_table.ids(),
            table=team_table,
            skills=skills,
            recall_enabled=memory_options.recall,
            provider=provider_name,
            schedule=schedule_integration,
        )
    subagent_policy = build_subagent_policy(
        layered.subagent,
        skills,
        recall_enabled=memory_options.recall,
        team_presets=team_catalog,
        schedule=schedule_integration,
    )
    if isinstance(subagent_policy, ConfigFailure):
        return Failure("INVALID_ARGUMENT", subagent_policy.detail, EXIT_INVALID_ARGUMENT)
    registry = build_registry(
        layered.tools,
        skills=skills,
        subagent_policy=subagent_policy,
        recall_enabled=memory_options.recall,
        capabilities=capabilities,
        schedule=schedule_integration,
    )
    if isinstance(registry, ConfigFailure):
        return Failure("INVALID_ARGUMENT", registry.detail, EXIT_INVALID_ARGUMENT)

    # 建 provider 的一条路：装配期与会话内切换共用（design §2）。密钥只从 `api_key_env`
    # 指定的名字解析（继承 env > 受管凭据文件 > 密钥文件），它不进 argv、不进日志、不进 payload。
    # 显式 `--api-key-file` 读不出是装配期失败：先于日志、先于任何请求判掉。
    key_file_failure = Credentials(
        environ=environ, api_key_file=request.api_key_file
    ).check_key_file()
    if key_file_failure is not None:
        return Failure(key_file_failure.code, key_file_failure.detail, EXIT_INVALID_ARGUMENT)
    built = build_provider(
        provider_name,
        base_url=layered.base_url,
        model=layered.model,
        api_key_env=layered.api_key_env,
        proxy=layered.proxy,
        reasoning_effort=layered.reasoning_effort,
        fixture=request.fixture,
        environ=environ,
        vision=layered.vision,
        attachment_root=attachment_root,
        api_key_file=request.api_key_file,
    )
    if isinstance(built, ProviderBuildFailure):
        return Failure(built.code, built.detail, EXIT_INVALID_ARGUMENT)
    provider, endpoint = built

    # OS 写拒绝（m15b）：开关是启动期事实，探针失败在建日志之前 fail closed；
    # 宿主启动时已探过的 provider 从这里传进来，装配期不重复探。
    active_write_deny: WriteDenyProvider | None = None
    if layered.os_write_deny:
        active_write_deny = (
            write_deny_provider if write_deny_provider is not None else write_deny_provider_for()
        )
        try:
            active_write_deny.probe()
        except SandboxUnavailable as exc:
            return Failure("SANDBOX_UNAVAILABLE", str(exc), EXIT_INVALID_ARGUMENT)

    log = (
        EventLog.open(_session_dir(layered.session_dir), session_id)
        if request.resume is not None
        else EventLog.create(_session_dir(layered.session_dir), session_id)
    )
    if isinstance(log, LogWriteFailure):
        return Failure(log.code, log.detail, EXIT_INTERNAL_ERROR)

    settings = SessionSettings(
        workspace=workspace,
        discovery_workspace=discovery_workspace,
        provider_name=provider_name,
        max_steps=max_steps,
        sandbox=layered.sandbox,
        approval=approval,
        os_write_deny=layered.os_write_deny,
        network_access=layered.network_access,
        reasoning_effort=layered.reasoning_effort,
        append_system_prompt=layered.append_system_prompt,
        window=layered.window,
        reserve=layered.reserve,
        compaction_threshold_ratio=layered.compaction_threshold_ratio,
        compaction_headroom_tokens=layered.compaction_headroom_tokens,
        compaction_retain_ratio=layered.compaction_retain_ratio,
        compaction_retain_tokens=layered.compaction_retain_tokens,
        endpoint=endpoint,
        # 密钥文件路径是启动期事实：会话内切换模型时沿用同一条（`build_provider` 的入参）。
        api_key_file=request.api_key_file,
        vision=layered.vision,
        # mock 的 fixture 只给 `model/request.fixture` 与 resume 取，不进 session/start。
        fixture=request.fixture if provider_name == "mock" else None,
        proxy=layered.proxy,
        platform=platform_facts(),
        skills=skills,
        skills_complete=discovery.complete,
        capabilities=capabilities,
        goal=goal_policy,
        team_budget=team_budget,
        team_idle_seconds=team_idle,
        team_enabled=team_enabled,
        team_max_members=team_max_members,
        team_question_routing=team_routing,
    )
    return Prepared(
        provider=provider,
        settings=settings,
        log=log,
        components=compose_components(
            settings,
            registry=registry,
            memory=default_memory_store(
                workspace=settings.workspace,
                discovery_workspace=settings.discovery_workspace,
                environ=environ,
            ),
            skill=skill_catalog,
            subagent=subagent_policy,
            write_deny=active_write_deny,
        ),
        resumed=request.resume is not None,
    )
