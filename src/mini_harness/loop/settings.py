"""一次 session 的设置：`session/start.payload` 由它派生，同一事实只写一遍。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from mini_harness.context import budget as context_budget
from mini_harness.goals import GoalPolicy
from mini_harness.skills import Skill

DEFAULT_COMPACTION_THRESHOLD_RATIO = context_budget.DEFAULT_COMPACTION_THRESHOLD_RATIO
DEFAULT_COMPACTION_HEADROOM_TOKENS = context_budget.DEFAULT_COMPACTION_HEADROOM_TOKENS
DEFAULT_COMPACTION_RETAIN_RATIO = context_budget.DEFAULT_COMPACTION_RETAIN_RATIO
DEFAULT_COMPACTION_RETAIN_TOKENS = context_budget.DEFAULT_COMPACTION_RETAIN_TOKENS

# 围栏的两条独立轴：设置对象带着它们，围栏模块消费它们。
SandboxLevel = Literal["read-only", "workspace-write", "danger-full-access"]
ApprovalMode = Literal["ask", "auto"]
ReasoningEffort = Literal["off", "low", "high", "max"]

# 词表在运行期也要有一份：`--sandbox` / `--approval` 的 choices 与配置文件读进来的值都判这一份。
SANDBOX_LEVELS: tuple[SandboxLevel, ...] = ("read-only", "workspace-write", "danger-full-access")
APPROVAL_MODES: tuple[ApprovalMode, ...] = ("ask", "auto")

# 窗口预算的默认值只写在这里：CLI 的 `--window` / `--reserve` 默认值取自同一份。
DEFAULT_WINDOW = 128000
DEFAULT_RESERVE = 8192

# 内置默认只住在这一处：CLI 的 flag 默认是 `None` 哨兵，配置文件也没写时才落到这一份。
# provider 的内置默认由环境决定（ADR-0027）：`MINIHNS_API_KEY` 已设且非空时是 `openai`，
# 否则是 `mock`。
DEFAULT_PROVIDER = "mock"
DEFAULT_PROVIDER_KEY_ENV = "MINIHNS_API_KEY"
DEFAULT_MAX_STEPS = 8
# 同时在世的成员数缺省上限（S3-C1）：与 `session.delegation.MAX_MEMBERS` 同值，配置层用
# 它做 `[team] max_members` 的缺省。字面量放在这里是为了不让 loop 反向导入 session。
DEFAULT_TEAM_MAX_MEMBERS = 8
DEFAULT_SANDBOX: SandboxLevel = "workspace-write"
DEFAULT_APPROVAL: ApprovalMode = "ask"
# 工具联网权限：默认开启；关闭时网络类工具在派发前被拒（NETWORK_DISABLED）。
DEFAULT_NETWORK_ACCESS = True
DEFAULT_APPEND_SYSTEM_PROMPT = ""
REASONING_EFFORTS: tuple[ReasoningEffort, ...] = ("off", "low", "high", "max")
DEFAULT_REASONING_EFFORT: ReasoningEffort = "high"

# provider 名字是「端点预设名」，不是适配器名（ADR-0027）：`openai` 与 `deepseek` 都由
# openai 兼容适配器执行，差别只在这三项默认。表里只有环境变量的名字，没有任何密钥的值；
# `None` 就是「这一项没有默认」，缺它要在 session 开始之前当场失败。
PROVIDER_NAMES: tuple[str, ...] = ("mock", "openai", "deepseek", "openrouter")


@dataclass(frozen=True)
class ProviderPreset:
    """一个 provider 名字对应的三项端点默认。"""

    base_url: str | None
    model: str | None
    api_key_env: str | None


PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "mock": ProviderPreset(None, None, None),
    "openai": ProviderPreset("https://api.openai.com/v1", None, DEFAULT_PROVIDER_KEY_ENV),
    "deepseek": ProviderPreset("https://api.deepseek.com", "deepseek-chat", "DEEPSEEK_API_KEY"),
    # 功能验证与调优的默认端点（docs/reference/verification-endpoint.md）。
    "openrouter": ProviderPreset(
        "https://openrouter.ai/api/v1", "qwen/qwen4-35b-a3b", "OPENROUTER_API_KEY"
    ),
}


@dataclass(frozen=True)
class ProviderEndpoint:
    """openai 兼容端点的三条事实：地址、模型名、密钥环境变量的名字。

    它记的是环境变量的名字，不是它的值；`None`（没有这个对象）就是「本次运行没有端点」。
    """

    base_url: str
    model: str
    api_key_env: str


@dataclass(frozen=True)
class TeamBudget:
    """`[team.budget]` 节：根/团队一次运行的三条上限（C-08 / D11）。

    `0` 表示该维度关闭（缺省三个都是 `0`），因此「没配这一节」与「配成全 0」同义：
    关闭时步末的预算判定整段不执行，行为与加这个机制之前逐点等价。
    成员数上限**不在**这里：它是 `MAX_MEMBERS`（C-06），部署改不了。
    """

    max_tokens: int = 0
    max_wall_seconds: int = 0
    max_steps: int = 0

    @property
    def enabled(self) -> bool:
        """三个维度全关时为假；调用点据此跳过整段预算判定。"""
        return self.max_tokens > 0 or self.max_wall_seconds > 0 or self.max_steps > 0


@dataclass(frozen=True)
class SessionSettings:
    """一次运行的全部设置（不含 prompt：prompt 是这一轮的内容，不是设置）。"""

    workspace: Path
    provider_name: str
    max_steps: int
    sandbox: SandboxLevel = "workspace-write"
    approval: ApprovalMode = "ask"
    # OS 写拒绝的会话级开关（m15b）：默认关；开启时 `bash` 在执行层额外受 OS 约束。
    os_write_deny: bool = False
    # 工具联网权限：默认开启；关闭时声明 `requires_network` 的工具在派发前被拒。
    network_access: bool = DEFAULT_NETWORK_ACCESS
    # 发现根（default-session-workspace）：技能项目两级根与 `AGENTS.md` 项目契约锚这里，
    # 与围栏根 `workspace` 分离；`None` 表示与 `workspace` 重合（显式 workspace 时逐点同旧）。
    discovery_workspace: Path | None = None
    append_system_prompt: str = ""
    reasoning_effort: ReasoningEffort = DEFAULT_REASONING_EFFORT
    # 窗口预算的两个参数（不变量 D）：`--window` 与 `--reserve`。
    window: int = DEFAULT_WINDOW
    reserve: int = DEFAULT_RESERVE
    # 压缩参数：默认值保持 DSH 的形状；ratio/tokens 由配置给出。
    compaction_threshold_ratio: float = DEFAULT_COMPACTION_THRESHOLD_RATIO
    compaction_headroom_tokens: int = DEFAULT_COMPACTION_HEADROOM_TOKENS
    compaction_retain_ratio: float = DEFAULT_COMPACTION_RETAIN_RATIO
    compaction_retain_tokens: int = DEFAULT_COMPACTION_RETAIN_TOKENS
    # 端点三条结伴出现：payload 里那三个字段由这一个对象派生。
    endpoint: ProviderEndpoint | None = None
    # 密钥文件路径（`--api-key-file`）：会话内切换模型时按同一条再解析一次密钥。
    api_key_file: str | None = None
    # 视觉能力（composer-attachments-vision）：人工声明的布尔位；`False` 时图片只留稳定占位行。
    vision: bool = False
    # mock 的 fixture 路径：只给 `model/request.fixture` 与 resume 取，不进 `session/start`。
    fixture: str | None = None
    # 出口是启动期事实（ADR-0006）：会话内切模型沿用同一条代理，请求体不能改它。
    proxy: str | None = None
    # 平台事实（ADR-0029）：由入口填，`session/start` 原样写下去；`None` 就是「这次没有这份事实」。
    platform: dict[str, str] | None = None
    # 委派关系（M12）：根会话是 depth 0 且没有父；子会话由 subagent 工具填这三项。
    depth: int = 0
    parent_session_id: str | None = None
    parent_tool_call_id: str | None = None
    # 子会话由哪一档部署 preset 创建（没选 preset 时是 None）；进子 session/start.payload。
    subagent_preset: str | None = None
    # 选中的 preset 的 persona（M14）：进子 session/start.payload 与受保护头部。
    preset_persona: str | None = None
    # 装配期发现的技能清单（M14）：只放清单，正文按需由 `skill` 工具读。
    skills: tuple[Skill, ...] = ()
    # 发现是否完整；根目录扫不动时为 False（skill-invocation-policy）。
    skills_complete: bool = True
    # 本次入口声明的宿主能力（host-tool-gating）：进 `session/start.payload.capabilities`，
    # 也决定 `present` / `ask_user` 是否注册。空集合是 headless 面。
    capabilities: frozenset[str] = frozenset()
    # 目标轮次策略（M13）：`[goal]` 节的三键，工具与驱动共用。
    goal: GoalPolicy = field(default_factory=GoalPolicy)
    # 团队预算（C-08）：`[team.budget]` 节的三条上限；缺省全关。
    team_budget: TeamBudget = field(default_factory=TeamBudget)
    # 成员的空闲上限（BL-03）：`[team] idle_timeout_seconds`，`0`（默认）= 关闭；不进 payload。
    team_idle_seconds: float = 0.0
    # 同时在世的成员数上限（S3-C1）：`[team] max_members`，不进 payload。只由宿主在成员
    # resume 时读 Lead 的这份值；派发路径仍用委派额度（`MAX_MEMBERS`）。
    team_max_members: int = DEFAULT_TEAM_MAX_MEMBERS
    # Team 面（C-07 / D2）：`[team] enabled` 或显式请求才把通道与四件套挂到会话上。
    # 缺省关——Team 是 opt-in 的 preset，不是所有宿主会话的默认能力。
    team_enabled: bool = False
    # 成员问题的分流档（S3-B）：`lead` 由 Lead 自决 / `human` 一律上人 / `off` 关闭。
    # 只由 Lead 的 `[team] question_routing` 决定：成员提问时读的是它所属根会话的这份值。
    team_question_routing: str = "lead"
    # 成员名字（C-10）：只由 `team_spawn` 填，进程内、不进 `session/start`。
    # 非空表示这条子会话是成员：轮收尾后停在 idle 等消息，而不是直接收会话。
    team_member_name: str | None = None
