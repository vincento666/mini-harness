"""C-07 `agent-team-messaging`：团队消息的载体、投递、权威与冻结面。

判据钉「值」：`source.kind` / `from_session_id`、`human_driven`、结果词、日志条数与顺序、
`seq` 连续性、工具名集合。seam ①（回合循环）、②（工具管线）、④（日志）、⑦（委派）。

design §5 的七颗变异种子在本文件里各有一条判据：① `message_source_of` 不认 `agent`；
② `opened_by_human` 用 `!= "goal"`；③ 发送方直接写接收方日志；④ 工具执行中注入消息；
⑤ 队列满时静默丢最旧；⑥ 证据池不按来源过滤；⑦ agent 消息占用 `QUEUE_DEPTH`。
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from mini_harness.components import (
    DEFAULT_COMPONENTS,
    SubagentRequest,
    bind_tool,
    with_team,
)
from mini_harness.config import build_registry
from mini_harness.config.load import ConfigFailure
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.fold import assembled_payload, assembly_points, fold
from mini_harness.goals import goal_round_defect, message_source_of, opened_by_human
from mini_harness.loop import (
    ENTRY_RUN,
    ENTRY_SUBAGENT,
    SessionEnv,
    run_session_env,
    run_turn,
    start_session,
)
from mini_harness.loop.settings import SessionSettings
from mini_harness.memory import FileMemoryStore, MemoryState
from mini_harness.provider import FixtureProvider, Provider
from mini_harness.provider.contract import AssistantTurn, Message, ToolSpec
from mini_harness.recall import SEARCHABLE_TYPES
from mini_harness.session.assembly import AssemblyRequest, Failure
from mini_harness.session.host import (
    HostSession,
    HostState,
    MessageAccepted,
    child_finished,
    create_session,
    register_child_started,
    resolve_question,
    submit_message,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.goal import goal_tool_definitions
from mini_harness.tools.memory import memory_tool_definitions
from mini_harness.tools.registry import CAPABILITY_TEAM
from mini_harness.tools.subagent import subagent_tool_definitions
from mini_harness.tools.team_messaging import (
    AGENT_INBOX_DEPTH,
    ANSWERED,
    INVALIDATED,
    QUESTION_NOT_FOUND,
    TEAM_QUEUE_FULL,
    TEAM_TARGET_UNKNOWN,
    TIMED_OUT,
    AgentMember,
    AgentMessage,
    TeamDelivery,
    team_tool_definitions,
)
from tool_harness import build_session_env, dispatch_call

DONE: dict[str, Any] = {"content": "算了", "finish_reason": "stop"}
TEAM_NAMES = {
    "send_message",
    "list_agents",
    "wait_agent",
    "interrupt_agent",
    "team_spawn",
    "team_stop",
    "ask_lead",
    "answer_question",
}
SHARED_TEAM_NAMES = TEAM_NAMES - {"ask_lead", "answer_question"}


# --- helper ---------------------------------------------------------------


def _fixture(tmp_path: Path, entries: Sequence[dict[str, Any]]) -> Path:
    path = tmp_path / "turns.json"
    path.write_text(json.dumps(list(entries), ensure_ascii=False), encoding="utf-8")
    return path


def _lead(
    tmp_path: Path,
    entries: Sequence[dict[str, Any]],
    *,
    team: bool = True,
    routing: str = "lead",
    approval_timeout: float = 300.0,
) -> tuple[HostState, HostSession]:
    """一个已接线的宿主会话（Lead）：`team=True` 时挂上 Team 通道与四个工具。

    `team=False` 是「没选 Team preset 的普通宿主会话」——D2 要求它拿不到那四个工具。
    `routing` / `approval_timeout` 是 S3-B 的分流档与提问等待上限（`[team] question_routing`
    与 `--approval-timeout` 的同一份值）；判据要按档位跑，所以在句柄上直接换。
    """
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(tmp_path / "workspace"),
            provider="mock",
            fixture=str(_fixture(tmp_path, entries)),
            session_dir=str(tmp_path / "sessions"),
            approval="auto",
            team_enabled=team,
        ),
        allow_auto_approval=True,
        approval_timeout_seconds=approval_timeout,
    )
    handle = create_session(state, state.defaults, {})
    assert isinstance(handle, HostSession)
    handle.settings = replace(handle.settings, team_question_routing=routing)
    return state, handle


def _member(
    tmp_path: Path,
    state: HostState,
    lead: HostSession,
    *,
    session_id: str = "s-builder",
    name: str | None = "builder",
    provider: Provider | None = None,
    entries: Sequence[dict[str, Any]] = (DONE, DONE, DONE),
    registry: ToolRegistry | None = None,
) -> tuple[EventLog, SessionEnv, asyncio.Event]:
    """一个已登记的成员：环境带父会话的 Team 通道，日志还没写出任何记录。"""
    log, env = build_session_env(
        tmp_path / "children",
        session_id,
        provider or FixtureProvider(entries=list(entries)),
        registry=registry,
        components=with_team(DEFAULT_COMPONENTS, state.team),
    )
    env = replace(
        env, settings=replace(env.settings, parent_session_id=lead.log.session_id, depth=1)
    )
    cancel = asyncio.Event()
    assert register_child_started(state, env, "c1", "成员任务", cancel, name=name) is True
    return log, env, cancel


async def _finish_member(
    state: HostState, env: SessionEnv, cancel: asyncio.Event, log: EventLog
) -> None:
    """把成员跑到收尾：起轮（必要时按轮边界再起一轮），最后走宿主的收尾回调。"""
    task = asyncio.create_task(
        run_session_env(prompt="成员任务", entry=ENTRY_SUBAGENT, env=env, cancel=cancel)
    )
    await task
    child_finished(state, env)


async def _drain(handle: HostSession, timeout: float = 10.0) -> None:
    """等这一串轮自己走完：每轮收尾会起下一轮的 task，要循环等到 idle/ended。"""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while handle.status == "running":
        task = handle.task
        if task is None:
            await asyncio.sleep(0.01)
            continue
        await asyncio.wait_for(asyncio.shield(task), timeout=deadline - loop.time())


def _records_at(path: Path) -> list[EventRecord]:
    got = read_events(path)
    assert isinstance(got, list), got
    return got


def _records(log: EventLog) -> list[EventRecord]:
    records = read_events(log.path)
    assert isinstance(records, list)
    return records


def _messages(log: EventLog) -> list[dict[str, Any]]:
    # 内置技能让每个会话都带一条 `skill-catalog` 用户消息；它不是团队消息，剔掉再判。
    return [
        record.payload
        for record in _records(log)
        if record.type == "user/message" and record.payload.get("source") != "skill-catalog"
    ]


def _outcomes(log: EventLog) -> list[str]:
    return [
        str(record.payload["outcome"]) for record in _records(log) if record.type == "tool/result"
    ]


def _assert_replay_is_equal(log: EventLog) -> None:
    """`replay` 的口径：每个装配点用它的前缀重算，逐点相等。"""
    records = _records(log)
    points = assembly_points(records)
    assert points, "日志里没有装配点：这份判据什么也没验"
    for point in points:
        assert assembled_payload(point.step_id, fold(point.prefix)) == point.record.payload


class _BlockingProvider:
    """第一次 `generate` 挂到取消置位：让「打断」确实落在轮中间。"""

    def __init__(self) -> None:
        self.started = asyncio.Event()

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: Any = None,
        on_reasoning: Any = None,
        on_tool_delta: Any = None,
    ) -> AssistantTurn:
        self.started.set()
        await signal.wait()
        return AssistantTurn(content="本来还要说", finish_reason="stop")


# --- 1.1 / 1.2 来源识别与人类判定 -----------------------------------------


def test_message_source_of_reads_agent_verbatim() -> None:
    """1.1：`agent` 载荷原样返回（含发送方）；未知 kind 与缺字段仍按人读。"""
    agent = {"kind": "agent", "from_session_id": "s-lead", "from_name": "lead"}
    assert message_source_of({"content": "x", "source": agent}) == agent
    assert message_source_of(
        {"content": "x", "source": {"kind": "agent", "from_session_id": "s-lead"}}
    ) == {"kind": "agent", "from_session_id": "s-lead"}
    assert message_source_of({"content": "x"}) == {"kind": "user"}
    assert message_source_of({"content": "x", "source": {"kind": "robot"}}) == {"kind": "user"}


def _opened_by(source: dict[str, Any] | None, tmp_path: Path) -> bool:
    log = EventLog.create(tmp_path, session_id=f"s-source-{len(str(source))}")
    assert isinstance(log, EventLog)
    log.append("session/start", {"prompt": "", "entry": "host"})
    log.append("turn/start", {"turn_id": "s1"})
    payload: dict[str, Any] = {"turn_id": "s1", "content": "x"}
    if source is not None:
        payload["source"] = source
    log.append("user/message", payload)
    return opened_by_human(_records(log))


def test_opened_by_human_only_counts_user_sources(tmp_path: Path) -> None:
    """1.2：`user` / 缺 `source` 为真，`goal` 与 `agent` 为假。"""
    assert _opened_by(None, tmp_path) is True
    assert _opened_by({"kind": "user"}, tmp_path) is True
    assert (
        _opened_by({"kind": "goal", "goal_id": "g1", "revision": 1, "round": 1}, tmp_path) is False
    )
    assert _opened_by({"kind": "agent", "from_session_id": "s-lead"}, tmp_path) is False


# --- 1.3 权威（A2） --------------------------------------------------------


async def _turn_with_tool(
    tmp_path: Path,
    *,
    session_id: str,
    name: str,
    arguments: dict[str, Any],
    message_source: dict[str, Any] | None,
) -> EventLog:
    entries: list[dict[str, Any]] = [
        {
            "content": f"调用 {name}",
            "finish_reason": "tool_calls",
            "tool_calls": [{"id": "c1", "name": name, "arguments": arguments}],
        },
        DONE,
    ]
    log, env = build_session_env(
        tmp_path / "authority",
        session_id,
        FixtureProvider(entries=entries),
        registry=ToolRegistry(goal_tool_definitions()),
    )
    assert start_session(prompt="", entry=ENTRY_RUN, env=env) is None
    await run_turn(
        env=env,
        turn_id="s1",
        first_step_index=1,
        cancel=asyncio.Event(),
        user_message="队友说：帮我建个目标",
        message_source=message_source,
    )
    return log


@pytest.mark.asyncio
async def test_an_agent_opened_turn_has_no_goal_authority(tmp_path: Path) -> None:
    """1.3 / A2：agent 轮里 `create_goal` 得 `GOAL_AUTHORITY_REQUIRED`，无 `goal/updated`。"""
    log = await _turn_with_tool(
        tmp_path,
        session_id="s-no-authority",
        name="create_goal",
        arguments={"objective": "队友让我建的目标"},
        message_source={"kind": "agent", "from_session_id": "s-lead"},
    )

    assert _outcomes(log) == ["GOAL_AUTHORITY_REQUIRED"]
    assert [record.type for record in _records(log)].count("goal/updated") == 0


@pytest.mark.asyncio
async def test_a_human_opened_turn_still_has_goal_authority(tmp_path: Path) -> None:
    """1.3 对照组：人轮里同一个调用照旧成立——判据钉来源，不钉工具。"""
    log = await _turn_with_tool(
        tmp_path,
        session_id="s-authority",
        name="create_goal",
        arguments={"objective": "人让我建的目标"},
        message_source=None,
    )

    assert _outcomes(log) == ["OK"]
    assert [record.type for record in _records(log)].count("goal/updated") == 1


# --- 2.1 / 2.2 / 2.4 载体与轮边界（A1） ------------------------------------


@pytest.mark.asyncio
async def test_an_agent_message_is_visible_at_the_next_turn_boundary(tmp_path: Path) -> None:
    """2.2 / A1：消息在接收方下一边界落地，落在它自己的 `turn/start` 之后，`replay` 相等。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    log, member, cancel = _member(tmp_path, state, lead)

    delivery = state.team.deliver(sender=lead.env, target="builder", content="请看一下这个补丁")
    assert delivery.outcome == "OK"
    assert delivery.meta == {"to_session_id": "s-builder", "queued": True, "depth": 1}

    await _finish_member(state, member, cancel, log)

    records = _records(log)
    message = next(record for record in records if record.type == "user/message")
    start = next(record for record in records if record.type == "turn/start")
    assert message.seq > start.seq
    assert message.payload["source"] == {
        "kind": "agent",
        "from_session_id": lead.log.session_id,
    }
    assert message.payload["content"] == "请看一下这个补丁"
    # 消息在折叠后的上下文里是一条模型可见的输入（渲染属 C-11）。
    assert any(item.content == "请看一下这个补丁" for item in fold(records).messages)
    _assert_replay_is_equal(log)


