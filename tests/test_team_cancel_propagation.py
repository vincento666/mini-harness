"""BL-05 `agent-team-cancel-propagation`：停根轮时成员一起收尾（A 案）。

判据钉值：`POST /cancel` 的状态码与正文、成员子日志末条的 `type` 与 `stop_reason`、
活登记表的残留条数、`GET /sessions` 的 `status`、根该轮的 `turn/end`、以及三条反例
（根空闲不级联 / 别的根的成员不受牵连 / `interrupt_agent` 只命中单目标）。
seam ⑥（宿主 HTTP 面）与 seam ⑦（委派与目标）。

口径（design §3，2026-12-21 人裁 A 案）：取消面只**置位**、不等待——`202` 在成员
写出 `session/end` 之前返回；成员的收尾仍走它自己的取消路径。等待类判据一律带硬上限
（`MEMBER_STOP_TIMEOUT_SECONDS`），不用 `sleep` 猜时间。
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HostServer
from mini_harness.components import DEFAULT_COMPONENTS, with_team
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.vocabulary import is_known_type
from mini_harness.loop import SessionEnv
from mini_harness.provider import FixtureProvider
from mini_harness.session.host import (
    MEMBER_STOP_TIMEOUT_SECONDS,
    HostSession,
    HostState,
    create_session,
    derive_member_status,
    register_child_started,
    roster_of,
    stop_members,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.team_messaging import team_tool_definitions
from test_team_messaging import DONE, _lead
from test_team_restart_semantics import ROOT_START_KEYS
from tool_harness import build_session_env, dispatch_call

TOKEN = "cancel-propagation-" + "c" * 32

#: 慢命令的时长：够测试跑到取消那一步，又不会让「级联没生效」的那次跑等太久。
#: 取消一条**已在跑**的 `bash` 要等它自己的进程收掉（既有语义），所以它也是取消时延的上界。
SLOW_SECONDS = 5


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


def _slow_turn() -> dict[str, Any]:
    """一次模型回复：声明一条慢 `bash`。根与成员各取一条，谁先取都一样。"""
    return {
        "content": "跑一条慢命令",
        "finish_reason": "tool_calls",
        "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": "python slow.py"}}],
    }


def _entries(*, slow: int, done: int = 0) -> list[dict[str, Any]]:
    """根与成员**共用同一个 `Provider` 实例**（`tools/subagent.py:250`），所以条目按到达顺序发。

    成员的收尾通知会唤醒根再开一轮（既有行为），`done` 是留给这些通知轮的余量。
    """
    return [_slow_turn() for _ in range(slow)] + [DONE for _ in range(done)]


def _workspace(tmp_path: Path) -> Path:
    """根与成员共用的工作区；慢命令落在它里面，cwd 就是这里。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "slow.py").write_text(
        f"import time\n\ntime.sleep({SLOW_SECONDS})\n", encoding="utf-8"
    )
    return workspace


async def _serve(state: HostState) -> TestClient:
    """真实路由 + 真实中间件；只绑 127.0.0.1 的临时端口。"""
    server = HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)
    client = TestClient(TestServer(server._application))
    await client.start_server()
    return client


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


def _last_record(log: EventLog) -> EventRecord | None:
    records = _records(log)
    return records[-1] if records else None


async def _wait_until(
    predicate: Any, *, what: str, timeout: float = MEMBER_STOP_TIMEOUT_SECONDS
) -> None:
    """轮询到判据成立；超过硬上限即失败，不用 `sleep` 猜收尾时刻。"""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.02)
    raise AssertionError(f"{timeout:g} s 内没有等到：{what}")


def _member_entries(state: HostState, root_id: str) -> list[str]:
    """该根名下还活着的成员 id（与规格同一谓词：`roster_root`）。"""
    return [sid for sid, entry in state.children.items() if entry.roster_root == root_id]


async def _ready_members(state: HostState, lead: HostSession, names: Sequence[str]) -> list[str]:
    """经 `team_spawn` 建成员，等它们都进到那条慢 `bash`（= 正在跑），返回成员 id。"""
    for name in names:
        spawned = await _call(lead.env, "team_spawn", {"name": name, "task": f"{name} 的任务"})
        assert spawned.result.outcome == "OK", spawned.result
    ids = _member_entries(state, lead.log.session_id)
    assert len(ids) == len(names)
    for session_id in ids:
        await _wait_until(
            lambda session_id=session_id: "tool/call" in _types(state.children[session_id].log),
            what=f"成员 {session_id} 进到工具执行",
        )
    return ids


async def _start_root_turn(client: TestClient, session_id: str) -> None:
    response = await client.post(
        f"/sessions/{session_id}/messages", json={"content": "跑"}, headers=_headers()
    )
    assert response.status == 202


def _turn_ends(log: EventLog) -> list[str]:
    return [
        str(record.payload["stop_reason"]) for record in _records(log) if record.type == "turn/end"
    ]


# --- C1：取消根轮带走运行中的成员（本 change 主判据） ------------------------


