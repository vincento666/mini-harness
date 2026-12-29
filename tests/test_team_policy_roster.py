"""C-10 `agent-team-policy-and-roster`：成员的创建、命名、额度、存活与回收。

判据钉外部可观察值：`tool/result` 的结果词、`GET /sessions` 形状里的十键、roster 的
名字与状态、子日志的事件类型与末条、`DelegationState.active`。seam ① / ② / ⑦。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

from mini_harness.components import DEFAULT_COMPONENTS, with_team
from mini_harness.events import read_events
from mini_harness.events.fold import fold_plan_mode, fold_plan_state
from mini_harness.events.record import EventRecord
from mini_harness.loop import ENTRY_SUBAGENT, run_session_env
from mini_harness.loop.settings import TeamBudget
from mini_harness.provider import FixtureProvider
from mini_harness.session.delegation import MAX_ACTIVE_SUBAGENTS, MAX_MEMBERS
from mini_harness.session.host import (
    HostState,
    child_finished,
    close_session,
    derive_member_status,
    register_child_started,
    roster_of,
    stop_members,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.assistant import assistant_tool_definitions
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.subagent import DefaultSubagentPolicy
from mini_harness.tools.team_messaging import team_tool_definitions
from test_team_messaging import DONE, _BlockingProvider, _drain, _lead
from tool_harness import build_session_env, dispatch_call

#: C-03 / C-06 的读面十键：成员不加键。
TEN_KEYS = {
    "session_id",
    "title",
    "status",
    "workspace",
    "created_at",
    "last_seq",
    "turns",
    "parent_session_id",
    "depth",
    "parent_tool_call_id",
}


def _team_call(session: Any, name: str, arguments: dict[str, Any], **options: Any) -> Any:
    return dispatch_call(
        Path(session.settings.workspace),
        name,
        arguments,
        registry=ToolRegistry(team_tool_definitions()),
        session=session,
        **options,
    )


def _member(state: HostState, name: str) -> Any:
    return next(entry for entry in state.children.values() if entry.name == name)


def _session_ids(state: HostState, name: str) -> str:
    return str(_member(state, name).log.session_id)


def _log_files(tmp_path: Path) -> list[str]:
    return sorted(path.name for path in (tmp_path / "sessions").glob("*.jsonl"))


async def _wait_until(predicate: Callable[[], bool], *, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("条件在超时内没有成立")


def _status(members: list[Any], name: str) -> str | None:
    return next((member.status for member in members if member.name == name), None)


# --- 1. 创建面（seam ⑦） ---------------------------------------------------


async def test_a_spawned_member_is_visible_and_listed(tmp_path: Path) -> None:
    """A2 / S1：建成后立刻有一条 `running` / `depth=1` / 父是 Lead 的条目，十键不变。"""
    state, lead = _lead(tmp_path, [DONE])
    # 成员要停在 running 才可判：换一个阻塞到取消的 provider。
    lead.env = replace(lead.env, provider=_BlockingProvider())

    result = await _team_call(
        lead.env, "team_spawn", {"name": "scout", "task": "读 AGENTS.md 首段"}
    )

    assert result.result.outcome == "OK"
    entry = _member(state, "scout")
    assert (entry.depth, entry.parent_session_id) == (1, lead.log.session_id)
    view = entry.view()
    assert set(view) == TEN_KEYS
    assert "name" not in view and "preset" not in view
    assert view["status"] == "running"
    listed = await _team_call(lead.env, "list_agents", {})
    assert [item["name"] for item in listed.result.meta["agents"]] == ["scout"]
    assert listed.result.meta["max_members"] == MAX_MEMBERS

    # Lead 先收尾：成员收尾通知因此不再唤醒它，测试不会留下一个挂起的 Lead 轮。
    assert close_session(lead) is None
    assert (await state.team.stop(sender=lead.env, target="scout")).outcome == "OK"


async def test_a_duplicate_member_name_is_refused_without_a_child_log(tmp_path: Path) -> None:
    """A3 / S2：同 roster 重名 → `TEAM_NAME_TAKEN`，无新日志、无新条目、第一个不变。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    assert (
        await _team_call(lead.env, "team_spawn", {"name": "scout", "task": "先来"})
    ).result.outcome == "OK"
    await _wait_until(lambda: _status(roster_of(state, lead.log.session_id), "scout") == "idle")
    before_logs = _log_files(tmp_path)
    first = _member(state, "scout")
    first_seq = first.log.last_seq

    refused = await _team_call(lead.env, "team_spawn", {"name": "scout", "task": "再来"})

    assert refused.result.outcome == "TEAM_NAME_TAKEN"
    assert "scout" in refused.result.content
    assert _log_files(tmp_path) == before_logs
    assert len([entry for entry in state.children.values() if entry.name == "scout"]) == 1
    assert first.log.last_seq == first_seq
    assert (await state.team.stop(sender=lead.env, target="scout")).outcome == "OK"
    await _drain(lead)