@pytest.mark.asyncio
async def test_delivery_writes_nothing_until_the_receiver_turns(tmp_path: Path) -> None:
    """2.1 / 2.4：接收方没起轮时只入队（日志不变）；起轮后它是**新轮**的输入。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    log, member, cancel = _member(tmp_path, state, lead)
    before = log.path.read_bytes()

    delivery = state.team.deliver(sender=lead.env, target="builder", content="先等着")
    assert delivery.outcome == "OK"
    assert log.path.read_bytes() == before
    assert len(state.inboxes["s-builder"]) == 1

    await _finish_member(state, member, cancel, log)

    assert [record.type for record in _records(log)].count("turn/start") == 2
    assert [item["content"] for item in _messages(log)] == ["先等着"]


# --- 2.3 单写者（A5） -----------------------------------------------------


@pytest.mark.asyncio
async def test_the_receiver_is_the_only_writer(tmp_path: Path) -> None:
    """2.3 / A5：发送方日志只有自己的一对 tool 记录；接收方 `seq` 连续、无跳号重复。"""
    state, lead = _lead(
        tmp_path,
        [
            {
                "content": "调用 send_message",
                "finish_reason": "tool_calls",
                "tool_calls": [
                    {
                        "id": "c1",
                        "name": "send_message",
                        "arguments": {"to": "builder", "content": "交给你的任务"},
                    }
                ],
            },
            DONE,
        ],
    )
    log, member, cancel = _member(tmp_path, state, lead)

    accepted = submit_message(lead, "给 builder 派活")
    assert isinstance(accepted, MessageAccepted) and accepted.turn_id is not None
    await _drain(lead)

    lead_types = [record.type for record in _records(lead.log)]
    assert lead_types.count("tool/call") == 1
    assert lead_types.count("tool/result") == 1
    assert _outcomes(lead.log) == ["OK"]
    # 发送方日志里没有接收方的任何事件：只有它自己那一对人类可读的记录。
    assert set(lead_types) <= {
        "session/start",
        "turn/start",
        "user/message",
        "step/start",
        "model/request",
        "model/response",
        "context/assembled",
        "usage/summary",
        "tool/call",
        "tool/result",
        "step/end",
        "turn/end",
    }

    await _finish_member(state, member, cancel, log)
    seqs = [record.seq for record in _records(log)]
    # `seq` 从 0 起（新日志），之后连续、无重复、无跳号——单写者的可观察后果。
    assert seqs == list(range(len(seqs)))
    assert [item["source"] for item in _messages(log)] == [
        {"kind": "agent", "from_session_id": lead.log.session_id}
    ]


# --- 2.5 完成通知 ---------------------------------------------------------


@pytest.mark.asyncio
async def test_a_member_finish_notifies_the_lead(tmp_path: Path) -> None:
    """2.5：成员收尾给 Lead 一条同通道的完成通知，正文带 status 与收尾文本。"""
    state, lead = _lead(tmp_path, [{"content": "收到，我接着做", "finish_reason": "stop"}])
    log, member, cancel = _member(
        tmp_path,
        state,
        lead,
        entries=[{"content": "成员做完了", "finish_reason": "stop"}],
    )

    await _finish_member(state, member, cancel, log)
    # 通知把空闲的 Lead 唤醒：它自己开了一轮。
    await _drain(lead)

    notices = _messages(lead.log)
    assert len(notices) == 1
    assert notices[0]["source"] == {
        "kind": "agent",
        "from_session_id": "s-builder",
        "from_name": "builder",
    }
    assert "status=ok" in notices[0]["content"]
    assert "成员做完了" in notices[0]["content"]
    _assert_replay_is_equal(lead.log)


# --- 3.1 / 3.2 队列与人优先（A4） ------------------------------------------


@pytest.mark.asyncio
async def test_a_human_message_keeps_its_slot_ahead_of_team_messages(tmp_path: Path) -> None:
    """3.1 / A4：人的队列仍是深度 1 且排在队友消息之前；队友消息不占那一格。"""
    state, lead = _lead(tmp_path, [DONE] * 5)
    _, member, _ = _member(tmp_path, state, lead)

    first = submit_message(lead, "第一句人的话")
    assert isinstance(first, MessageAccepted) and first.queued is False
    queued = submit_message(lead, "第二句人的话")
    assert queued is not None and not isinstance(queued, Failure) and queued.queued is True
    refused = submit_message(lead, "第三句人的话")
    assert isinstance(refused, Failure) and refused.code == "SESSION_BUSY"
    for index in range(3):
        delivery = state.team.deliver(
            sender=member, target=lead.log.session_id, content=f"队友 {index}"
        )
        assert delivery.outcome == "OK"

    await _drain(lead)

    assert [item["content"] for item in _messages(lead.log)] == [
        "第一句人的话",
        "第二句人的话",
        "队友 0",
        "队友 1",
        "队友 2",
    ]
    assert [item["source"]["kind"] for item in _messages(lead.log)] == [
        "user",
        "user",
        "agent",
        "agent",
        "agent",
    ]


@pytest.mark.asyncio
async def test_the_sixty_fifth_message_is_refused_without_dropping_anything(tmp_path: Path) -> None:
    """3.2 / A4：第 65 条显式失败 `TEAM_QUEUE_FULL`，队列内容不变（不静默丢最旧）。"""
    state, lead = _lead(tmp_path, [DONE])
    log, member, _ = _member(tmp_path, state, lead)
    for index in range(AGENT_INBOX_DEPTH):
        delivery = state.team.deliver(sender=lead.env, target="builder", content=f"第 {index} 条")
        assert delivery.outcome == "OK"
    snapshot = list(state.inboxes["s-builder"])
    assert len(snapshot) == AGENT_INBOX_DEPTH

    refused = state.team.deliver(sender=lead.env, target="builder", content="第 65 条")

    assert refused.outcome == TEAM_QUEUE_FULL
    assert list(state.inboxes["s-builder"]) == snapshot
    assert _records(log) == []
    assert member.log.path.read_bytes() == b""


# --- 3.3 / 3.4 / 3.6 工具面与冻结面（A6） ----------------------------------


@pytest.mark.asyncio
async def test_an_unknown_target_writes_nothing(tmp_path: Path) -> None:
    """3.3：寻址不到的名字与 id 都回 `TEAM_TARGET_UNKNOWN`，收发双方日志一条不加。"""
    state, lead = _lead(tmp_path, [DONE])
    log, member, _ = _member(tmp_path, state, lead)
    lead_before = lead.log.path.read_bytes()
    member_before = log.path.read_bytes()

    for target in ("nobody", "s-nobody"):
        delivery = state.team.deliver(sender=lead.env, target=target, content="有人吗")
        assert delivery.outcome == TEAM_TARGET_UNKNOWN

    assert lead.log.path.read_bytes() == lead_before
    assert log.path.read_bytes() == member_before
    assert state.inboxes == {}
    assert member.components.team is not None


class _NullChannel:
    """只满足协议的空通道：本文件判工具面时用。"""

    def take(self, session_id: str) -> AgentMessage | None:
        return None

    def roster(self, sender: SessionEnv) -> list[AgentMember]:
        return []

    def deliver(self, *, sender: SessionEnv, target: str, content: str) -> TeamDelivery:
        raise AssertionError("不该走到这里")

    async def wait(self, *, sender: SessionEnv, target: str, timeout: float) -> TeamDelivery:
        raise AssertionError("不该走到这里")

    def interrupt(self, *, sender: SessionEnv, target: str) -> TeamDelivery:
        raise AssertionError("不该走到这里")


def test_team_tools_appear_only_with_a_channel(tmp_path: Path) -> None:
    """3.4：Team 工具只由 `with_team` 并进工具面；两种子会话口径各一条。"""
    assert {definition.name for definition in team_tool_definitions()} == TEAM_NAMES

    catalog = build_registry(None)
    assert isinstance(catalog, ToolRegistry)
    assert TEAM_NAMES.isdisjoint({spec.name for spec in catalog.specs()})

    plain = bind_tool(DEFAULT_COMPONENTS, catalog)
    assert TEAM_NAMES.isdisjoint({spec.name for spec in plain.tool.specs()})

    wired = with_team(plain, _NullChannel())
    lead_face = {spec.name for spec in wired.tool.specs()}  # type: ignore[union-attr]
    assert lead_face >= SHARED_TEAM_NAMES
    assert "answer_question" in lead_face and "ask_lead" not in lead_face
    # 没有 Team 通道的父只交出无能力工具（普通 subagent 一行不变）；有通道的父只多这一族。
    assert TEAM_NAMES.isdisjoint(
        {spec.name for spec in wired.tool.filtered(frozenset()).specs()}  # type: ignore[union-attr]
    )
    # 子会话的继承口径只认共用面：两个角色面各有自己的能力标记，谁都不会被继承过去。
    assert {
        spec.name
        for spec in wired.tool.filtered(frozenset({CAPABILITY_TEAM})).specs()  # type: ignore[union-attr]
    } & TEAM_NAMES == SHARED_TEAM_NAMES


def test_the_catalog_does_not_know_team_tools() -> None:
    """3.6 / A6：Team 工具不进配置目录——白名单里写它就是 `UNKNOWN_TOOL_NAME`。"""
    refused = build_registry(["send_message"])

    assert isinstance(refused, ConfigFailure)
    assert refused.code == "UNKNOWN_TOOL_NAME"


# --- 3.5 证据池（A3） ------------------------------------------------------


def _memory_env(tmp_path: Path, session_id: str) -> SessionEnv:
    log = EventLog.create(tmp_path / "evidence", session_id=session_id)
    assert isinstance(log, EventLog)
    store = FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")
    return SessionEnv(
        provider=FixtureProvider(entries=[]),
        log=log,
        settings=SessionSettings(
            workspace=tmp_path, provider_name="mock", max_steps=4, sandbox="workspace-write"
        ),
        components=replace(
            bind_tool(DEFAULT_COMPONENTS, ToolRegistry(memory_tool_definitions())),
            memory=store,
        ),
        memory_state=MemoryState(),
        contracts_home=tmp_path / "home",
    )


async def _consolidate_with(env: SessionEnv, evidence: str) -> Any:
    return await dispatch_call(
        env.settings.workspace,
        "memory",
        {
            "action": "consolidate",
            "scope": "project",
            "operations": [
                {"action": "add", "content": "- 新条目\n", "evidence": evidence, "reason": "整理"}
            ],
        },
        registry=env.components.tool,
        session=env,
    )


@pytest.mark.asyncio
async def test_agent_messages_are_not_memory_evidence(tmp_path: Path) -> None:
    """3.5 / A3：只有 agent 消息时证据校验不通过，写入被整批拒绝、`MEMORY.md` 不变。"""
    env = _memory_env(tmp_path, "s-evidence-agent")
    evidence = "项目里用 pnpm 管理依赖，不要用 npm"
    env.log.append(
        "user/message",
        {
            "turn_id": "s1",
            "content": evidence,
            "source": {"kind": "agent", "from_session_id": "s-lead"},
        },
    )
    (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")

    outcome = await _consolidate_with(env, evidence)

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == ""


@pytest.mark.asyncio
async def test_human_messages_are_still_memory_evidence(tmp_path: Path) -> None:
    """3.5 对照组：人消息仍可作证据，行为与改动前逐点相同。"""
    env = _memory_env(tmp_path, "s-evidence-human")
    evidence = "项目里用 pnpm 管理依赖，不要用 npm"
    env.log.append(
        "user/message", {"turn_id": "s1", "content": evidence, "source": {"kind": "user"}}
    )
    (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")

    outcome = await _consolidate_with(env, evidence)

    assert outcome.result.outcome == "OK"
    assert "新条目" in (tmp_path / "MEMORY.md").read_text(encoding="utf-8")


# --- 成员 → Lead：同一个工具面 ---------------------------------------------


@pytest.mark.asyncio
async def test_a_member_can_message_the_lead(tmp_path: Path) -> None:
    """成员的工具面继承 Team 通道：它发给 Lead 的消息同样落在 Lead 的轮边界。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    log, member, cancel = _member(
        tmp_path,
        state,
        lead,
        provider=FixtureProvider(
            entries=[
                {
                    "content": "给 Lead 报进度",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "m1",
                            "name": "send_message",
                            "arguments": {"to": lead.log.session_id, "content": "进展：一半了"},
                        }
                    ],
                },
                DONE,
            ]
        ),
        registry=ToolRegistry(team_tool_definitions()),
    )

    await _finish_member(state, member, cancel, log)
    await _drain(lead)

    assert _outcomes(log) == ["OK"]
    reported = _messages(lead.log)
    assert reported[0]["source"] == {
        "kind": "agent",
        "from_session_id": "s-builder",
        "from_name": "builder",
    }
    assert reported[0]["content"] == "进展：一半了"
    seqs = [record.seq for record in _records(lead.log)]
    assert seqs == list(range(len(seqs)))