async def test_cancelling_the_root_turn_takes_running_members_with_it(tmp_path: Path) -> None:
    _workspace(tmp_path)
    state, lead = _lead(tmp_path, _entries(slow=3, done=3))
    root_id = lead.log.session_id
    member_ids = await _ready_members(state, lead, ("scout", "probe"))
    # 摘条目之后 `state.children` 里就没有它们了，日志句柄要先留住（EventLog 自带路径）。
    member_logs = {session_id: state.children[session_id].log for session_id in member_ids}

    client = await _serve(state)
    try:
        await _start_root_turn(client, root_id)
        await _wait_until(lambda: "tool/call" in _types(lead.log), what="根轮进到工具执行")

        response = await client.post(f"/sessions/{root_id}/cancel", headers=_headers())
        assert response.status == 202
        assert await response.json() == {"cancelled": True}

        for session_id, log in member_logs.items():
            await _wait_until(
                lambda log=log: (
                    _last_record(log) is not None and _last_record(log).type == "session/end"
                ),
                what=f"成员 {session_id} 写出 session/end",
            )
            last = _last_record(log)
            assert last is not None
            assert last.payload["stop_reason"] == "ABORTED"

        # 收尾后条目摘掉：不留 running 残留。
        await _wait_until(lambda: _member_entries(state, root_id) == [], what="根名下成员条目归零")

        listed = await client.get("/sessions", headers=_headers())
        assert listed.status == 200
        entries = {item["session_id"]: item for item in (await listed.json())["sessions"]}
        for session_id in member_ids:
            assert entries[session_id]["status"] == "ended"

        # 根会话自己：**被取消的那一轮**以 ABORTED 收尾，会话回 idle 而不是 ended。
        assert _turn_ends(lead.log)[0] == "ABORTED"
        await _wait_until(lambda: lead.status == "idle", what="根回到 idle")
        assert lead.status == "idle"
    finally:
        await client.close()


# --- C1b：别的根的成员不受牵连（筛选必须按 roster_root） ----------------------


async def test_cancelling_one_root_leaves_the_other_roots_member_alone(tmp_path: Path) -> None:
    _workspace(tmp_path)
    state, lead_a = _lead(tmp_path, _entries(slow=2, done=2))
    lead_b = create_session(state, state.defaults, {})
    assert isinstance(lead_b, HostSession)
    root_a, root_b = lead_a.log.session_id, lead_b.log.session_id

    await _ready_members(state, lead_a, ("scout",))
    await _ready_members(state, lead_b, ("probe",))
    member_b = _member_entries(state, root_b)[0]
    before_seq = state.children[member_b].log.last_seq
    before_bytes = Path(state.children[member_b].log.path).read_bytes()

    client = await _serve(state)
    try:
        await _start_root_turn(client, root_a)
        await _wait_until(lambda: "tool/call" in _types(lead_a.log), what="根 A 进到工具执行")
        response = await client.post(f"/sessions/{root_a}/cancel", headers=_headers())
        assert response.status == 202

        # 级联只置位（同步）：根 A 的成员收到信号，根 B 的成员一个都不收——**调用一返回就核**，
        # 不等任何收尾，避免「等 A 收尾」的那段时间里 B 的慢命令自己跑完，把结论变成时间赛跑。
        assert state.children[_member_entries(state, root_a)[0]].cancel.is_set()
        entry = state.children[member_b]
        assert not entry.cancel.is_set()
        assert entry.log.last_seq == before_seq
        assert Path(entry.log.path).read_bytes() == before_bytes
        assert derive_member_status(entry) == "running"
        assert "session/end" not in _types(entry.log)

        # A 的成员确实按取消路径收尾（B 的仍是 running）。
        await _wait_until(lambda: _member_entries(state, root_a) == [], what="根 A 名下成员收尾")
        assert member_b in state.children
    finally:
        await stop_members(state, root_session_id=root_a)
        await stop_members(state, root_session_id=root_b)
        await client.close()


# --- C2：根空闲不级联（不误杀） ----------------------------------------------


async def test_cancelling_an_idle_root_leaves_its_idle_member_alone(tmp_path: Path) -> None:
    _workspace(tmp_path)
    state, lead = _lead(tmp_path, [DONE, DONE])
    root_id = lead.log.session_id
    spawned = await _call(lead.env, "team_spawn", {"name": "scout", "task": "等着"})
    assert spawned.result.outcome == "OK"
    member_id = _member_entries(state, root_id)[0]
    entry = state.children[member_id]
    await _wait_until(
        lambda: _last_record(entry.log) is not None and _last_record(entry.log).type == "turn/end",
        what="成员跑完一轮停在 idle",
    )
    before_seq = entry.log.last_seq
    before_bytes = Path(entry.log.path).read_bytes()
    assert derive_member_status(entry) == "idle"

    client = await _serve(state)
    try:
        response = await client.post(f"/sessions/{root_id}/cancel", headers=_headers())
        assert response.status == 200
        assert await response.json() == {"cancelled": False}

        # 不误杀：状态、水位与字节都不变。
        assert member_id in state.children
        assert derive_member_status(entry) == "idle"
        assert entry.log.last_seq == before_seq
        assert Path(entry.log.path).read_bytes() == before_bytes
    finally:
        await stop_members(state, root_session_id=root_id)
        await client.close()