async def test_a_refused_registration_leaves_no_half_registered_child(tmp_path: Path) -> None:
    """A3 兜底：登记函数返回假时取消回滚，不留「在跑但不在 roster」的子会话。"""
    state, lead = _lead(tmp_path, [DONE])
    lead.env.delegation.on_child_started = lambda *args, **kwargs: False
    before_logs = _log_files(tmp_path)

    refused = await _team_call(lead.env, "team_spawn", {"name": "scout", "task": "建不出来"})

    assert refused.result.outcome == "TEAM_NAME_TAKEN"
    assert state.children == {}
    assert lead.env.delegation.active == 0
    assert _log_files(tmp_path) == before_logs


# --- 2. 额度（seam ⑦） -----------------------------------------------------


def test_max_members_is_the_same_account_as_the_delegation_limit() -> None:
    """A4：`MAX_MEMBERS` 引用委派上限；策略默认值也取它，不另抄字面量。"""
    assert MAX_MEMBERS == MAX_ACTIVE_SUBAGENTS
    assert DefaultSubagentPolicy().max_active == MAX_MEMBERS


async def test_the_third_member_is_refused_when_the_limit_is_two(tmp_path: Path) -> None:
    """A4 / S3：上限改成 2 时第 3 个被拒，证明产品读的是策略额度而不是字面量。"""
    state, lead = _lead(tmp_path, [DONE, DONE, DONE, DONE])
    policy = replace(lead.env.components.subagent, max_active=2)
    lead.env = replace(lead.env, components=replace(lead.env.components, subagent=policy))

    for name in ("first", "second"):
        assert (
            await _team_call(lead.env, "team_spawn", {"name": name, "task": "任务"})
        ).result.outcome == "OK"
    before_logs = _log_files(tmp_path)

    refused = await _team_call(lead.env, "team_spawn", {"name": "third", "task": "任务"})

    assert refused.result.outcome == "ACTIVATION_LIMIT_REACHED"
    assert _log_files(tmp_path) == before_logs
    assert lead.env.delegation.active == 2
    await stop_members(state, root_session_id=lead.log.session_id)
    await _drain(lead)


async def test_the_ninth_member_is_refused_without_an_entry(tmp_path: Path) -> None:
    """A4：额度已满时第 9 个是结果词，不产生条目、不建子日志。"""
    state, lead = _lead(tmp_path, [DONE])
    lead.env.delegation.active = MAX_MEMBERS
    before_logs = _log_files(tmp_path)

    refused = await _team_call(lead.env, "team_spawn", {"name": "ninth", "task": "任务"})

    assert refused.result.outcome == "ACTIVATION_LIMIT_REACHED"
    assert state.children == {}
    assert _log_files(tmp_path) == before_logs


# --- 3. 存活与回收（seam ①） -----------------------------------------------


async def test_a_member_idles_between_turns_and_a_message_wakes_it(tmp_path: Path) -> None:
    """A5 / S4：轮收尾后停 `idle`（不是 `ended`），来消息后开新轮；`team_stop` 后 `ended`。"""
    state, lead = _lead(tmp_path, [DONE, DONE, DONE])
    assert (
        await _team_call(lead.env, "team_spawn", {"name": "scout", "task": "第一轮"})
    ).result.outcome == "OK"
    await _wait_until(lambda: _status(roster_of(state, lead.log.session_id), "scout") == "idle")
    entry = _member(state, "scout")
    records = read_events(entry.log.path)
    assert [record.type for record in records][-1] == "turn/end"
    assert entry.live_turns() == 1
    # `wait_agent` 对 idle 成员立即返回（它已经完成一轮，不挂满超时）。
    assert (await state.team.wait(sender=lead.env, target="scout", timeout=5)).outcome == "OK"

    assert state.team.deliver(sender=lead.env, target="scout", content="再来一轮").outcome == "OK"
    await _wait_until(lambda: entry.live_turns() == 2 and derive_member_status(entry) == "idle")

    messages = [
        record.payload
        for record in read_events(entry.log.path)
        if record.type == "user/message" and record.payload.get("source") != "skill-catalog"
    ]
    assert [payload["content"] for payload in messages] == ["再来一轮"]
    assert messages[-1]["source"]["kind"] == "agent"

    stopped = await _team_call(lead.env, "team_stop", {"name": "scout"})

    assert stopped.result.outcome == "OK"
    assert "scout" not in {item.name for item in roster_of(state, lead.log.session_id)}
    assert state.index[entry.log.session_id]["status"] == "ended"
    assert read_events(entry.log.path)[-1].type == "session/end"
    again = await _team_call(lead.env, "team_stop", {"name": "scout"})
    assert again.result.outcome == "TEAM_TARGET_UNKNOWN"
    await _drain(lead)  # 收尾通知把 Lead 唤醒；等它自己收尾，别留半轮