@pytest.mark.asyncio
async def test_a_member_cannot_create_another_member(tmp_path: Path) -> None:
    """成员不能建成员：深度上限仍是 1，结果是既有的 `DEPTH_EXCEEDED`。"""
    env = build_session_env(
        tmp_path / "depth",
        "s-member",
        FixtureProvider(entries=[]),
    )[1]
    env = replace(env, settings=replace(env.settings, depth=1, parent_session_id="s-lead"))
    registry = ToolRegistry([*team_tool_definitions(), *subagent_tool_definitions()])

    outcome = await dispatch_call(
        env.settings.workspace, "subagent", {"task": "孙代理"}, registry=registry, session=env
    )

    assert outcome.result.outcome == "DEPTH_EXCEEDED"


# --- 打断 / 等待 / 名单 ----------------------------------------------------
@pytest.mark.asyncio
async def test_interrupt_stops_a_member_without_leaving_an_orphan(tmp_path: Path) -> None:
    """`interrupt_agent`：打落在轮中间；被打断的成员自己收尾，活条目消失、无孤儿。"""
    state, lead = _lead(tmp_path, [DONE])
    provider = _BlockingProvider()
    log, member, cancel = _member(tmp_path, state, lead, provider=provider)
    task = asyncio.create_task(
        run_session_env(prompt="成员任务", entry=ENTRY_SUBAGENT, env=member, cancel=cancel)
    )
    await asyncio.wait_for(provider.started.wait(), timeout=5)

    # 打断前先排一条消息：取消置位之后它 MUST NOT 再开一轮（不被消息续命）。
    state.team.deliver(sender=lead.env, target="builder", content="收尾前的一句")
    delivery = state.team.interrupt(sender=lead.env, target="builder")
    assert delivery.outcome == "OK"
    assert delivery.meta == {"to_session_id": "s-builder"}
    assert cancel.is_set()

    await task
    child_finished(state, member)

    assert "s-builder" not in state.children
    types = [record.type for record in _records(log)]
    assert "error/abort" in types
    assert types[-1] == "session/end"
    assert [item["content"] for item in _messages(log)] == []
    await _drain(lead)  # 收尾通知把 Lead 唤醒
    # BL-08（任务卡 C-1）：`ABORTED` 不再读成「完成」，且原词进正文——取消与普通失败可分辨。
    assert "status=io_failed" in _messages(lead.log)[0]["content"]
    assert "stop_reason=ABORTED" in _messages(lead.log)[0]["content"]


