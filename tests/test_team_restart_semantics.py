"""BL-04 `agent-team-restart-semantics`：宿主重启后已收尾成员的可观察形状。

判据钉值：`GET /sessions` 条目的十键与父链、roster / `list_agents` / `send_message`
的结果、取消面的状态码与正文、恢复面重装配出来的视图、硬杀成员的 404。seam ⑥
（宿主 HTTP 面）与 seam ⑦（委派与目标）。

口径（S3-C1，卡 4 的 P1-P5、P7-P9）：已结束成员 resume 后**保留团队归属**——
`depth` 仍是 1、父链仍是原 Lead、roster 里出现这条成员、读面仍是十键；resume 本身零
写盘（不补 `session/start`），历史照旧整份回放。Lead 不在世（缺失或已结束）时成员会话
只读：resume 与消息面都回 `SESSION_READ_ONLY`（detail 以 `lead_unavailable` 开头，HTTP
409），历史仍 200。续聊成员按自己的围栏运行、不占根会话额度、受 `[team] max_members`
约束；发给 idle 成员的消息起一轮真实往返（真适配器撞本地假端点），轮末给 Lead 恰一条
回执。

「重启」的模拟：新建一个共用同一 `AssemblyRequest` 的 `HostState`——它只从磁盘重扫
索引，活表、Inbox 与句柄全空，与真实进程重启的可见状态一致。
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HostServer
from mini_harness.events import EventRecord, read_events
from mini_harness.events.fold import Message
from mini_harness.events.vocabulary import is_known_type
from mini_harness.loop import SessionEnv
from mini_harness.provider.contract import AssistantTurn
from mini_harness.session.assembly import AssemblyRequest, Failure
from mini_harness.session.delegation import MAX_MEMBERS
from mini_harness.session.host import (
    MAX_SESSIONS,
    ChildEntry,
    HostSession,
    HostState,
    cancel_child,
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


async def _finished_team(
    tmp_path: Path, *, sandbox: str | None = None
) -> tuple[HostState, HostSession, str, str, str]:
    """根 + 一个成员跑完并各自收尾；成员经**真实一轮**的 `team_spawn` 派发。

    `tool/call` 由内核写进 Lead 日志，resume 才拿得到「这条成员是谁」的派发记录。
    返回重启前的宿主、根句柄、两个 id 与成员的父调用 id。
    """
    (tmp_path / "workspace").mkdir(parents=True, exist_ok=True)
    fixture = tmp_path / "turns.json"
    call = {"id": "c1", "name": "team_spawn", "arguments": {"name": "scout", "task": "读一段"}}
    entries = [{"content": "派一个成员", "finish_reason": "tool_calls", "tool_calls": [call]}]
    entries += [DONE] * 4
    fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    defaults = AssemblyRequest(
        workspace=str(tmp_path / "workspace"),
        provider="mock",
        fixture=str(fixture),
        session_dir=str(tmp_path / "sessions"),
        approval="auto",
        sandbox=sandbox,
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


def _source_kind(record: EventRecord) -> object:
    """`user/message.source` 的 `kind`；注入来源是字符串，那是另一种来路。"""
    source = record.payload.get("source")
    return source.get("kind") if isinstance(source, dict) else None


async def _wait_turns(path: Path, count: int) -> list[EventRecord]:
    """等成员日志里出现第 `count` 个轮收尾：驱动的轮是后台任务，判据只能轮询日志。"""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 15.0
    while loop.time() < deadline:
        records = read_events(path)
        assert isinstance(records, list)
        if sum(1 for record in records if record.type == "turn/end") >= count:
            return records
        await asyncio.sleep(0.02)
    raise AssertionError(f"成员日志没有等到第 {count} 轮收尾")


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


# --- A6：续聊成员的消息往返与回执（P3 / P4 / P5） ----------------------------


class _RecordingProvider:
    """记录每次请求的消息，再回一条固定的助手回答：续聊只判「请求里有什么」。"""

    def __init__(self, content: str) -> None:
        self.content = content
        self.requests: list[list[Message]] = []

    async def generate(
        self, messages: Sequence[Message], *_: Any, on_delta: Any = None, **__: Any
    ) -> AssistantTurn:
        self.requests.append(list(messages))
        if on_delta is not None:
            await on_delta(self.content)
        return AssistantTurn(content=self.content, finish_reason="stop")


async def test_a_resumed_member_answers_a_message_and_receipts_its_lead(
    tmp_path: Path,
) -> None:
    state, _lead_handle, root_id, member_id, _parent = await _finished_team(tmp_path)
    restarted = _restart(state)
    client = await _serve(restarted)
    try:
        assert (await client.post(f"/sessions/{root_id}/resume", headers=_headers())).status == 200
        resumed = await client.post(f"/sessions/{member_id}/resume", headers=_headers())
        assert resumed.status == 200
        entry = restarted.children[member_id]
        assert entry.env is not None
        recorder = _RecordingProvider("续上了")
        entry.env = replace(entry.env, provider=recorder)
        root_log = restarted.sessions[root_id].log.path
        root_before = read_events(root_log)
        assert isinstance(root_before, list)

        sent = await client.post(
            f"/sessions/{member_id}/messages", headers=_headers(), json={"content": "续聊一句"}
        )
        assert sent.status == 202

        # P3：日志新增恰 1 条人打的 user/message（正文是这次输入）与 1 个 turn/start（`s2`）。
        records = await _wait_turns(_member_log(state, member_id), 2)
        user_messages = [
            record
            for record in records
            if record.type == "user/message" and _source_kind(record) == "user"
        ]
        assert [record.payload["content"] for record in user_messages] == ["续聊一句"]
        turns = [record for record in records if record.type == "turn/start"]
        assert [record.payload["turn_id"] for record in turns] == ["s1", "s2"]
        # P4：模型请求里有原任务正文，也有这次输入（工作区指令注入会追加一条 system-reminder
        # 的 user 消息，所以判「最后一条人类输入」而不是「最后一条消息」）。
        assert len(recorder.requests) == 1
        user_texts = [message.content for message in recorder.requests[0] if message.role == "user"]
        assert "读一段" in user_texts
        human = [text for text in user_texts if not text.startswith("<system-reminder>")]
        assert human[-1] == "续聊一句"
        replies = [
            record.payload.get("content") for record in records if record.type == "model/response"
        ]
        assert replies[-1] == "续上了"

        # P5：Lead 恰收到 1 条来自该成员的轮末回执（同一条 agent 消息载体）。
        root_records = read_events(root_log)
        assert isinstance(root_records, list)
        receipts = [
            record
            for record in root_records[len(root_before) :]
            if record.type == "user/message"
            and _source_kind(record) == "agent"
            and record.payload["source"].get("from_session_id") == member_id
        ]
        assert len(receipts) == 1
        assert "第 2 轮收尾" in receipts[0].payload["content"]
    finally:
        entry = restarted.children.get(member_id)
        if entry is not None and entry.task is not None:
            cancel_child(restarted, member_id)
            await asyncio.wait({entry.task}, timeout=10)
        handle = restarted.sessions.get(root_id)
        if handle is not None:
            await _drain(handle)
            close_session(handle)
        await client.close()


# --- A7：续聊成员写作用域继承原围栏（P7） -------------------------------------


async def test_a_resumed_member_keeps_the_original_write_fence(tmp_path: Path) -> None:
    state, _lead_handle, root_id, member_id, _parent = await _finished_team(
        tmp_path, sandbox="read-only"
    )
    restarted = _restart(state)
    assert isinstance(resume_session(restarted, root_id, {}), HostSession)
    resumed = resume_session(restarted, member_id, {})
    assert isinstance(resumed, ChildEntry)
    assert resumed.env is not None
    # 围栏取成员自己日志里的只读档，不是宿主启动默认的 workspace-write。
    assert resumed.env.settings.sandbox == "read-only"
    target = Path(state.defaults.workspace) / "out.txt"
    outcome = await dispatch_call(
        Path(resumed.env.settings.workspace),
        "write",
        {"file_path": str(target), "content": "越界"},
        sandbox=resumed.env.settings.sandbox,
        session=resumed.env,
    )
    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert not target.exists()


# --- A8：续聊成员不占根会话额度（P8） -----------------------------------------


async def test_a_resumed_member_does_not_take_a_root_slot(tmp_path: Path) -> None:
    state, _lead_handle, root_id, member_id, _parent = await _finished_team(tmp_path)
    restarted = _restart(state)
    assert isinstance(resume_session(restarted, root_id, {}), HostSession)
    client = await _serve(restarted)
    try:
        for _ in range(MAX_SESSIONS - 1):
            created = await client.post("/sessions", json={}, headers=_headers())
            assert created.status == 201
        assert len(restarted.sessions) == MAX_SESSIONS
        # 4 个根会话都在跑时，成员仍续得上（它不占根配额）；第 5 个根会话仍被拒。
        resumed = await client.post(f"/sessions/{member_id}/resume", headers=_headers())
        assert resumed.status == 200
        fifth = await client.post("/sessions", json={}, headers=_headers())
        assert fifth.status == 429
        assert (await fifth.json())["error"]["code"] == "TOO_MANY_SESSIONS"
    finally:
        await client.close()


# --- A9：续聊成员数受 `[team] max_members` 约束（P9） ------------------------


async def _finished_members(
    tmp_path: Path, names: list[str], max_members: int
) -> tuple[HostState, str, list[str]]:
    """一个 Lead 派完 `names` 里的成员再逐条停掉；返回宿主、根 id 与成员 id（按名字顺序）。"""
    (tmp_path / "workspace").mkdir(parents=True, exist_ok=True)
    fixture = tmp_path / "turns.json"
    calls = [
        {
            "id": f"c{index}",
            "name": "team_spawn",
            "arguments": {"name": name, "task": f"任务 {name}"},
        }
        for index, name in enumerate(names)
    ]
    entries = [{"content": "派成员", "finish_reason": "tool_calls", "tool_calls": calls}]
    entries += [DONE] * 4
    fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    config = tmp_path / "mini.config.toml"
    config.write_text(f"[team]\nenabled = true\nmax_members = {max_members}\n", encoding="utf-8")
    defaults = AssemblyRequest(
        workspace=str(tmp_path / "workspace"),
        provider="mock",
        fixture=str(fixture),
        session_dir=str(tmp_path / "sessions"),
        approval="auto",
        config=str(config),
    )
    state = HostState(defaults=defaults, allow_auto_approval=True)
    lead = create_session(state, defaults, {})
    assert isinstance(lead, HostSession)
    accepted = submit_message(lead, "派成员")
    assert not isinstance(accepted, Failure)
    await _drain(lead)
    ids = []
    for name in names:
        entry = next(item for item in state.children.values() if item.name == name)
        ids.append(entry.log.session_id)
        stopped = await _call(lead.env, "team_stop", {"name": name})
        assert stopped.result.outcome == "OK"
    for _ in range(3):
        await _drain(lead)
        closed = close_session(lead)
        if closed is None:
            break
    assert closed is None, closed
    return state, lead.log.session_id, ids


async def test_a_member_resume_stops_at_the_configured_limit(tmp_path: Path) -> None:
    state, root_id, ids = await _finished_members(tmp_path, ["scout", "builder", "verifier"], 2)
    restarted = _restart(state)
    lead = resume_session(restarted, root_id, {})
    assert isinstance(lead, HostSession)
    # 上限是读 Lead 的 `[team] max_members`（重装配按同一份 config），缺省 8 由配置层钉。
    assert lead.settings.team_max_members == 2
    client = await _serve(restarted)
    try:
        for member_id in ids[:2]:
            resumed = await client.post(f"/sessions/{member_id}/resume", headers=_headers())
            assert resumed.status == 200
        refused = await client.post(f"/sessions/{ids[2]}/resume", headers=_headers())
        assert refused.status == 429
        assert (await refused.json())["error"]["code"] == "TOO_MANY_MEMBERS"
        assert ids[2] not in restarted.children
    finally:
        await client.close()


# --- A10：形状不漂移 ---------------------------------------------------------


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