async def test_a_budget_cut_member_does_not_wait_for_more_messages(tmp_path: Path) -> None:
    """A8 / S5：`TEAM_BUDGET_EXCEEDED` 是收尾理由，成员不会因此再等一条消息。"""
    state, lead = _lead(tmp_path, [DONE])
    entry = {
        "content": "花光预算",
        "finish_reason": "stop",
        "usage": {"input_tokens": 90, "output_tokens": 10},
    }
    log, env = build_session_env(
        tmp_path / "children",
        "s-budgeted",
        FixtureProvider(entries=[entry]),
        team_budget=TeamBudget(max_tokens=50),
        components=with_team(DEFAULT_COMPONENTS, state.team),
    )
    env = replace(
        env,
        settings=replace(
            env.settings,
            parent_session_id=lead.log.session_id,
            depth=1,
            team_member_name="budgeted",
        ),
    )
    cancel = asyncio.Event()
    assert register_child_started(state, env, "c1", "任务", cancel, name="budgeted") is True

    outcome = await asyncio.wait_for(
        run_session_env(prompt="任务", entry=ENTRY_SUBAGENT, env=env, cancel=cancel), timeout=5
    )
    child_finished(state, env)

    assert outcome.stop_reason == "TEAM_BUDGET_EXCEEDED"
    records = read_events(log.path)
    assert records[-1].type == "session/end"
    assert records[-1].payload["stop_reason"] == "TEAM_BUDGET_EXCEEDED"
    assert sum(1 for record in records if record.type == "turn/start") == 1


async def test_the_root_close_reclaims_every_member(tmp_path: Path) -> None:
    """A6 / S8：根会话收尾带走它的 roster，两个 idle 成员都变 `ended`、无残留。"""
    state, lead = _lead(tmp_path, [DONE, DONE, DONE])
    for name in ("alpha", "beta"):
        assert (
            await _team_call(lead.env, "team_spawn", {"name": name, "task": "任务"})
        ).result.outcome == "OK"
    await _wait_until(
        lambda: (
            {
                member.name
                for member in roster_of(state, lead.log.session_id)
                if member.status == "idle"
            }
            == {"alpha", "beta"}
        )
    )
    ids = {name: _session_ids(state, name) for name in ("alpha", "beta")}

    # 轮末回执会把空闲的 Lead 唤醒开轮（`change/member-session-inbox`）：等它把两条回执都
    # 消费完再收尾，否则收尾撞上「会话正在跑一轮」——那是并发事实，不是本判据要验的东西。
    await _wait_until(lambda: lead.status == "idle" and not state.inbox(lead.log.session_id))
    assert close_session(lead) is None
    await stop_members(state, root_session_id=lead.log.session_id)

    assert state.children == {}
    for session_id in ids.values():
        assert state.index[session_id]["status"] == "ended"


# --- 4. 工具面与边界（seam ②） ---------------------------------------------


def test_the_member_tools_are_team_only(tmp_path: Path) -> None:
    """A1：`team_spawn` / `team_stop` 只出现在有 Team 通道的会话工具表。"""
    (tmp_path / "wired").mkdir()
    (tmp_path / "plain").mkdir()
    _, wired = _lead(tmp_path / "wired", [DONE])
    _, plain = _lead(tmp_path / "plain", [DONE], team=False)

    wired_names = {spec.name for spec in wired.env.components.tool.specs()}
    plain_names = {spec.name for spec in plain.env.components.tool.specs()}
    assert {"team_spawn", "team_stop"} <= wired_names
    assert {"team_spawn", "team_stop"}.isdisjoint(plain_names)


async def test_an_unknown_preset_or_bad_name_is_invalid_args(tmp_path: Path) -> None:
    """A1：preset 只认既有白名单，名字只认小写形状；两者都是 `TOOL_ARGS_INVALID`、无条目。"""
    state, lead = _lead(tmp_path, [DONE])
    policy = replace(lead.env.components.subagent, allowed=frozenset({"explorer"}))
    lead.env = replace(lead.env, components=replace(lead.env.components, subagent=policy))

    bad_preset = await _team_call(
        lead.env, "team_spawn", {"name": "scout", "task": "任务", "preset": "ghost"}
    )
    bad_name = await _team_call(lead.env, "team_spawn", {"name": "Scout", "task": "任务"})

    assert bad_preset.result.outcome == "TOOL_ARGS_INVALID"
    assert bad_preset.result.content.startswith("未知的 preset：ghost")
    assert bad_name.result.outcome == "TOOL_ARGS_INVALID"
    assert state.children == {}