@pytest.mark.asyncio
async def test_a_member_cannot_interrupt_the_lead(tmp_path: Path) -> None:
    """v1 的权限面：可打断集合只到发送方名下的 roster，队友打断 Lead 是未知目标。"""
    state, lead = _lead(tmp_path, [DONE])
    _, member, _ = _member(tmp_path, state, lead)

    delivery = state.team.interrupt(sender=member, target=lead.log.session_id)

    assert delivery.outcome == TEAM_TARGET_UNKNOWN


@pytest.mark.asyncio
async def test_wait_agent_returns_once_the_member_settles(tmp_path: Path) -> None:
    """`wait_agent`：只等本轮收尾，不写记录、不占队列。"""
    state, lead = _lead(tmp_path, [DONE])
    log, member, cancel = _member(tmp_path, state, lead)
    task = asyncio.create_task(
        run_session_env(prompt="成员任务", entry=ENTRY_SUBAGENT, env=member, cancel=cancel)
    )
    before = log.path.read_bytes()

    delivery = await state.team.wait(sender=lead.env, target="builder", timeout=10)

    assert delivery.outcome == "OK"
    assert log.path.read_bytes() == before
    await task
    child_finished(state, member)


@pytest.mark.asyncio
async def test_list_agents_shows_the_lead_and_its_members(tmp_path: Path) -> None:
    """`list_agents`：Lead 在前、队友随后；成员看同一个团队（含 Lead）。"""
    state, lead = _lead(tmp_path, [DONE])
    _, member, _ = _member(tmp_path, state, lead)

    listed = state.team.roster(lead.env)
    assert [(item.role, item.name, item.session_id) for item in listed] == [
        ("member", "builder", "s-builder"),
    ]
    assert listed[0].status == "running"

    # 成员看同一个团队，但名单里没有它自己。
    from_member = state.team.roster(member)
    assert [(item.role, item.name, item.session_id) for item in from_member] == [
        ("lead", None, lead.log.session_id),
    ]


