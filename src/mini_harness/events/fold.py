"""从事件日志折叠出「当前算数的上下文」：纯函数，不写日志。"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

from mini_harness.events.record import EventRecord

SYSTEM_PROMPT = (
    "你是 mini-harness 的 agent。在一轮里先装配上下文，再调用工具或回答；"
    "工具失败也是结果，不是异常。"
    "回答用 GitHub 风格 Markdown。代码样本或多行代码片段必须放在三反引号围栏里，"
    "并尽量带语言标注（例如 ```python）；命令、路径、环境变量、代码标识符请用行内反引号包住；"
    "不要只写一行语言名来代替围栏。"
)

# goal 政策段：由 `session/start.goal_policy` 的版本号启用，`--append-system-prompt`
# 只能追加在它之后、覆盖不了它。文本按版本冻结——改文案必须新增版本，旧日志才能按
# 当时的文本重算（`context/assembled` 里存了完整 messages）。
#
# 文本里的续跑条件是 `loop/goal_driver.next_round` 的自然语言摘要，不是第二份判定：
# 那个函数才是唯一真源，这里只要求「不承诺无条件续跑」。改判定要回来看这段还准不准。
GOAL_POLICY_VERSION = "v3"
GOAL_POLICY_VERSIONS: dict[str, str] = {
    # v1：2026-11-25 首版。真实端点的会话日志按它重算，文本不可改——要继续留在表里。
    "v1": (
        "你在一个多轮循环里工作：一次输入开一轮，一轮由若干步组成，步数有上限。\n"
        "写满步数上限只是本轮结束，不是失败。若你有 create_goal 工具：目标为 active、"
        "已武装、还有轮次额度且没有待回答的问题时，结束本轮会自动开始下一目标轮；"
        "条件不满足时不会自动续跑。\n"
        "人输入开的轮不推进目标轮次；创建目标只是登记长任务，想分轮完成就在创建后结束本轮。\n"
        "真正完成时才调用 update_goal 标 complete；不要用文字宣告代替。"
    ),
    # v2：补停滞闸门、把完成声明收进工具条件句（两轴 review F3/F7）。
    "v2": (
        "你在一个多轮循环里工作：一次输入开一轮，一轮由若干步组成，步数有上限。\n"
        "写满步数上限只是本轮结束，不是失败。若你有 create_goal 工具：目标为 active、"
        "已武装、还有轮次额度、没有待回答的问题，且没有连续零动作触发停滞时，"
        "结束本轮会自动开始下一目标轮；条件不满足时不会自动续跑。\n"
        "人输入开的轮不推进目标轮次；创建目标只是登记长任务，想分轮完成就在创建后结束本轮。\n"
        "若你有 update_goal 工具：真正完成时才调用它标 complete，不要用文字宣告代替。"
    ),
    # v3：一句话任务也要能自己分轮——建目标那轮只做计划、每轮只推进一块、简单问答不建目标。
    # v1/v2 原文不可改：旧日志按版本号重算，改了就与 `context/assembled` 不一致。
    "v3": (
        "你在一个多轮循环里工作：一次输入开一轮，一轮由若干步组成，步数有上限。\n"
        "写满步数上限只是本轮结束，不是失败。若你有 create_goal 工具：目标为 active、"
        "已武装、还有轮次额度、没有待回答的问题，且没有连续零动作触发停滞时，"
        "结束本轮会自动开始下一目标轮；条件不满足时不会自动续跑。\n"
        "人输入开的轮不推进目标轮次；创建目标只是登记长任务，想分轮完成就在创建后结束本轮。\n"
        "若你有 create_goal 工具且手上的任务要写文件、改代码、跑命令验证或查多处资料——"
        "哪怕人只给了一句话，也别等人吩咐流程：第一步就建目标，objective 复述人要的结果；"
        "建目标的那一轮只做计划（用 todo 列出分轮步骤）就结束，不要在本轮写正式内容，"
        "正式内容从目标轮 1 开始。每个目标轮只推进一块可验收的工作，做完就停在轮边界，"
        "不要在一轮里把整个任务干完；每轮收尾用 todo 记一句进度。"
        "建完若发现一步就能收尾，当轮用 update_goal 标 complete。"
        "纯问答、寒暄或一步能做完的小改动不要建目标。\n"
        "若你有 update_goal 工具：真正完成时才调用它标 complete，不要用文字宣告代替。"
    ),
}

# 读方闭合的结果词：只出现在折叠出来的消息里，不在日志里。
# 名字与值一致，且与 `tools.registry.ToolOutcome` 里那个词是同一个字符串——
# 这里不 import 它，因为 `events` 不依赖 `tools`（依赖方向是工具读事件）。
TOOL_OUTCOME_UNKNOWN = "TOOL_OUTCOME_UNKNOWN"

# 摘要那次模型调用的标记值：它的回复不产出 assistant 消息，它的 `usage` 不参与预算校准。
PURPOSE_COMPACTION = "compaction"

# 不进遮蔽范围、也不进按 seq 区间折出的对话的两类事件（规格）。
PROTECTED_EVENT_TYPES: frozenset[str] = frozenset({"session/start", "compaction/summary"})

# 运行环境块（ADR-0029）：事实、本平台的命令建议、一句关于解码的说明。
# 建议只由记下来的 `shell` 推出，不看折叠那一刻所在机器的平台——否则同一份日志在两台机器上重放
# 会产出不同的头部，M5 的逐点重放判据就守不住了。
# 建议先给原生工具、再给这个平台的 shell 命令：2026-10-25 的 UAT 里，
# 模型先按描述用了 glob、又按这句用了 dir，然后自己把这一步撤回。
# 同一件事不能有两处说法（ADR-0030）。
_NATIVE_ADVICE = "列文件用 glob、搜内容用 grep、读文件用 read。"
_WINDOWS_SHELL_ADVICE = "真要跑 shell 命令时，用 dir / findstr / Get-Content。"
_POSIX_SHELL_ADVICE = "真要跑 shell 命令时，用 ls -R / tail。"
_DECODE_NOTE = "命令输出按 UTF-8 解码，不是合法 UTF-8 的字节会显示为替换字符。"


# 子代理的委派声明（M12，照 DSH 的 `subagent:delegation`）：权限范围固定、别重试被拒的操作、
# 把限制写进回复让父级去处理。它进受保护头部，不进任何一条用户消息。
DELEGATION_SCOPE_DECLARATION = (
    "你是被委派的子代理：权限范围在启动时已固定，不能在本会话里放宽——需要审批的操作会被自动拒绝。"
    "这个任务需要超出该范围的访问时，不要重试被拒绝的操作；把这个限制写进你的回复，"
    "让发起委派的代理去处理。"
)


# 计划提示段：由日志前缀里的 `plan/mode` 推导，不进 `session/start`，也不动工具目录。
# 版本位是必要机制：`/plan` 写 `plan/mode {"active": true, "policy": "v1"}`，缺该位的旧日志
# 折叠出与改动前逐字节相同的头部（否则 `replay` 会在旧日志上报 `REPLAY_MISMATCH`）。
# 文本按版本冻结——改文案必须新增版本，旧日志才能按当时的文本重算（同 goal 政策段）。
PLAN_POLICY_VERSION = "v1"
PLAN_POLICY_SECTIONS: dict[str, str] = {
    "v1": (
        "计划模式：这一轮只做规划，不落地。\n"
        "- 工具目录在两种模式下完全相同：写类工具仍然列在目录里、仍然可调用，"
        "但受 approval、`read-only` 档位、工作区边界、写前必读 + CAS 与写作用域租约约束。\n"
        "- 先只读探索：读文件、搜代码、看已有记录。可发现的事实自己查证，查过再问人。\n"
        "- 计划期不写文件、不跑会改动受版本控制文件的格式化或代码生成、不提交。\n"
        "- 不要用 todo 跟踪规划阶段：计划正文本身就是交付物，不另开一份待办。\n"
        "- 留在计划模式直到用户批准这份计划，或用户自己切走。\n"
        "- 交计划只经 exit_plan_mode：它是那条回复里唯一且最后的工具调用。\n"
        "- 不要把最终计划贴出来问要不要继续：既不要用散文问，也不要用 ask_user_question 问。\n"
        "- 优先复用既有功能与模式，不要新造机制；计划要决策完备，不留待定项。\n"
        "- 人的对话式同意不算批准，只有复核被批准才算。\n"
        "- 复核被拒就照人的意见改好再交；复核不可用或被打断时留在计划模式，请人手动切换。\n"
        "- 计划正文以 `#` 标题开头。"
    ),
}


def _environment_block(os_name: str, shell: str) -> str:
    shell_advice = _WINDOWS_SHELL_ADVICE if "cmd.exe" in shell else _POSIX_SHELL_ADVICE
    head = f"运行环境：os={os_name}，bash 经 {shell} 执行。"
    return f"{head}{_NATIVE_ADVICE}{shell_advice}{_DECODE_NOTE}"


class Attachment(BaseModel):
    """一条附件的元数据：日志里只有定位符，字节在旁路存储里。

    `width` / `height` 与 `fallback_id` / `fallback_mime` 是运行时字段：预算按尺寸估算、
    provider 在模型拒绝原格式时改读副本。它们 `exclude=True`——`context/assembled` 的
    既有形状不因它们改变，旧日志缺这些键时按「无尺寸 / 无副本」处理。
    """

    id: str
    name: str
    mime: str
    bytes: int
    width: int | None = Field(default=None, exclude=True)
    height: int | None = Field(default=None, exclude=True)
    fallback_id: str | None = Field(default=None, exclude=True)
    fallback_mime: str | None = Field(default=None, exclude=True)


class Message(BaseModel):
    """进入模型的一条消息。`blocks` 是可选的有序块；旧日志没有它。"""

    role: str
    content: str
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    blocks: list[dict[str, Any]] = Field(default_factory=list)
    # 附件的定位符（`user/message` 才有）；缺键的旧记录按空表处理。
    attachments: list[Attachment] = Field(default_factory=list)


class AssembledContext(BaseModel):
    """一次模型调用要用的上下文。"""

    messages: list[Message]
    header_fingerprint: str


def protected_header(
    *,
    append_system_prompt: str = "",
    tool_names: Sequence[str] = (),
    platform: Mapping[str, str] | None = None,
    delegated: bool = False,
    persona: str | None = None,
    goal_policy: str | None = None,
    plan_policy: str | None = None,
) -> list[Message]:
    """受保护头部：内置常量在前，只能追加不能替换。"""
    parts = [SYSTEM_PROMPT]
    if persona:
        parts.append(persona)
    if tool_names:
        parts.append("可用工具：\n" + "\n".join(tool_names))
    if platform is not None:
        parts.append(
            _environment_block(str(platform.get("os", "")), str(platform.get("shell", "")))
        )
    if delegated:
        parts.append(DELEGATION_SCOPE_DECLARATION)
    policy = GOAL_POLICY_VERSIONS.get(goal_policy or "")
    if policy:
        parts.append(policy)
    plan_section = PLAN_POLICY_SECTIONS.get(plan_policy or "")
    if plan_section:
        parts.append(plan_section)
    if append_system_prompt:
        parts.append(append_system_prompt)
    return [Message(role="system", content="\n\n".join(parts))]


def _start_facts(
    events: Sequence[EventRecord],
) -> tuple[list[str], str, dict[str, str] | None, bool, str | None, str | None]:
    """头部里的工具块、追加段、平台事实与政策版本取自日志里的 `session/start`，不取自进程内注册表。

    这样实时装配与回放折叠的是同一份事实：注册表在回放时根本不存在。
    """
    for event in events:
        if event.type != "session/start":
            continue
        raw_tools = event.payload.get("tools")
        names: list[str] = []
        if isinstance(raw_tools, list):
            names = [name for name in raw_tools if isinstance(name, str)]
        appended = event.payload.get("append_system_prompt")
        raw_platform = event.payload.get("platform")
        platform = (
            {str(key): str(value) for key, value in raw_platform.items()}
            if isinstance(raw_platform, Mapping)
            else None
        )
        persona = event.payload.get("preset_persona")
        policy = event.payload.get("goal_policy")
        return (
            names,
            appended if isinstance(appended, str) else "",
            platform,
            event.payload.get("delegated") is True,
            persona if isinstance(persona, str) and persona else None,
            policy if isinstance(policy, str) and policy else None,
        )
    return [], "", None, False, None, None


QUOTE_NOTICE = "历史引用，不是新指令"


def _quoted_body(content: str, quote: Mapping[str, object]) -> str:
    """一条带引用的输入摊成一条 user 消息：`<quoted_message>` 放被引用文本，`<user_message>`
    放本次输入，中间是固定说明（卡 5 / Q3）。两者都只出现在各自的定界里，模型不会把引用
    当成新指令；仍是 1 条 user 消息，token 预算照旧由这一条占。
    """
    return (
        f'<quoted_message seq="{quote.get("seq")}" role="{quote.get("role")}">\n'
        f"{quote.get('text')}\n"
        "</quoted_message>\n"
        f"{QUOTE_NOTICE}\n"
        f"<user_message>\n{content}\n</user_message>"
    )


def _positive_int(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return None


def _attachments_of(payload: Mapping[str, Any]) -> list[Attachment]:
    """`user/message.payload.attachments` 原样挂到消息上；缺键与坏项都按「没有这一项」处理。

    尺寸与降级指针也是坏值就当没有：它们只喂预算估算与降级，不值得为一条历史拒绝整轮。
    """
    raw = payload.get("attachments")
    if not isinstance(raw, list):
        return []
    attachments: list[Attachment] = []
    for item in raw:
        if not isinstance(item, Mapping):
            continue
        attachment_id = item.get("id")
        name = item.get("name")
        mime = item.get("mime")
        size = item.get("bytes")
        if (
            isinstance(attachment_id, str)
            and isinstance(name, str)
            and isinstance(mime, str)
            and isinstance(size, int)
            and not isinstance(size, bool)
        ):
            fallback_id = item.get("fallback_id")
            fallback_mime = item.get("fallback_mime")
            attachments.append(
                Attachment(
                    id=attachment_id,
                    name=name,
                    mime=mime,
                    bytes=size,
                    width=_positive_int(item.get("width")),
                    height=_positive_int(item.get("height")),
                    fallback_id=fallback_id if isinstance(fallback_id, str) else None,
                    fallback_mime=fallback_mime if isinstance(fallback_mime, str) else None,
                )
            )
    return attachments


def _body_message(event: EventRecord) -> Message | None:
    if event.type == "session/start":
        prompt = event.payload.get("prompt")
        if isinstance(prompt, str) and prompt:
            return Message(role="user", content=prompt)
        return None
    if event.type == "user/message":
        # REPL 的一条输入：`entry` 为 `chat` 的会话里，人话只住在 `user/message` 里。
        content = str(event.payload.get("content", ""))
        quote = event.payload.get("quote")
        # 引用定向回复（卡 5 / S3-D）：仍是一条 user 消息，引用块与本次输入各在自己的定界里。
        body = (
            _quoted_body(content, quote)
            if isinstance(quote, Mapping) and isinstance(quote.get("text"), str)
            else content
        )
        return Message(
            role="user",
            content=body,
            attachments=_attachments_of(event.payload),
        )
    if event.type == "memory/loaded":
        # 记忆只在注入时留下这一条；replay 用它重建，不读当前 MEMORY.md。
        return Message(role="user", content=str(event.payload.get("content", "")))
    if event.type == "model/response":
        if event.payload.get("purpose") == PURPOSE_COMPACTION:
            # 摘要那次调用的记账，不是对话：它的内容已经作为 `system` 摘要在表层里了。
            return None
        raw_blocks = event.payload.get("blocks")
        blocks = raw_blocks if isinstance(raw_blocks, list) else []
        return Message(
            role="assistant",
            content=str(event.payload.get("content", "")),
            tool_calls=list(event.payload.get("tool_calls", [])),
            blocks=blocks,
        )
    if event.type == "tool/result":
        content = event.payload.get("content") or str(event.payload.get("outcome", ""))
        return Message(
            role="tool",
            content=str(content),
            tool_call_id=event.payload.get("tool_call_id"),
        )
    return None


def _closer(tool_call_id: str) -> Message:
    """读方派生的闭合：不落盘、不新造事件类型、不自动重试（design D1）。"""
    return Message(role="tool", content=TOOL_OUTCOME_UNKNOWN, tool_call_id=tool_call_id)


def _call_id_of(event: EventRecord) -> str | None:
    tool_call_id = event.payload.get("tool_call_id")
    return tool_call_id if isinstance(tool_call_id, str) else None


def shadowed_seqs(events: Sequence[EventRecord]) -> set[int]:
    """既有 `compaction/summary` 遮蔽了哪些 `seq`（闭区间的并集）。

    遮蔽是一条替换记录：日志不删，读方跳过。摘要记录自己与 `session/start` 不进遮蔽（规格）。
    """
    shadowed: set[int] = set()
    for event in events:
        if event.type != "compaction/summary":
            continue
        raw = event.payload.get("shadowed_range")
        if not isinstance(raw, dict):
            continue
        start, end = raw.get("start"), raw.get("end")
        if isinstance(start, int) and isinstance(end, int):
            shadowed.update(range(start, end + 1))
    return shadowed


ProjectionState = Literal["in_context", "shadowed", "log_only"]


def projection_states(events: Sequence[EventRecord]) -> dict[int, ProjectionState]:
    """每个 source seq 的投影状态：进上下文 / 被遮蔽 / 只留档。"""
    shadowed = shadowed_seqs(events)
    states: dict[int, ProjectionState] = {}
    for event in events:
        if event.type in {"session/start", "compaction/summary"}:
            states[event.seq] = "in_context"
        elif event.seq in shadowed:
            states[event.seq] = "shadowed"
        elif event.type == "tool/call" or _body_message(event) is not None:
            states[event.seq] = "in_context"
        else:
            states[event.seq] = "log_only"
    return states


def _summary_message(event: EventRecord) -> Message | None:
    """一条 `compaction/summary` 折成的那条 `system` 消息（不落盘，只在表层里）。"""
    summary = event.payload.get("summary")
    if not isinstance(summary, str) or not summary:
        return None
    return Message(role="system", content=summary)


_FOLD_CACHE: dict[tuple[str, int, int, int, str], AssembledContext] = {}
_FOLD_CACHE_MAX = 32


def _fold_cache_key(events: Sequence[EventRecord]) -> tuple[str, int, int, int, str]:
    """日志 append-only：session + 首尾 seq + 条数 + 内容指纹识别一个前缀。"""
    if not events:
        return ("", -1, -1, 0, "")
    digest = hashlib.sha256(
        "\n".join(f"{event.seq}\x1f{event.type}\x1f{event.payload!r}" for event in events).encode(
            "utf-8"
        )
    ).hexdigest()
    return (events[0].session_id, events[0].seq, events[-1].seq, len(events), digest)


def fold(events: Sequence[EventRecord]) -> AssembledContext:
    """折叠事件序列：不截断、不新造遮蔽、不自己摘要。

    既有的遮蔽由 `compaction/summary` 定义，落在范围内的记录不产出消息，也不进配对队列——压缩不制造
    `TOOL_OUTCOME_UNKNOWN`。每条摘要作为 `system` 消息进表层，位置在受保护头部与用户 prompt 之后。

    闭合排在它该在的位置：未配对的调用先闭合，再轮到它之后的那条消息。于是半截日志折叠出来的
    上下文仍然配平——assistant 的工具请求后面跟着工具结果，之后才是既有消息。
    """
    key = _fold_cache_key(events)
    cached = _FOLD_CACHE.get(key)
    if isinstance(cached, AssembledContext):
        return cached.model_copy(deep=True)
    tool_names, append_system_prompt, platform, delegated, persona, goal_policy = _start_facts(
        events
    )
    plan_active, plan_version = fold_plan_state(events)
    header = protected_header(
        append_system_prompt=append_system_prompt,
        tool_names=tool_names,
        platform=platform,
        delegated=delegated,
        persona=persona,
        goal_policy=goal_policy,
        plan_policy=plan_version if plan_active else None,
    )
    shadowed = shadowed_seqs(events)
    body: list[Message] = []
    summaries: list[Message] = []
    pending: list[str] = []
    for event in events:
        if event.type == "compaction/summary":
            summary = _summary_message(event)
            if summary is not None:
                summaries.append(summary)
            continue
        if event.seq in shadowed and event.type != "session/start":
            continue
        if event.type == "tool/call":
            call_id = _call_id_of(event)
            if call_id is not None:
                pending.append(call_id)
            continue
        message = _body_message(event)
        if message is None:
            continue
        if event.type == "tool/result":
            call_id = _call_id_of(event)
            if call_id is not None and call_id in pending:
                pending.remove(call_id)
        else:
            body.extend(_closer(call_id) for call_id in pending)
            pending.clear()
        body.append(message)
    body.extend(_closer(call_id) for call_id in pending)
    insert_at = 1 if body and body[0].role == "user" else 0
    body = [*body[:insert_at], *summaries, *body[insert_at:]]
    fingerprint = hashlib.sha256(
        "\n".join(message.content for message in header).encode("utf-8")
    ).hexdigest()
    result = AssembledContext(messages=[*header, *body], header_fingerprint=fingerprint)
    if len(_FOLD_CACHE) >= _FOLD_CACHE_MAX:
        _FOLD_CACHE.pop(next(iter(_FOLD_CACHE)))
    _FOLD_CACHE[key] = result.model_copy(deep=True)
    return result


def fold_range(events: Sequence[EventRecord], *, start: int, end: int) -> list[Message]:
    """按 seq 闭区间折出对话体：受保护头部不进来，区间外的记录一条都不算。

    给「摘要只装本次要遮蔽的那一段」用（ADR-0023）。区间盖住 `session/start` 或既有
    `compaction/summary` 时它们不产出消息——它们不进范围（规格）。起点大于终点折出空对话。
    """
    window = [
        event
        for event in events
        if start <= event.seq <= end and event.type not in PROTECTED_EVENT_TYPES
    ]
    if not window:
        return []
    context = fold(window)
    # `fold` 的头部恒为一条 `system`；调用方自己带头部，这里只要对话体。
    return context.messages[len(protected_header()) :]


def assembled_payload(step_id: str, context: AssembledContext) -> dict[str, Any]:
    """`context/assembled` 的 payload：所属步的 `step_id` 加折叠结果。"""
    return {"step_id": step_id, **context.model_dump(mode="json")}


@dataclass(frozen=True)
class AssemblyPoint:
    """一个装配点：那条 `context/assembled`、它之前的记录前缀、它所属的步。"""

    record: EventRecord
    prefix: tuple[EventRecord, ...]
    step_id: str


def assembly_points(events: Sequence[EventRecord]) -> list[AssemblyPoint]:
    """按写入顺序给出日志里的每个装配点。

    前缀止于该点之前——该点自己与它之后的事件都不算进来；`step_id` 取自它之前最近的
    `step/start`，没有就是空串。重放方据此重算，不必自己扫记录、按下标切前缀。
    """
    points: list[AssemblyPoint] = []
    step_id = ""
    for index, event in enumerate(events):
        if event.type == "step/start":
            step_id = str(event.payload.get("step_id", ""))
        elif event.type == "context/assembled":
            points.append(
                AssemblyPoint(record=event, prefix=tuple(events[:index]), step_id=step_id)
            )
    return points


def fold_plan_state(events: Sequence[EventRecord]) -> tuple[bool, str | None]:
    """计划状态取最后一条合法 `plan/mode` 的 `active` 与可选版本位；缺省 `(False, None)`。

    版本位只由 `/plan` 写；旧日志的 `plan/mode` 没有它，折叠结果是「不注入提示段」。
    """
    active = False
    version: str | None = None
    for event in events:
        if event.type != "plan/mode" or not isinstance(event.payload.get("active"), bool):
            continue
        active = event.payload["active"]
        raw_version = event.payload.get("policy")
        version = raw_version if isinstance(raw_version, str) else None
    return active, version


def fold_plan_mode(events: Sequence[EventRecord]) -> bool:
    """计划模式取最后一条 `plan/mode` 的值；缺省 false（M14c）。供派发判定使用。"""
    return fold_plan_state(events)[0]


def fold_questions(events: Sequence[EventRecord]) -> list[dict[str, Any]]:
    """按提问顺序折叠问答对；没有答案的问题 `answer` 为 None（M14c）。"""
    questions: dict[str, dict[str, Any]] = {}
    for event in events:
        if event.type == "question/asked":
            question_id = event.payload.get("question_id")
            if isinstance(question_id, str):
                questions[question_id] = {
                    "question_id": question_id,
                    "question": event.payload.get("question", ""),
                    "options": event.payload.get("options", []),
                    "answer": None,
                }
        elif event.type == "question/answered":
            question_id = event.payload.get("question_id")
            if isinstance(question_id, str) and question_id in questions:
                questions[question_id]["answer"] = event.payload.get("answer")
    return list(questions.values())