async def test_plan_mode_denies_team_spawn_without_a_child_log(tmp_path: Path) -> None:
    """A7 / S7：计划模式下 `team_spawn` 是 `DENIED_BY_PLAN`，前缀与 subagent 同词。"""
    _, lead = _lead(tmp_path, [DONE])
    before_logs = _log_files(tmp_path)

    outcome = await _team_call(
        lead.env, "team_spawn", {"name": "scout", "task": "任务"}, plan_active=True
    )

    assert outcome.result.outcome == "DENIED_BY_PLAN"
    assert outcome.result.content == "计划模式：先提交计划并获批准，再派生或终止执行体。"
    assert _log_files(tmp_path) == before_logs


async def test_plan_mode_denies_team_stop_and_keeps_the_member(tmp_path: Path) -> None:
    """A 案：计划模式下 `team_stop` 与 `team_spawn` 同规——`DENIED_BY_PLAN`、存活状态不变。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    assert (
        await _team_call(lead.env, "team_spawn", {"name": "scout", "task": "任务"})
    ).result.outcome == "OK"
    await _wait_until(lambda: _status(roster_of(state, lead.log.session_id), "scout") == "idle")

    outcome = await _team_call(lead.env, "team_stop", {"name": "scout"}, plan_active=True)

    assert outcome.result.outcome == "DENIED_BY_PLAN"
    assert outcome.result.content == "计划模式：先提交计划并获批准，再派生或终止执行体。"
    assert _status(roster_of(state, lead.log.session_id), "scout") == "idle"

    assert close_session(lead) is None
    assert (await state.team.stop(sender=lead.env, target="scout")).outcome == "OK"


async def test_plan_mode_does_not_deny_messaging_or_observation(tmp_path: Path) -> None:
    """A 案只留三条硬拦：消息与观察四件不被计划模式拒（`send_message` 绕行口是已知代价）。"""
    _, lead = _lead(tmp_path, [DONE])
    calls = (
        ("send_message", {"to": "nobody", "content": "有人吗"}),
        ("list_agents", {}),
        ("wait_agent", {"to": "nobody", "timeout_seconds": 0.1}),
        ("interrupt_agent", {"to": "nobody"}),
    )
    outcomes = {
        name: (await _team_call(lead.env, name, arguments, plan_active=True)).result.outcome
        for name, arguments in calls
    }

    assert "DENIED_BY_PLAN" not in set(outcomes.values()), outcomes
    assert outcomes["list_agents"] == "OK"


async def test_a_member_keeps_its_own_plan_state(tmp_path: Path) -> None:
    """A 案作用域：父进计划模式后，已派生的成员照自己日志里的状态派发（`plan` 是会话级）。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    assert (
        await _team_call(lead.env, "team_spawn", {"name": "scout", "task": "任务"})
    ).result.outcome == "OK"
    await _wait_until(lambda: _status(roster_of(state, lead.log.session_id), "scout") == "idle")

    assert isinstance(lead.log.append("plan/mode", {"active": True, "policy": "v1"}), EventRecord)

    member = _member(state, "scout")
    prefix = read_events(member.log.path)
    assert "plan/mode" not in {record.type for record in prefix}
    assert fold_plan_state(prefix) == (False, None)

    written = await dispatch_call(
        Path(member.workspace),
        "write",
        {"file_path": "member.md", "content": "x"},
        registry=ToolRegistry(file_tool_definitions()),
        plan_active=fold_plan_mode(prefix),
    )
    assert written.result.outcome == "OK", written.result.content

    refused = await dispatch_call(
        Path(member.workspace),
        "exit_plan_mode",
        {"plan": "# 计划"},
        registry=ToolRegistry(assistant_tool_definitions()),
        plan_active=fold_plan_mode(prefix),
    )
    assert refused.result.outcome == "TOOL_ARGS_INVALID"

    assert close_session(lead) is None
    assert (await state.team.stop(sender=lead.env, target="scout")).outcome == "OK"


async def test_a_member_cannot_spawn_another_member(tmp_path: Path) -> None:
    """A7：成员再调 `team_spawn` → `DEPTH_EXCEEDED`，不建子日志。"""
    _, env = build_session_env(tmp_path / "depth", "s-member", FixtureProvider(entries=[]))
    member_env = replace(env, settings=replace(env.settings, depth=1, parent_session_id="s-lead"))

    outcome = await _team_call(member_env, "team_spawn", {"name": "grandchild", "task": "任务"})

    assert outcome.result.outcome == "DEPTH_EXCEEDED"
    assert [path.name for path in (tmp_path / "depth").glob("*.jsonl")] == ["s-member.jsonl"]