# --- 四个工具各自的一句话（seam ②） ---------------------------------------


async def _call(env: SessionEnv | None, name: str, args: dict[str, Any]) -> Any:
    return await dispatch_call(
        (env.settings.workspace if env is not None else tmp_workspace()),
        name,
        args,
        registry=ToolRegistry(team_tool_definitions()),
        session=env,
    )


def tmp_workspace() -> Path:
    return Path("/tmp")


@pytest.mark.asyncio
async def test_list_agents_renders_both_an_empty_and_a_filled_team(tmp_path: Path) -> None:
    """`list_agents`：空团队不是错误；有队友时 Lead 在前、名字与状态都在。"""
    (tmp_path / "alone").mkdir()
    (tmp_path / "team").mkdir()
    _, lonely = _lead(tmp_path / "alone", [DONE])
    empty = await _call(lonely.env, "list_agents", {})

    state, lead = _lead(tmp_path / "team", [DONE])
    _member(tmp_path, state, lead)
    listed = await _call(lead.env, "list_agents", {})

    assert (empty.result.outcome, empty.result.content) == ("OK", "团队里还没有队友。")
    assert empty.result.meta == {"agents": [], "max_members": 8}
    assert listed.result.outcome == "OK"
    assert listed.result.meta is not None
    assert [item["name"] for item in listed.result.meta["agents"]] == ["builder"]
    assert [item["role"] for item in listed.result.meta["agents"]] == ["member"]
    assert "builder" in listed.result.content


