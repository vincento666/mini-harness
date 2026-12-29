"""BL-04 `agent-team-restart-semantics`：宿主重启后已收尾成员的可观察形状。

判据钉值：`GET /sessions` 条目的十键与父链、roster / `list_agents` / `send_message`
的结果、取消面的状态码与正文、恢复面重装配出来的视图、硬杀成员的 404。seam ⑥
（宿主 HTTP 面）与 seam ⑦（委派与目标）。

口径（S3-C1，卡 4 的 P1 / P2 / P6）：已结束成员 resume 后**保留团队归属**——
`depth` 仍是 1、父链仍是原 Lead、roster 里出现这条成员、读面仍是十键；resume 本身零
写盘（不补 `session/start`），历史照旧整份回放。Lead 不在世（缺失或已结束）时成员会话
只读：resume 与消息面都回 `SESSION_READ_ONLY`（detail 以 `lead_unavailable` 开头，HTTP
409），历史仍 200。围栏继承、根额度与消息入口（P3 / P4 / P5 / P7 / P8 / P9）随
S3-C1b 落地。

「重启」的模拟：新建一个共用同一 `AssemblyRequest` 的 `HostState`——它只从磁盘重扫
索引，活表、Inbox 与句柄全空，与真实进程重启的可见状态一致。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HostServer
from mini_harness.events import read_events
from mini_harness.events.vocabulary import is_known_type
from mini_harness.loop import SessionEnv
from mini_harness.session.assembly import AssemblyRequest, Failure
from mini_harness.session.delegation import MAX_MEMBERS
from mini_harness.session.host import (
    HostSession,
    HostState,
    close_session,
    create_session,
    resume_session,
    roster_of,
    submit_message,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.team_messaging import team_tool_definitions
from test_team_messaging import DONE, _drain
from tool_harness import dispatch_call

TOKEN = "restart-semantics-" + "r" * 32

#: C-03 / C-06 的读面十键：重启只换来源，不加键。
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

#: 根会话的 `session/start` 键集合（A6 的形状防漂移）；成员多三个父链键与 `delegated`。
ROOT_START_KEYS = {
    "append_system_prompt",
    "approval",
    "capabilities",
    "compaction_headroom_tokens",
    "compaction_retain_ratio",
    "compaction_retain_tokens",
    "compaction_threshold_ratio",
    "components",
    "entry",
    "goal_policy",
    "max_steps",
    "network_access",
    "os_write_deny",
    "platform",
    "project_root",
    "prompt",
    "provider",
    "reasoning_effort",
    "reserve",
    "sandbox",
    "skills",
    "tools",
    "vision",
    "window",
    "workspace",
}

#: `GET /health.capabilities` 的六键（含 nightly 的 `schedules`，不加 `agent_team`）。
CAPABILITY_KEYS = {
    "allow_danger_full_access",
    "allow_auto_approval",
    "max_sessions",
    "queue_depth",
    "approval_timeout_seconds",
    "schedules",
}


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


async def _serve(state: HostState) -> TestClient:
    """真实路由 + 真实中间件；只绑 127.0.0.1 的临时端口。"""
    server = HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)
    client = TestClient(TestServer(server._application))
    await client.start_server()
    return client


def _restart(state: HostState) -> HostState:
    """模拟进程重启：同一份 defaults，新的空活表 / 空 Inbox / 重扫出来的索引。"""
    return HostState(defaults=state.defaults, allow_auto_approval=state.allow_auto_approval)


async def _call(env: SessionEnv, name: str, arguments: dict[str, object]) -> object:
    return await dispatch_call(
        Path(env.settings.workspace),
        name,
        arguments,
        registry=ToolRegistry(team_tool_definitions()),
        session=env,
    )


async def _finished_team(tmp_path: Path) -> tuple[HostState, HostSession, str, str, str]:
    """根 + 一个成员跑完并各自收尾；返回重启前的宿主、根句柄、两个 id 与成员的父调用 id。

    成员经**真实的一轮**派发（fixture 里那条 `team_spawn` 调用）：`tool/call` 由内核写进
    Lead 日志，resume 才拿得到「这条成员是谁」的派发记录（名字 / preset / 任务都在其中）。
    """
    (tmp_path / "workspace").mkdir(parents=True, exist_ok=True)
    fixture = tmp_path / "turns.json"
    entries = [
        {
            "content": "派一个成员",
            "finish_reason": "tool_calls",
            "tool_calls": [
                {"id": "c1", "name": "team_spawn", "arguments": {"name": "scout", "task": "读一段"}}
            ],
        },
        DONE,
        DONE,
        DONE,
        DONE,
    ]
    fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    defaults = AssemblyRequest(
        workspace=str(tmp_path / "workspace"),
        provider="mock",
        fixture=str(fixture),
        session_dir=str(tmp_path / "sessions"),
        approval="auto",
        team_enabled=True,
    )
    state = HostState(defaults=defaults, allow_auto_approval=True)
    lead = create_session(state, defaults, {})
    assert isinstance(lead, HostSession)
    accepted = submit_message(lead, "建一个成员")
    assert not isinstance(accepted, Failure)
    await _drain(lead)
    entry = next(item for item in state.children.values() if item.name == "scout")
    member_id = entry.log.session_id
    parent_tool_call_id = entry.parent_tool_call_id
    assert parent_tool_call_id == "c1"
    stopped = await _call(lead.env, "team_stop", {"name": "scout"})
    assert stopped.result.outcome == "OK"
    # 成员收尾会通知 Lead，可能把它唤醒成一轮；先等它静止，再收根会话（否则 SESSION_BUSY）。
    for _ in range(3):
        await _drain(lead)
        closed = close_session(lead)
        if closed is None:
            break
    assert closed is None, closed
    return state, lead, lead.log.session_id, member_id, parent_tool_call_id


def _member_log(state: HostState, session_id: str) -> Path:
    return Path(state.defaults.session_dir) / f"{session_id}.jsonl"


async def _history(client: TestClient, session_id: str) -> list[dict[str, Any]]:
    """`?from=0` 的整份历史回放：取出全部 durable 帧（丢掉 `stream/end` 那一帧）。"""
    response = await client.get(f"/sessions/{session_id}/history/events?from=0", headers=_headers())
    assert response.status == 200
    frames = [
        json.loads(line[len("data: ") :])
        for line in (await response.text()).splitlines()
        if line.startswith("data: ")
    ]
    return [frame for frame in frames if "type" in frame]


async def _entries(client: TestClient) -> dict[str, dict[str, object]]:
    response = await client.get("/sessions", headers=_headers())
    assert response.status == 200
    body = await response.json()
    return {item["session_id"]: item for item in body["sessions"]}


# --- A1：重启后成员条目仍是十键 + 父链（回归） ------------------------------


async def test_a_restarted_member_entry_keeps_its_parent_chain(tmp_path: Path) -> None:
    state, _lead_handle, root_id, member_id, parent_tool_call_id = await _finished_team(tmp_path)
    client = await _serve(_restart(state))
    try:
        entries = await _entries(client)
    finally:
        await client.close()

    member = entries[member_id]
    root = entries[root_id]
    assert member["status"] == "ended"
    assert member["parent_session_id"] == root_id
    assert member["depth"] == 1
    assert member["parent_tool_call_id"] == parent_tool_call_id
    # 键集合与根条目完全相同：重启不许给成员多加读面键。
    assert set(member) == TEN_KEYS
    assert set(root) == TEN_KEYS


# --- A2：重启后 roster 只认活表（回归） --------------------------------------


async def test_a_restarted_root_has_no_roster_and_no_addressable_member(tmp_path: Path) -> None:
    state, _lead_handle, root_id, member_id, _parent = await _finished_team(tmp_path)
    log_path = Path(state.defaults.session_dir) / f"{member_id}.jsonl"
    # 重启只重扫索引：成员日志必须逐字节不变（spec「重启不改成员日志」）。
    before_restart = log_path.read_bytes()
    restarted = _restart(state)
    assert restarted.children == {}
    assert roster_of(restarted, root_id) == []

    client = await _serve(restarted)
    try:
        response = await client.get(f"/sessions/{root_id}", headers=_headers())
        assert response.status == 200
        assert set(await response.json()) == TEN_KEYS
    finally:
        await client.close()

    # `list_agents` / `send_message` 要活句柄：先把根恢复成 idle（零写盘），再从它的
    # 会话环境上直跑工具面。
    resumed = resume_session(restarted, root_id, {})
    assert isinstance(resumed, HostSession)
    listed = await _call(resumed.env, "list_agents", {})
    assert listed.result.outcome == "OK"
    assert listed.result.meta == {"agents": [], "max_members": MAX_MEMBERS}
    sent = await _call(resumed.env, "send_message", {"to": "scout", "content": "还在吗"})
    assert sent.result.outcome == "TEAM_TARGET_UNKNOWN"
    assert log_path.read_bytes() == before_restart


# --- A3：硬杀（末条不是 session/end）的成员不进索引（回归） ------------------


async def test_a_hard_killed_member_is_invisible_after_restart(tmp_path: Path) -> None:
    state, _lead_handle, _root_id, member_id, _parent = await _finished_team(tmp_path)
    log_path = Path(state.defaults.session_dir) / f"{member_id}.jsonl"
    lines = log_path.read_text(encoding="utf-8").splitlines(keepends=True)
    assert json.loads(lines[-1])["type"] == "session/end"
    # 硬杀：末条 session/end 还没写出来——截掉它，模拟收尾记录的丢失。
    log_path.write_text("".join(lines[:-1]), encoding="utf-8")

    client = await _serve(_restart(state))
    try:
        listed = await _entries(client)
        assert member_id not in listed
        detail = await client.get(f"/sessions/{member_id}", headers=_headers())
        assert detail.status == 404
        assert (await detail.json())["error"]["code"] == "SESSION_NOT_FOUND"
        cancel = await client.post(f"/sessions/{member_id}/cancel", headers=_headers())
        assert cancel.status == 404
        assert (await cancel.json())["error"]["code"] == "SESSION_NOT_FOUND"
        resume = await client.post(f"/sessions/{member_id}/resume", headers=_headers())
        assert resume.status == 404
        assert (await resume.json())["error"]["code"] == "SESSION_NOT_FOUND"
    finally:
        await client.close()


# --- A4：成员续聊保留团队归属（P1 / P2，本 change 主判据） -------------------


async def test_a_finished_member_resumes_into_the_lead_roster(tmp_path: Path) -> None:
    state, _lead_handle, root_id, member_id, parent = await _finished_team(tmp_path)
    log_path = _member_log(state, member_id)
    before = log_path.read_bytes()
    restarted = _restart(state)
    lead = resume_session(restarted, root_id, {})
    assert isinstance(lead, HostSession)
    client = await _serve(restarted)
    try:
        # 取消面：读面认它（200），取消面就必须同口径，不能回 404；且零写入。
        cancel = await client.post(f"/sessions/{member_id}/cancel", headers=_headers())
        assert cancel.status == 200
        assert await cancel.json() == {"cancelled": False}
        assert log_path.read_bytes() == before

        # `/messages` 只认活句柄：续聊之前仍是 404（既有口径）。
        before_send = await client.post(
            f"/sessions/{member_id}/messages", json={"content": "在吗"}, headers=_headers()
        )
        assert before_send.status == 404

        resumed = await client.post(f"/sessions/{member_id}/resume", headers=_headers())
        assert resumed.status == 200
        # P2：resume 零写盘——不补 `session/start`，日志一个字节都不变。
        assert log_path.read_bytes() == before
        view = await resumed.json()
        assert view["session_id"] == member_id
        assert view["status"] == "idle"
        # P1：归属保留——父链仍是原 Lead，深度仍是 1。
        assert (view["depth"], view["parent_session_id"], view["parent_tool_call_id"]) == (
            1,
            root_id,
            parent,
        )
        assert set(view) == TEN_KEYS
        # 读面与 resume 响应同源。
        detail = await client.get(f"/sessions/{member_id}", headers=_headers())
        assert detail.status == 200
        assert await detail.json() == view

        # roster 与读面同源：Lead 的 roster 里出现这条成员，状态是 idle。
        members = {member.name: member for member in roster_of(restarted, root_id)}
        assert members["scout"].session_id == member_id
        assert members["scout"].status == "idle"
        listed = await _call(lead.env, "list_agents", {})
        assert listed.result.outcome == "OK"
        assert [
            (item["name"], item["session_id"], item["status"])
            for item in listed.result.meta["agents"]
        ] == [("scout", member_id, "idle")]

        # P2：历史照旧整份回放，新记录只出现在旧日志之后（此时还没有新记录）。
        history = await _history(client, member_id)
        assert [frame["type"] for frame in history] == [
            record.type for record in read_events(log_path)
        ]
        assert history[0]["type"] == "session/start"
        assert history[-1]["type"] == "session/end"
    finally:
        await client.close()


# --- A5：Lead 不在世 → 成员会话只读（P6） -------------------------------------


async def test_a_member_is_read_only_when_its_lead_is_not_alive(tmp_path: Path) -> None:
    state, _lead_handle, root_id, member_id, _parent = await _finished_team(tmp_path)
    log_path = _member_log(state, member_id)
    before = log_path.read_bytes()
    restarted = _restart(state)
    client = await _serve(restarted)
    try:
        resumed = await client.post(f"/sessions/{member_id}/resume", headers=_headers())
        assert resumed.status == 409
        refusal = (await resumed.json())["error"]
        assert refusal["code"] == "SESSION_READ_ONLY"
        assert refusal["detail"].startswith("lead_unavailable")

        sent = await client.post(
            f"/sessions/{member_id}/messages", json={"content": "在吗"}, headers=_headers()
        )
        assert sent.status == 409
        assert (await sent.json())["error"]["code"] == "SESSION_READ_ONLY"

        # 历史不受影响：整份日志照旧 200 回放。
        history = await _history(client, member_id)
        assert history[0]["type"] == "session/start"
        assert history[-1]["type"] == "session/end"
        assert log_path.read_bytes() == before
        assert restarted.children == {}
    finally:
        await client.close()

    # Lead 已经结束（不是缺失）也是同一条守卫。
    ended = _restart(state)
    lead = resume_session(ended, root_id, {})
    assert isinstance(lead, HostSession)
    assert close_session(lead) is None
    refusal = resume_session(ended, member_id, {})
    assert isinstance(refusal, Failure)
    assert refusal.code == "SESSION_READ_ONLY"


# --- A6：形状不漂移 ----------------------------------------------------------


async def test_the_restart_surface_does_not_drift_in_shape(tmp_path: Path) -> None:
    state, lead, _root_id, member_id, _parent = await _finished_team(tmp_path)

    client = await _serve(_restart(state))
    try:
        health = await client.get("/health", headers=_headers())
        assert health.status == 200
        assert set((await health.json())["capabilities"]) == CAPABILITY_KEYS
    finally:
        await client.close()

    root_records = read_events(lead.log.path)
    assert isinstance(root_records, list)
    assert set(root_records[0].payload) == ROOT_START_KEYS

    member_records = read_events(Path(state.defaults.session_dir) / f"{member_id}.jsonl")
    assert isinstance(member_records, list)
    observed = {record.type for record in (*root_records, *member_records)}
    # 重启语义不新造事件类型：全部在词表内（含 `error/*` 命名空间），且没有 team/*。
    assert all(is_known_type(event_type) for event_type in observed)
    assert not any(event_type.startswith("team/") for event_type in observed)