# --- C3：interrupt_agent 仍只命中单目标（防回归） ----------------------------


async def test_interrupting_one_member_does_not_spread_to_the_others(tmp_path: Path) -> None:
    _workspace(tmp_path)
    state, lead = _lead(tmp_path, _entries(slow=4))
    root_id = lead.log.session_id
    member_ids = await _ready_members(state, lead, ("alpha", "beta", "gamma"))
    target = member_ids[1]
    others = [session_id for session_id in member_ids if session_id != target]
    before = {session_id: state.children[session_id].log.last_seq for session_id in others}

    interrupted = await _call(lead.env, "interrupt_agent", {"to": "beta"})
    assert interrupted.result.outcome == "OK"

    # 一返回就核：只有目标被置位；另两名既不置位、也没有旁支 session/end，水位不变。
    assert state.children[target].cancel.is_set()
    for session_id in others:
        entry = state.children[session_id]
        assert not entry.cancel.is_set()
        assert entry.log.last_seq == before[session_id]
        assert "session/end" not in _types(entry.log)
        assert derive_member_status(entry) == "running"

    await _wait_until(lambda: target not in state.children, what="目标成员收尾并摘条目")
    assert set(_member_entries(state, root_id)) == set(others)

    await stop_members(state, root_session_id=root_id)
    assert _member_entries(state, root_id) == []


# --- C4：根句柄缺失时只置位即返回（退化路径，单元级） ------------------------


def _ghost_member(
    tmp_path: Path, state: HostState, *, root_session_id: str, name: str
) -> tuple[EventLog, asyncio.Event]:
    """一个登记在某个根名下的成员，但那个根**没有句柄**（HTTP 层不可达的状态）。"""
    log, env = build_session_env(
        tmp_path / "children",
        f"s-{name}",
        FixtureProvider(entries=[DONE]),
        components=with_team(DEFAULT_COMPONENTS, state.team),
    )
    env = replace(env, settings=replace(env.settings, parent_session_id=root_session_id, depth=1))
    cancel = asyncio.Event()
    assert register_child_started(state, env, "c0", "成员任务", cancel, name=name) is True
    return log, cancel


async def test_stop_members_without_a_root_handle_sets_the_bits_and_returns(
    tmp_path: Path,
) -> None:
    state, lead = _lead(tmp_path, [DONE])
    ghost_root = "f" * 32
    _log_a, cancel_a = _ghost_member(tmp_path, state, root_session_id=ghost_root, name="scout")
    _log_b, cancel_b = _ghost_member(tmp_path, state, root_session_id=ghost_root, name="probe")
    assert ghost_root not in state.sessions
    assert lead.log.session_id not in state.children

    # 立即返回：远小于等待上限，不抛异常。
    await asyncio.wait_for(stop_members(state, root_session_id=ghost_root), 1.0)

    assert cancel_a.is_set()
    assert cancel_b.is_set()
    # 条目还在（没有收尾任务可等）：取消面不等收尾，摘条目仍是收尾回调的事。
    assert roster_of(state, ghost_root) != []


# --- C5：形状不漂移 ----------------------------------------------------------


async def test_the_cancel_surface_does_not_drift_in_shape(tmp_path: Path) -> None:
    _workspace(tmp_path)
    state, lead = _lead(tmp_path, _entries(slow=2, done=2))
    root_id = lead.log.session_id
    member_ids = await _ready_members(state, lead, ("scout",))

    client = await _serve(state)
    try:
        await _start_root_turn(client, root_id)
        await _wait_until(lambda: "tool/call" in _types(lead.log), what="根轮进到工具执行")
        response = await client.post(f"/sessions/{root_id}/cancel", headers=_headers())
        assert response.status == 202
        await _wait_until(lambda: _member_entries(state, root_id) == [], what="成员收尾并摘条目")
    finally:
        await client.close()

    member_path = Path(state.defaults.session_dir) / f"{member_ids[0]}.jsonl"
    member_records = read_events(member_path)
    assert isinstance(member_records, list)
    # 子日志 seq 从 0 连续：级联不跳号、不重号。
    assert [record.seq for record in member_records] == list(range(len(member_records)))
    # 根 session/start 的键集合不变（级联不新增字段）。
    root_records = _records(lead.log)
    assert set(root_records[0].payload) == ROOT_START_KEYS
    # 不新造事件类型：不出现 team/* 命名空间。
    observed = {record.type for record in (*root_records, *member_records)}
    assert all(is_known_type(event_type) for event_type in observed)
    assert not any(event_type.startswith("team/") for event_type in observed)