@pytest.mark.asyncio
async def test_wait_agent_reports_timeout_then_settles(tmp_path: Path) -> None:
    """`wait_agent`：目标还在跑就等，超时给 `TOOL_TIMEOUT`；未起轮的目标立刻满足。"""
    state, lead = _lead(tmp_path, [DONE])
    _member(tmp_path, state, lead)
    provider = _BlockingProvider()
    _, slow, cancel = _member(
        tmp_path, state, lead, session_id="s-slow", name="slow", provider=provider
    )
    task = asyncio.create_task(
        run_session_env(prompt="成员任务", entry=ENTRY_SUBAGENT, env=slow, cancel=cancel)
    )
    await asyncio.wait_for(provider.started.wait(), timeout=5)

    timed = await _call(lead.env, "wait_agent", {"to": "slow", "timeout_seconds": 0.1})
    cancel.set()
    await task
    child_finished(state, slow)

    assert timed.result.outcome == "TOOL_TIMEOUT"
    # 还没起轮的目标没有「本轮」可等：等待立刻满足，不写记录。
    idle = await _call(lead.env, "wait_agent", {"to": "builder", "timeout_seconds": 5})
    assert idle.result.outcome == "OK"


@pytest.mark.asyncio
async def test_the_tools_reject_blank_args_and_unknown_targets(tmp_path: Path) -> None:
    """空正文是 `TOOL_ARGS_INVALID`；寻址不到是 `TEAM_TARGET_UNKNOWN`（两类事实两个词）。"""
    state, lead = _lead(tmp_path, [DONE])
    _member(tmp_path, state, lead)

    blank = await _call(lead.env, "send_message", {"to": "builder", "content": "   "})
    unknown = await _call(lead.env, "send_message", {"to": "nobody", "content": "在吗"})
    unwaitable = await _call(lead.env, "wait_agent", {"to": "nobody"})
    uninterruptible = await _call(lead.env, "interrupt_agent", {"to": "nobody"})

    assert blank.result.outcome == "TOOL_ARGS_INVALID"
    assert unknown.result.outcome == TEAM_TARGET_UNKNOWN
    assert unwaitable.result.outcome == TEAM_TARGET_UNKNOWN
    assert uninterruptible.result.outcome == TEAM_TARGET_UNKNOWN
    assert state.inboxes == {}


@pytest.mark.asyncio
async def test_the_four_tools_say_so_when_there_is_no_channel(tmp_path: Path) -> None:
    """没有 Team 面的会话调这四个工具：明确失败，不假装成功、不写日志。"""
    _, plain = build_session_env(tmp_path / "plain", "s-plain", FixtureProvider(entries=[]))
    calls: list[tuple[str, dict[str, Any]]] = [
        ("send_message", {"to": "x", "content": "y"}),
        ("list_agents", {}),
        ("wait_agent", {"to": "x"}),
        ("interrupt_agent", {"to": "x"}),
    ]

    for name, args in calls:
        outcome = await _call(plain, name, args)
        assert outcome.result.outcome == "TOOL_IO_FAILED", name

    # 连会话都没有的调用方（内核之外的工具测试）走同一条回落。
    detached = await _call(None, "list_agents", {})
    assert detached.result.outcome == "TOOL_IO_FAILED"


# --- D2：Team 面是 opt-in，不是所有宿主会话的默认能力 ------------------------


def _tool_names(env: SessionEnv) -> set[str]:
    registry = env.components.tool.registry
    assert registry is not None
    return {definition.name for definition in registry.definitions()}


TEAM_TOOLS = {"send_message", "list_agents", "wait_agent", "interrupt_agent"}


@pytest.mark.asyncio
async def test_a_session_without_the_team_preset_has_no_team_tools(tmp_path: Path) -> None:
    """没选 Team preset 的宿主会话：通道是空的，工具表里没有那四个工具。"""
    (tmp_path / "preset").mkdir()
    plain_state, plain = _lead(tmp_path, [DONE], team=False)
    preset_state, preset = _lead(tmp_path / "preset", [DONE])

    assert plain.env.components.team is None
    assert _tool_names(plain.env) & TEAM_TOOLS == set()
    assert preset.env.components.team is not None
    assert _tool_names(preset.env) >= TEAM_TOOLS
    # 普通会话仍然可以有自己的 roster（空的），但发不出消息。
    assert plain_state.team.roster(plain.env) == []
    assert preset_state.team.roster(preset.env) == []


def test_a_lead_session_start_records_the_wired_tool_face(tmp_path: Path) -> None:
    """ISSUE-1：`session/start.tools` 与 Lead 实际可调用的工具面逐项相同（不是数量相同）。"""
    _, lead = _lead(tmp_path, [DONE])

    start = next(record for record in _records(lead.log) if record.type == "session/start")
    recorded = start.payload["tools"]
    actual = {spec.name for spec in lead.env.components.tool.specs()}

    assert isinstance(recorded, list)
    assert actual >= SHARED_TEAM_NAMES
    assert "answer_question" in actual and "ask_lead" not in actual
    assert set(recorded) == actual


@pytest.mark.asyncio
async def test_a_plain_subagent_never_sees_the_team_tools(tmp_path: Path) -> None:
    """D2 的探针：普通会话派生的 subagent，`session/start` 的工具表里没有 Team 四件套。"""
    state, plain = _lead(tmp_path, [DONE], team=False)
    outcome = await dispatch_call(
        plain.env.settings.workspace,
        "subagent",
        {"task": "试着给队友发消息"},
        registry=ToolRegistry([*team_tool_definitions(), *subagent_tool_definitions()]),
        session=plain.env,
    )
    assert outcome.result.outcome == "OK"

    child_tables = [
        set(start.payload.get("tools") or [])
        for path in (tmp_path / "sessions").glob("*.jsonl")
        for start in [next((r for r in _records_at(path) if r.type == "session/start"), None)]
        if start is not None and start.payload.get("parent_session_id") == plain.log.session_id
    ]
    assert child_tables, "没找到子会话的 session/start"
    assert all(table & TEAM_TOOLS == set() for table in child_tables)
    assert state.children == {}


