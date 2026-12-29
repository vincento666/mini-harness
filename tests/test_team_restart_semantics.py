"""BL-04 `agent-team-restart-semantics`：宿主重启后已收尾成员的可观察形状。

判据钉值：`GET /sessions` 条目的十键与父链、roster / `list_agents` / `send_message`
的结果、取消面的状态码与正文、恢复面重装配出来的根视图、硬杀成员的 404。seam ⑥
（宿主 HTTP 面）与 seam ⑦（委派与目标）。

口径（design §3.2）（2026-12-21 人裁 A 案）：允许把已收尾成员恢复成根会话，父链只作
历史事实——重装配**前**的索引条目保留父链，重装配**后**的视图是 `depth=0`、父链为
`null` 的根会话。取消面对同一条索引条目回 `200 {"cancelled": false}`，与读面同口径。

「重启」的模拟：新建一个共用同一 `AssemblyRequest` 的 `HostState`——它只从磁盘重扫
索引，活表、Inbox 与句柄全空，与真实进程重启的可见状态一致。
"""

from __future__ import annotations

import json
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HostServer
from mini_harness.events import read_events
from mini_harness.events.vocabulary import is_known_type
from mini_harness.loop import SessionEnv
from mini_harness.session.delegation import MAX_MEMBERS
from mini_harness.session.host import (
    HostSession,
    HostState,
    close_session,
    resume_session,
    roster_of,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.team_messaging import team_tool_definitions
from test_team_messaging import DONE, _drain, _lead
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
    """根 + 一个成员跑完并各自收尾；返回重启前的宿主、根句柄、两个 id 与成员的父调用 id。"""
    (tmp_path / "workspace").mkdir(parents=True, exist_ok=True)
    state, lead = _lead(tmp_path, [DONE, DONE, DONE])
    spawned = await _call(lead.env, "team_spawn", {"name": "scout", "task": "读一段"})
    assert spawned.result.outcome == "OK"
    entry = next(item for item in state.children.values() if item.name == "scout")
    member_id = entry.log.session_id
    parent_tool_call_id = entry.parent_tool_call_id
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


# --- A4：取消面 200 cancelled:false；恢复面当根（本 change 主判据） ----------


async def test_a_finished_member_cancels_as_not_running_and_resumes_as_a_root(
    tmp_path: Path,
) -> None:
    state, _lead_handle, root_id, member_id, _parent = await _finished_team(tmp_path)
    log_path = Path(state.defaults.session_dir) / f"{member_id}.jsonl"
    before_cancel = log_path.read_bytes()
    restarted = _restart(state)
    client = await _serve(restarted)
    try:
        # 取消面：读面认它（200），取消面就必须同口径，不能回 404；且零写入。
        cancel = await client.post(f"/sessions/{member_id}/cancel", headers=_headers())
        assert cancel.status == 200
        assert await cancel.json() == {"cancelled": False}
        assert log_path.read_bytes() == before_cancel

        # `/messages` 只认活句柄（既有口径）：恢复前 404。
        before = await client.post(
            f"/sessions/{member_id}/messages", json={"content": "在吗"}, headers=_headers()
        )
        assert before.status == 404

        resumed = await client.post(f"/sessions/{member_id}/resume", headers=_headers())
        assert resumed.status == 200
        # 重装配零写盘：首条新消息到达之前日志一个字节都不变。
        assert log_path.read_bytes() == before_cancel
        view = await resumed.json()
        assert view["session_id"] == member_id
        assert view["status"] == "idle"
        # A 案：复活成根会话，父链只留在重装配前的索引条目里。
        assert (view["depth"], view["parent_session_id"], view["parent_tool_call_id"]) == (
            0,
            None,
            None,
        )
        assert set(view) == TEN_KEYS
        # 同一条 GET 也要给出根视图（读面与 resume 响应同源）。
        detail = await client.get(f"/sessions/{member_id}", headers=_headers())
        assert detail.status == 200
        reread = await detail.json()
        assert (reread["depth"], reread["parent_session_id"], reread["parent_tool_call_id"]) == (
            0,
            None,
            None,
        )

        after = await client.post(
            f"/sessions/{member_id}/messages", json={"content": "在吗"}, headers=_headers()
        )
        assert after.status == 202

        # 恢复出来的成员是根，不重建 Lead：旧根仍寻址不到它，它也寻址不到旧根/旧队友；
        # 日志不新增父链（只有最原始的 session/start 带 parent_session_id）。
        handle = restarted.sessions[member_id]
        await _drain(handle)
        to_old_root = await _call(handle.env, "send_message", {"to": root_id, "content": "在吗"})
        assert to_old_root.result.outcome == "TEAM_TARGET_UNKNOWN"
        assert roster_of(restarted, root_id) == []
        records = read_events(handle.log.path)
        assert isinstance(records, list)
        assert [record.type for record in records].count("session/start") == 1
        assert [
            record.type
            for record in records
            if record.type != "session/start" and "parent_session_id" in record.payload
        ] == []
    finally:
        handle = restarted.sessions.get(member_id)
        if handle is not None:
            await _drain(handle)
        await client.close()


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
