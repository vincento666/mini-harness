"""BL-03 `agent-team-idle-reclaim`：成员的空闲上限（seam ②、⑥、⑦）。

判据钉值：默认 `0` 关闭时的静默窗口、超时后 `session/end` 与它的 `stop_reason`、
`GET /sessions` 的 `status`、活表与 `DelegationState` 的收敛、Lead 的完成通知条数、
取消优先时的「收尾唯一」。`N = 0.3 s`；判「发生了」用轮询 + 硬上限（≤5N），判「没发生」用
静默窗口（10N = 3 s，20 ms 采样）。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HostServer
from mini_harness.config.assembly import (
    build_team_budget,
    build_team_idle_timeout,
    build_team_max_members,
)
from mini_harness.config.load import ConfigFailure
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.vocabulary import is_known_type
from mini_harness.loop import SessionEnv
from mini_harness.session.assembly import AssemblyRequest, Failure, assemble
from mini_harness.session.host import (
    MEMBER_STOP_TIMEOUT_SECONDS,
    HostSession,
    HostState,
    create_session,
    stop_members,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.team_messaging import team_tool_definitions
from test_team_restart_semantics import ROOT_START_KEYS
from tool_harness import DONE, dispatch_call

#: 时间预算：判据里所有时长都由它派生。
N = 0.3
TOKEN = "idle-reclaim-" + "r" * 32
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _config(tmp_path: Path, *, idle: float | None) -> str:
    """写一份 `mini.config.toml`；`idle` 为 `None` 时**不写**那个键（默认关闭）。"""
    lines = ["[team]", "enabled = true"]
    if idle is not None:
        lines.append(f"idle_timeout_seconds = {idle}")
    path = tmp_path / "mini.config.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def _request(tmp_path: Path, *, idle: float | None) -> AssemblyRequest:
    fixture = tmp_path / "turns.json"
    fixture.write_text(json.dumps([DONE] * 8), encoding="utf-8")
    (tmp_path / "workspace").mkdir(parents=True, exist_ok=True)
    return AssemblyRequest(
        workspace=str(tmp_path / "workspace"),
        config=_config(tmp_path, idle=idle),
        provider="mock",
        fixture=str(fixture),
        session_dir=str(tmp_path / "sessions"),
        approval="auto",
    )


def _lead(tmp_path: Path, *, idle: float | None) -> tuple[HostState, HostSession]:
    """一个挂了 Team 通道的 Lead；`[team] idle_timeout_seconds` 来自配置文件。"""
    request = _request(tmp_path, idle=idle)
    state = HostState(defaults=request, allow_auto_approval=True)
    handle = create_session(state, request, {})
    assert isinstance(handle, HostSession), handle
    return state, handle


async def _call(env: SessionEnv, name: str, arguments: dict[str, object]) -> Any:
    return await dispatch_call(
        Path(env.settings.workspace),
        name,
        arguments,
        registry=ToolRegistry(team_tool_definitions()),
        session=env,
    )


def _records(log: EventLog) -> list[EventRecord]:
    got = read_events(log.path)
    assert isinstance(got, list), got
    return got


def _types(log: EventLog) -> list[str]:
    return [record.type for record in _records(log)]


async def _wait_until(
    predicate: Any, *, what: str, timeout: float = MEMBER_STOP_TIMEOUT_SECONDS
) -> None:
    """轮询到判据成立；超过硬上限即失败。"""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.02)
    raise AssertionError(f"{timeout:g} s 内没有等到：{what}")


async def _idle_member(state: HostState, lead: HostSession, name: str = "scout") -> str:
    """经 `team_spawn` 建一名成员，并等到它跑完第一轮停在 `idle`。"""
    spawned = await _call(lead.env, "team_spawn", {"name": name, "task": f"{name} 的任务"})
    assert spawned.result.outcome == "OK", spawned.result
    session_id = next(sid for sid, entry in state.children.items() if entry.name == name)
    await _wait_until(
        lambda: _types(state.children[session_id].log)[-1:] == ["turn/end"],
        what=f"成员 {name} 停在 idle",
    )
    return session_id


async def _serve(state: HostState) -> TestClient:
    server = HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)
    client = TestClient(TestServer(server._application))
    await client.start_server()
    return client


async def _cleanup(state: HostState, lead: HostSession) -> None:
    """失败路径也要把成员停掉并等 Lead 的通知轮走完，否则 pytest 收尾会干等。"""
    await stop_members(state, root_session_id=lead.log.session_id)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 10.0
    while lead.status == "running":
        task = lead.task
        if task is None:
            await asyncio.sleep(0.01)
            continue
        await asyncio.wait_for(asyncio.shield(task), timeout=max(deadline - loop.time(), 0.01))


def _agent_notices(lead: HostSession) -> list[dict[str, Any]]:
    """Lead 收到的「队友说完了」：`user/message` 里 `source.kind == "agent"` 的那几条。"""
    return [
        record.payload
        for record in _records(lead.log)
        if record.type == "user/message"
        and isinstance(record.payload.get("source"), dict)
        and record.payload["source"].get("kind") == "agent"
    ]


# --- I1：超时真的回收（主判据） --------------------------------------------


async def test_the_idle_timeout_reclaims_the_member_and_returns_the_quota(
    tmp_path: Path,
) -> None:
    state, lead = _lead(tmp_path, idle=N)
    assert lead.env.settings.team_idle_seconds == N  # 配置真的落到了设置里
    client = await _serve(state)
    try:
        session_id = await _idle_member(state, lead)
        member_log = state.children[session_id].log

        await _wait_until(
            lambda: session_id not in state.children, what="超时后活条目被摘除", timeout=5 * N
        )

        assert _types(member_log)[-1] == "session/end"
        listed = await client.get("/sessions", headers=HEADERS)
        assert listed.status == 200
        entries = {item["session_id"]: item for item in (await listed.json())["sessions"]}
        assert entries[session_id]["status"] == "ended"
        # 额度与活表都收敛了：回收沿的是既有收尾回调，不需要宿主另写一条路径。
        assert lead.env.delegation.active == 0
        assert lead.env.delegation.member_tasks == {}
        assert [
            entry for entry in state.children.values() if entry.roster_root == lead.log.session_id
        ] == []
        # 通知仍是一条（C-07 的完成通知），不多不少；轮末回执是另一条，按前缀分开数
        # （回执由 `change/member-session-inbox` 引入，收尾通知的条数口径不变）。
        notices = _agent_notices(lead)
        receipts = [item for item in notices if " 第 1 轮收尾：" in str(item["content"])]
        finish = [item for item in notices if " 第 1 轮收尾：" not in str(item["content"])]
        assert len(finish) == 1
        assert len(receipts) == 1
    finally:
        await client.close()
        await _cleanup(state, lead)


# --- I2：默认 0 = 逐点等价基线（关键反例） ---------------------------------


async def test_the_default_zero_keeps_the_member_idle(tmp_path: Path) -> None:
    state, lead = _lead(tmp_path, idle=None)
    assert lead.env.settings.team_idle_seconds == 0.0
    try:
        session_id = await _idle_member(state, lead)
        entry = state.children[session_id]
        before_seq = entry.log.last_seq
        before_bytes = Path(entry.log.path).read_bytes()

        # 静默窗口：判「没发生」不能只核一次（轮询步长 20 ms，10N = 3 s 足够宽松）。
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 10 * N
        while loop.time() < deadline:
            assert entry.log.last_seq == before_seq
            assert "session/end" not in _types(entry.log)
            await asyncio.sleep(0.02)

        assert session_id in state.children
        assert Path(entry.log.path).read_bytes() == before_bytes
    finally:
        await _cleanup(state, lead)


# --- I3：超时前收到消息就不回收 --------------------------------------------


async def test_a_message_before_the_deadline_opens_a_new_turn(tmp_path: Path) -> None:
    state, lead = _lead(tmp_path, idle=N)
    try:
        session_id = await _idle_member(state, lead)
        member_log = state.children[session_id].log
        turns_before = _types(member_log).count("turn/start")

        sent = await _call(lead.env, "send_message", {"to": "scout", "content": "再说一句"})
        assert sent.result.outcome == "OK", sent.result

        await _wait_until(
            lambda: _types(member_log).count("turn/start") == turns_before + 1,
            what="消息把成员唤醒开新轮",
            timeout=5 * N,
        )
        # 开新轮的那一刻还没被回收，条目也还在（回收只发生在轮边界的等待里）。
        assert "session/end" not in _types(member_log)
        assert session_id in state.children
    finally:
        await _cleanup(state, lead)


# --- I4 + I7：终态词沿用最后一轮，形状不漂移 -------------------------------


async def test_the_reclaim_reuses_the_last_turn_stop_reason(tmp_path: Path) -> None:
    state, lead = _lead(tmp_path, idle=N)
    try:
        session_id = await _idle_member(state, lead)
        member_log = state.children[session_id].log
        await _wait_until(
            lambda: session_id not in state.children, what="超时后活条目被摘除", timeout=5 * N
        )

        records = _records(member_log)
        last_turn_end = [record for record in records if record.type == "turn/end"][-1]
        ends = [record for record in records if record.type == "session/end"]
        assert len(ends) == 1
        # 取实际值比对：回收不写新词，只沿用这条会话最后一轮自己的那个词。
        assert ends[0].payload["stop_reason"] == last_turn_end.payload["stop_reason"]
        assert set(ends[0].payload) == {"steps", "stop_reason"}
        observed = {record.type for record in records}
        assert all(is_known_type(event_type) for event_type in observed)
        assert not any(event_type.startswith("team/") for event_type in observed)
        # 形状：新配置不进 `session/start`（根与成员都不进）。
        assert set(_records(lead.log)[0].payload) == ROOT_START_KEYS
        for record in records:
            assert "team_idle_seconds" not in str(record.payload)
    finally:
        await _cleanup(state, lead)


# --- I5：取消优先，收尾唯一 ------------------------------------------------


async def test_cancelling_an_idle_member_around_the_deadline_ends_it_once(
    tmp_path: Path,
) -> None:
    """`N` 极小：取消与死线几乎同时，终态仍只有一条 `session/end`，词不变。"""
    state, lead = _lead(tmp_path, idle=0.05)
    try:
        session_id = await _idle_member(state, lead)
        member_log = state.children[session_id].log
        entry = state.children.get(session_id)
        if entry is not None:
            entry.cancel.set()

        await _wait_until(
            lambda: session_id not in state.children, what="成员收尾并摘条目", timeout=1.0
        )
        records = _records(member_log)
        ends = [record for record in records if record.type == "session/end"]
        assert len(ends) == 1
        last_turn_end = [record for record in records if record.type == "turn/end"][-1]
        assert ends[0].payload["stop_reason"] == last_turn_end.payload["stop_reason"]
    finally:
        await _cleanup(state, lead)


async def test_cancelling_does_not_wait_out_a_long_deadline(tmp_path: Path) -> None:
    """`N` = 5 s：取消位一置就必须收尾，MUST NOT 把死线等到头。"""
    state, lead = _lead(tmp_path, idle=5.0)
    try:
        session_id = await _idle_member(state, lead)
        member_log = state.children[session_id].log
        loop = asyncio.get_running_loop()
        started = loop.time()
        state.children[session_id].cancel.set()

        await _wait_until(
            lambda: session_id not in state.children, what="取消后立刻收尾", timeout=1.0
        )
        assert loop.time() - started < 1.0
        records = _records(member_log)
        ends = [record for record in records if record.type == "session/end"]
        assert len(ends) == 1
        # 与 `team_stop` 对 idle 成员的收尾逐字段同形（同词、同键集合）。
        assert set(ends[0].payload) == {"steps", "stop_reason"}
        last_turn_end = [record for record in records if record.type == "turn/end"][-1]
        assert ends[0].payload["stop_reason"] == last_turn_end.payload["stop_reason"]
    finally:
        await _cleanup(state, lead)


# --- I6：配置取值域 -------------------------------------------------------


def test_the_idle_timeout_config_domain() -> None:
    assert build_team_idle_timeout(None) == 0.0
    assert build_team_idle_timeout({}) == 0.0
    assert build_team_idle_timeout({"enabled": True}) == 0.0
    assert build_team_idle_timeout({"idle_timeout_seconds": 0}) == 0.0
    assert build_team_idle_timeout({"idle_timeout_seconds": 0.5}) == 0.5
    # 整数被接受并读成等值浮点（`[team.budget]` 的数字口径同一套）。
    integer = build_team_idle_timeout({"idle_timeout_seconds": 2})
    assert integer == 2.0 and isinstance(integer, float)

    for bad in (-1, -0.5, True, "1", [1], float("nan"), float("inf"), float("-inf")):
        failure = build_team_idle_timeout({"idle_timeout_seconds": bad})
        assert isinstance(failure, ConfigFailure), (bad, failure)
        assert failure.code == "CONFIG_INVALID_VALUE"


def test_the_team_key_gate_admits_only_the_named_keys() -> None:
    # 新键被 `[team]` 的闸门接受（否则功能在真实配置下不可用）。
    budget = build_team_budget({"idle_timeout_seconds": 0.3})
    assert isinstance(budget, object) and budget.enabled is False  # type: ignore[union-attr]
    # `max_members` 已登记（S3-C1 的成员上限），缺省 8；`0` / bool 不是「1」，回配置错误。
    assert build_team_max_members({"max_members": 3}) == 3
    assert build_team_max_members(None) == 8
    failure = build_team_max_members({"max_members": 0})
    assert isinstance(failure, ConfigFailure) and failure.code == "CONFIG_INVALID_VALUE"
    # 闸门没有被放宽成「什么都收」：既有口径逐条不变。`presets` 已登记（O1 的成员表），
    # 近形错拼用它单数形式来钉。
    for stray in ({"max_member": 2}, {"maxTokens": 1}, {"preset": {}}):
        failure = build_team_budget(stray)
        assert isinstance(failure, ConfigFailure), (stray, failure)
        assert failure.code == "CONFIG_UNKNOWN_KEY"


def test_a_negative_or_non_finite_idle_timeout_fails_before_any_log(tmp_path: Path) -> None:
    for bad in (-1.0, float("nan"), float("inf")):
        prepared = assemble(_request(tmp_path, idle=bad), {})
        assert isinstance(prepared, Failure), bad
        assert prepared.code == "INVALID_ARGUMENT"
        assert "idle_timeout_seconds" in prepared.detail
    assert not (tmp_path / "sessions").exists() or not list((tmp_path / "sessions").glob("*.jsonl"))