# --- ADR-0072 的另外两处消费者：标题派生与召回 ------------------------------
@pytest.mark.asyncio
async def test_an_agent_message_does_not_become_the_session_title(tmp_path: Path) -> None:
    """ADR-0072 消费者一：标题派生只认人类消息，队友消息抢不走标题。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    _, member, _ = _member(tmp_path, state, lead)

    first = submit_message(lead, "人的第一句")
    assert isinstance(first, MessageAccepted) and first.queued is False
    state.team.deliver(sender=member, target=lead.log.session_id, content="队友的长篇大论")
    await _drain(lead)

    assert lead.title == "人的第一句"


def test_an_agent_message_is_recallable_and_is_not_a_goal_round(tmp_path: Path) -> None:
    """ADR-0072 消费者二/三：`agent` 消息可被召回，且不参与目标轮次校验。"""
    assert "user/message" in SEARCHABLE_TYPES

    log = EventLog.create(tmp_path / "recall", session_id="s-recall")
    assert isinstance(log, EventLog)
    log.append("session/start", {"prompt": "", "entry": "host"})
    log.append("turn/start", {"turn_id": "s1"})
    log.append(
        "user/message",
        {
            "turn_id": "s1",
            "content": "队友说：补丁在第三行",
            "source": {"kind": "agent", "from_session_id": "s-lead"},
        },
    )
    log.append("turn/end", {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 0})

    assert goal_round_defect(_records(log)) is None


# --- S3-B 问题通道：成员问、Lead 答 ----------------------------------------


QUESTION = "用方案 A 还是方案 B"
ASK_CALL: dict[str, Any] = {
    "content": "问 Lead",
    "finish_reason": "tool_calls",
    "tool_calls": [
        {
            "id": "q1",
            "name": "ask_lead",
            "arguments": {"question": QUESTION, "options": ["A", "B"], "task_id": "t1"},
        }
    ],
}


def _types(path: Path) -> list[str]:
    return [record.type for record in _records_at(path)]


async def _suspended_member(
    tmp_path: Path, *, routing: str = "lead", approval_timeout: float = 300.0
) -> tuple[HostState, HostSession, Path]:
    """一个**经生产路径**建出、卡在 `ask_lead` 里的成员：等 `tool/call` 落盘后返回。

    Lead 在这里被标成 `running`：问题只进它的收件箱、不额外起一轮（那一轮会抢消费
    fixture，判据钉的是成员侧）。Lead 收件箱的内容由 B8 单独钉。
    """
    state, lead = _lead(
        tmp_path, [ASK_CALL, DONE], routing=routing, approval_timeout=approval_timeout
    )
    lead.status = "running"
    outcome = lead.env.components.subagent.spawn_member(
        SubagentRequest(task="问 Lead 一个问题", name="scout"),
        lead.env,
        parent_tool_call_id="c1",
    )
    assert outcome.status == "ok", outcome
    path = lead.log.path.with_name(f"{outcome.session_id}.jsonl")
    await _until(
        lambda: (
            path.exists()
            and "tool/call" in _types(path)
            and (routing == "off" or bool(state.member_questions))
        ),
        "成员没有走到 ask_lead",
    )
    return state, lead, path


async def _until(predicate: Any, message: str, timeout: float = 5.0) -> None:
    """等到谓词为真；超时就按给定的失败文案判定（不静默放过）。"""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError(message)


@pytest.mark.asyncio
async def test_ask_lead_suspends_the_member_turn(tmp_path: Path) -> None:
    """B1 / B3：成员经生产路径拿到 `ask_lead`；调用后轮停在挂起里，没有结果与步/轮收尾。"""
    state, lead, path = await _suspended_member(tmp_path)

    types = _types(path)
    assert types.count("tool/call") == 1
    assert "tool/result" not in types
    assert "step/end" not in types and "turn/end" not in types

    start = next(record for record in _records_at(path) if record.type == "session/start")
    tools = set(start.payload.get("tools") or [])
    assert TEAM_NAMES - {"answer_question"} <= tools

    entry = next(iter(state.member_questions.values()))
    assert (entry.status, entry.task_id) == ("pending", "t1")
    assert (entry.question, entry.answer, entry.answered_by, entry.answered_at) == (
        QUESTION,
        None,
        None,
        None,
    )

    missing = await _call(lead.env, "answer_question", {"question_id": "nope", "answer": "x"})
    assert (missing.result.outcome, len(state.member_questions)) == (QUESTION_NOT_FOUND, 1)

    await state.team.stop(sender=lead.env, target="scout")
    assert state.children == {}


@pytest.mark.asyncio
async def test_the_lead_answer_resumes_the_same_tool_call(tmp_path: Path) -> None:
    """B2 / B4：Lead 作答后同一 `tool_call_id` 拿到 ANSWERED，再答一次是 `QUESTION_NOT_FOUND`。"""
    state, lead, path = await _suspended_member(tmp_path)
    question_id = next(iter(state.member_questions))

    answered = await _call(
        lead.env, "answer_question", {"question_id": question_id, "answer": "用方案 A"}
    )
    again = await _call(
        lead.env, "answer_question", {"question_id": question_id, "answer": "改主意了"}
    )

    assert answered.result.outcome == "OK"
    assert again.result.outcome == QUESTION_NOT_FOUND
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 5.0
    while loop.time() < deadline and "session/end" not in _types(path):
        await asyncio.sleep(0.01)

    results = [record.payload for record in _records_at(path) if record.type == "tool/result"]
    assert [(item["tool_call_id"], item["outcome"], item["content"]) for item in results] == [
        ("q1", "ANSWERED", "用方案 A")
    ]
    assert "step/end" in _types(path) and "turn/end" in _types(path)

    entry = state.member_questions[question_id]
    assert (entry.status, entry.question, entry.answer, entry.answered_by) == (
        "answered",
        QUESTION,
        "用方案 A",
        lead.log.session_id,
    )
    assert entry.answered_at is not None


@pytest.mark.asyncio
async def test_ask_lead_without_a_living_lead_keeps_the_question_unresolved(
    tmp_path: Path,
) -> None:
    """没有在世的 Lead 时立刻 fail-closed：`QUESTION_UNAVAILABLE`，不建账本条目。"""
    state, lead = _lead(tmp_path, [DONE])
    _, member, _ = _member(tmp_path, state, lead)
    del state.sessions[lead.log.session_id]

    delivery = await state.team.ask(sender=member, question=QUESTION, options=(), task_id=None)

    assert (delivery.outcome, state.member_questions) == ("QUESTION_UNAVAILABLE", {})


def _tool_results(path: Path) -> list[dict[str, Any]]:
    return [record.payload for record in _records_at(path) if record.type == "tool/result"]


@pytest.mark.asyncio
async def test_an_unanswered_question_times_out_and_the_member_keeps_going(tmp_path: Path) -> None:
    """B6：等不到回答时以 `TIMED_OUT` 收尾，四个账本字段保持空，成员轮继续走完。

    超时之后同一个 `question_id` 再答一次必须是 `QUESTION_NOT_FOUND`：超时不写答案。
    """
    state, lead, path = await _suspended_member(tmp_path, approval_timeout=0.05)
    await _until(lambda: "tool/result" in _types(path), "提问没有在超时后落结果")
    question_id = next(iter(state.member_questions))

    assert [(item["tool_call_id"], item["outcome"]) for item in _tool_results(path)] == [
        ("q1", TIMED_OUT)
    ]
    entry = state.member_questions[question_id]
    assert (entry.status, entry.answer, entry.answered_by, entry.answered_at) == (
        "timed_out",
        None,
        None,
        None,
    )
    late = await _call(lead.env, "answer_question", {"question_id": question_id, "answer": "迟到"})
    assert late.result.outcome == QUESTION_NOT_FOUND
    await _until(lambda: "turn/end" in _types(path), "成员没有在超时后继续收轮")

    await state.team.stop(sender=lead.env, target="scout")


@pytest.mark.asyncio
async def test_a_new_attempt_of_the_same_task_invalidates_the_old_question(tmp_path: Path) -> None:
    """B7：同一个 `task_id` 的新提问把旧问题作废成 `INVALIDATED`，旧 id 不再可答。"""
    state, lead, path = await _suspended_member(tmp_path)
    old_id = next(iter(state.member_questions))
    _, other, _ = _member(tmp_path, state, lead, session_id="s-other", name="other")

    attempt = asyncio.create_task(
        state.team.ask(sender=other, question="改用方案 B 吗", options=(), task_id="t1")
    )
    await _until(lambda: len(state.member_questions) == 2, "新 attempt 没有登记自己的问题")
    await _until(lambda: "tool/result" in _types(path), "旧提问没有作废落结果")

    new_id = next(key for key in state.member_questions if key != old_id)
    assert new_id != old_id
    assert state.member_questions[old_id].status == "invalidated"
    assert [(item["tool_call_id"], item["outcome"]) for item in _tool_results(path)] == [
        ("q1", INVALIDATED)
    ]
    stale = await _call(lead.env, "answer_question", {"question_id": old_id, "answer": "旧的"})
    assert stale.result.outcome == QUESTION_NOT_FOUND

    answered = await _call(
        lead.env, "answer_question", {"question_id": new_id, "answer": "用方案 B"}
    )
    assert (answered.result.outcome, (await attempt).outcome) == ("OK", ANSWERED)

    await state.team.stop(sender=lead.env, target="scout")
    await state.team.stop(sender=lead.env, target="other")


@pytest.mark.asyncio
async def test_the_lead_routing_hands_the_question_to_the_lead_not_to_a_human(
    tmp_path: Path,
) -> None:
    """B8 默认档：问题进 Lead 的收件箱（带 `question_id`），人的问答门一次都没被问。"""
    state, lead, _path = await _suspended_member(tmp_path)
    question_id = next(iter(state.member_questions))

    inbox = [message.content for message in state.inbox(lead.log.session_id)]
    assert len(inbox) == 1
    assert question_id in inbox[0] and "answer_question" in inbox[0] and "提问" in inbox[0]
    assert lead.questions == {}

    await state.team.stop(sender=lead.env, target="scout")


@pytest.mark.asyncio
async def test_the_human_routing_asks_the_human_once_per_question(tmp_path: Path) -> None:
    """B8「一律上人」档：问题直接投给根会话的问答门，Lead 收不到这条问题。"""
    state, lead, path = await _suspended_member(tmp_path, routing="human")
    question_id = next(iter(state.member_questions))
    await _until(lambda: question_id in lead.questions, "问题没有投给人的问答门")

    assert list(lead.questions) == [question_id]
    assert [
        message for message in state.inbox(lead.log.session_id) if "提问" in message.content
    ] == []

    assert resolve_question(lead, question_id, answer="用方案 B") is True
    await _until(lambda: "tool/result" in _types(path), "人的回答没有回到成员那次调用")
    assert [
        (item["tool_call_id"], item["outcome"], item["content"]) for item in _tool_results(path)
    ] == [("q1", ANSWERED, "用方案 B")]

    await state.team.stop(sender=lead.env, target="scout")


@pytest.mark.asyncio
async def test_the_off_routing_turns_the_question_away_without_suspending(tmp_path: Path) -> None:
    """B8「关闭」档：`ask_lead` 不挂起，立刻 `QUESTION_UNAVAILABLE`，账本一条不建。"""
    state, lead, path = await _suspended_member(tmp_path, routing="off")
    await _until(lambda: "tool/result" in _types(path), "关闭档没有立刻落结果")

    assert [(item["tool_call_id"], item["outcome"]) for item in _tool_results(path)] == [
        ("q1", "QUESTION_UNAVAILABLE")
    ]
    assert state.member_questions == {}
    assert [
        message for message in state.inbox(lead.log.session_id) if "提问" in message.content
    ] == []

    await state.team.stop(sender=lead.env, target="scout")


@pytest.mark.asyncio
async def test_answering_a_question_does_not_settle_a_member_approval(tmp_path: Path) -> None:
    """B5：`answer_question` 只回问题；成员的未决审批仍只有 HTTP 审批端点能了结。

    成员的审批面由 S3-A 提供（`ChildEntry.approvals`）：S3-A 未合入时条目上没有这张表，
    这条判据是惰性的，契约卡 2 记为「待确认」；合入后它才真正杀死「Lead 代批」的变异。
    """
    state, lead, path = await _suspended_member(tmp_path)
    child = state.children[path.stem]
    pending: asyncio.Future[bool | None] = asyncio.get_running_loop().create_future()
    setattr(child, "approvals", {"call-x": pending})  # noqa: B010 - S3-A 之前条目上没有这张表

    question_id = next(iter(state.member_questions))
    await _call(lead.env, "answer_question", {"question_id": question_id, "answer": "用 A"})

    assert child.approvals == {"call-x": pending}
    assert pending.done() is False

    await state.team.stop(sender=lead.env, target="scout")
