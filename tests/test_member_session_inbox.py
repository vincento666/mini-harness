"""成员会话收件箱（`change/member-session-inbox`）：人往运行中成员投消息 + 轮末回执。

判据钉「值」：`queued` 与状态码、`turn/start` 条数（忙时不增 = 没被 mid-turn 打断）、注入的
正文与顺序、落账的 `source`（复用代码现值 `{"kind": "user"}`，不新增取值）、回执的正文三段与
目的地、根会话 `/messages` 的既有口径一字不变。seam ①④⑥⑦（回合循环 / 日志 / CLI 黑盒 / 委派）。
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HostServer
from mini_harness.events import EventRecord, read_events
from mini_harness.events.vocabulary import is_known_type
from mini_harness.loop import ENTRY_SUBAGENT, RunOutcome, SessionEnv, run_session_env
from mini_harness.provider import FixtureProvider
from mini_harness.provider.contract import AssistantTurn, Message, ToolSpec
from mini_harness.session.host import HostState, deliver_human_message
from mini_harness.tools import ToolDefinition, ToolRegistry, ToolResult
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.team_messaging import AGENT_INBOX_DEPTH
from test_team_messaging import DONE, _drain, _lead, _member

TOKEN = "member-inbox-" + "m" * 32
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
#: 成员会话 id 必须过宿主的 `SESSION_ID_PATTERN`（32 位小写十六进制）。
MEMBER_ID = "a1" * 16


def _as_member(env: SessionEnv, *, idle: float = 0.0) -> SessionEnv:
    """把测试里的子环境标成成员：轮循环据此在轮边界等消息、并给 Lead 发回执。"""
    return replace(
        env,
        settings=replace(env.settings, team_member_name="builder", team_idle_seconds=idle),
    )


class _GatedProvider:
    """第一次 `generate` 停在闸门上：让「忙」确实落在轮中间。"""

    def __init__(self, *, texts: Sequence[str] = ("第一轮做完", "第二轮做完")) -> None:
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self._texts = list(texts)
        self.calls = 0

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: Any = None,
        on_reasoning: Any = None,
        on_tool_delta: Any = None,
    ) -> AssistantTurn:
        index = min(self.calls, len(self._texts) - 1)
        self.calls += 1
        if self.calls == 1:
            self.entered.set()
            await self.release.wait()
        return AssistantTurn(content=self._texts[index], finish_reason="stop")


class _SignalProvider:
    """第一次 `generate` 挂到取消置位：造一个 `ABORTED` 轮，用来验回执照样发出。"""

    def __init__(self) -> None:
        self.entered = asyncio.Event()

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: Any = None,
        on_reasoning: Any = None,
        on_tool_delta: Any = None,
    ) -> AssistantTurn:
        self.entered.set()
        await signal.wait()
        return AssistantTurn(content="被打断的一轮", finish_reason="stop")


def _gated_read(entered: asyncio.Event, release: asyncio.Event) -> ToolDefinition:
    """`read` 的契约原样保留，只把 `run` 停到闸门上：让「忙」落在工具执行里。"""
    definition = next(item for item in file_tool_definitions() if item.name == "read")

    async def run(args: Any, context: DispatchContext) -> ToolResult:
        entered.set()
        await release.wait()
        return await definition.run(args, context)

    return ToolDefinition(
        name=definition.name,
        description=definition.description,
        args_model=definition.args_model,
        mutates=definition.mutates,
        run=run,
        concurrency=definition.concurrency,
    )


async def _serve(state: HostState) -> TestClient:
    server = HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)
    client = TestClient(TestServer(server._application))
    await client.start_server()
    return client


def _records(log: Any) -> list[EventRecord]:
    got = read_events(log.path)
    assert isinstance(got, list), got
    return got


def _types(log: Any) -> list[str]:
    return [record.type for record in _records(log)]


def _user_messages(log: Any) -> list[dict[str, Any]]:
    return [
        record.payload
        for record in _records(log)
        if record.type == "user/message"
        and isinstance(record.payload.get("source"), dict)
        and record.payload["source"].get("kind") == "user"
    ]


def _receipts(handle: Any) -> list[dict[str, Any]]:
    """Lead 日志里落账的轮末回执：`source.kind="agent"` 且带「第 N 轮收尾」前缀。"""
    return [
        record.payload
        for record in _records(handle.log)
        if record.type == "user/message"
        and isinstance(record.payload.get("source"), dict)
        and record.payload["source"].get("kind") == "agent"
        and " 轮收尾：" in str(record.payload.get("content"))
    ]


async def _run_member(env: SessionEnv, cancel: asyncio.Event) -> asyncio.Task[RunOutcome]:
    return asyncio.create_task(
        run_session_env(prompt="成员任务", entry=ENTRY_SUBAGENT, env=env, cancel=cancel)
    )


async def _until(check: Callable[[], bool], *, timeout: float = 5.0) -> None:
    """等到事实成立；成员在轮边界常驻等消息，所以判据一律「等观察到」而不是「等任务结束」。"""
    deadline = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < deadline, "等的事没发生"
        await asyncio.sleep(0.01)


async def _stop(task: asyncio.Task[RunOutcome], cancel: asyncio.Event) -> None:
    """成员的正常终态是「被取消 / 被停止」，这里用取消位收尾，不 new 一条退出路径。"""
    cancel.set()
    await asyncio.wait_for(task, timeout=10)


async def test_a_busy_member_queues_without_interrupting_the_turn(tmp_path: Path) -> None:
    """忙 → 入队：这一轮的 `turn/start` 不增、`user/message` 不落，改判只在轮边界发生。"""
    state, lead = _lead(tmp_path, [DONE, DONE, DONE])
    provider = _GatedProvider()
    log, env, cancel = _member(tmp_path, state, lead, session_id=MEMBER_ID, provider=provider)
    env = _as_member(env)
    client = await _serve(state)
    try:
        task = await _run_member(env, cancel)
        await asyncio.wait_for(provider.entered.wait(), timeout=5)
        response = await client.post(
            f"/sessions/{log.session_id}/messages",
            json={"content": "顺手把文档也改了"},
            headers=HEADERS,
        )
        assert response.status == 202, await response.text()
        body = await response.json()
        assert body["queued"] is True
        assert body["turn_id"] is None
        # 没有 mid-turn 打断：还是一条 `turn/start`，也没有落账人话。
        assert _types(log).count("turn/start") == 1
        assert _user_messages(log) == []
        provider.release.set()
        await _until(lambda: _types(log).count("turn/start") == 2)
        await _stop(task, cancel)
    finally:
        await client.close()
    records = _records(log)
    starts = [index for index, record in enumerate(records) if record.type == "turn/start"]
    ends = [index for index, record in enumerate(records) if record.type == "turn/end"]
    injected = [
        index
        for index, record in enumerate(records)
        if record.type == "user/message" and record.payload.get("content") == "顺手把文档也改了"
    ]
    assert len(starts) == 2 and len(injected) == 1
    # 注入落在第一轮的 `turn/end` 之后（轮边界），也就是第一轮的模型请求已经结束。
    assert starts[0] < ends[0] < injected[0]
    assert records[injected[0]].payload["source"] == {"kind": "user"}


async def test_queued_messages_are_injected_in_order_at_turn_boundaries(tmp_path: Path) -> None:
    """两条排队消息 → 两个新轮、按投递顺序注入，每条都在轮边界之内。"""
    state, lead = _lead(tmp_path, [DONE, DONE, DONE])
    provider = _GatedProvider(texts=("第一轮做完", "第二条", "第三条"))
    log, env, cancel = _member(tmp_path, state, lead, session_id=MEMBER_ID, provider=provider)
    env = _as_member(env)
    task = await _run_member(env, cancel)
    await asyncio.wait_for(provider.entered.wait(), timeout=5)
    assert deliver_human_message(state, log.session_id, "第二条").outcome == "OK"
    assert deliver_human_message(state, log.session_id, "第三条").outcome == "OK"
    provider.release.set()
    await _until(lambda: _types(log).count("turn/start") == 3)
    await _stop(task, cancel)
    bodies = [payload.get("content") for payload in _user_messages(log)]
    assert bodies == ["第二条", "第三条"]
    assert _types(log).count("turn/start") == 3


async def test_an_idle_member_starts_a_turn_when_a_message_arrives(tmp_path: Path) -> None:
    """空闲（停在轮边界等消息）→ 下一个轮询间隔内自取并开新轮，不等工具间隙。"""
    state, lead = _lead(tmp_path, [DONE, DONE, DONE])
    log, env, cancel = _member(tmp_path, state, lead, session_id=MEMBER_ID, entries=(DONE, DONE))
    env = _as_member(env, idle=30.0)
    task = await _run_member(env, cancel)
    await _until(lambda: _types(log).count("turn/end") == 1)
    started = time.monotonic()
    assert deliver_human_message(state, log.session_id, "现在做第二件事").outcome == "OK"
    await _until(lambda: _types(log).count("turn/start") == 2)
    assert time.monotonic() - started < 2.0
    assert [payload.get("content") for payload in _user_messages(log)] == ["现在做第二件事"]
    await _stop(task, cancel)


async def test_each_member_turn_sends_a_receipt_to_the_lead(tmp_path: Path) -> None:
    """轮末回执：投给 Lead 的同一条 Inbox，正文带轮号 / 收尾词 / 累计步数 / 末条摘要。"""
    state, lead = _lead(tmp_path, [DONE, DONE, DONE])
    log, env, cancel = _member(tmp_path, state, lead, session_id=MEMBER_ID, entries=(DONE,))
    env = _as_member(env)
    task = await _run_member(env, cancel)
    receipts = lambda: [  # noqa: E731 - 判据里就地取值，不另立 helper
        record.payload
        for record in _records(lead.log)
        if record.type == "user/message"
        and isinstance(record.payload.get("source"), dict)
        and record.payload["source"].get("kind") == "agent"
    ]
    await _until(lambda: len(receipts()) == 1)
    await _stop(task, cancel)
    await _drain(lead)
    assert len(receipts()) == 1, receipts()
    content = str(receipts()[0]["content"])
    assert content.startswith("成员 builder 第 1 轮收尾：")
    assert "stop_reason=MODEL_COMPLETED" in content
    assert "累计 1 步" in content
    assert content.endswith("；算了")  # 末条助手正文（`DONE` 的 content）原样带出
    # 回执不改子日志：事件类型仍全部在词表内。
    assert all(is_known_type(record.type) for record in _records(log))


async def test_the_root_session_message_endpoint_is_unchanged(tmp_path: Path) -> None:
    """根会话回归：仍立即起轮、`turn_id`/`queued`/`cursor` 三键不变、人话来源仍是 `user`。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    client = await _serve(state)
    try:
        response = await client.post(
            f"/sessions/{lead.log.session_id}/messages",
            json={"content": "根会话的一句话"},
            headers=HEADERS,
        )
        assert response.status == 202, await response.text()
        body = await response.json()
        assert body["queued"] is False and body["turn_id"] == "s1"
        await _drain(lead)
    finally:
        await client.close()
    sources = [
        record.payload["source"]
        for record in _records(lead.log)
        if record.type == "user/message" and record.payload.get("source") != "skill-catalog"
    ]
    assert sources == [{"kind": "user"}]


async def test_a_member_session_keeps_its_own_entries_only(tmp_path: Path) -> None:
    """反例：不是成员的会话（根）走 `deliver_human_message` 是明确失败，不被当成收件箱成员。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    delivered = deliver_human_message(state, lead.log.session_id, "不该进这里")
    assert delivered.outcome == "TEAM_TARGET_UNKNOWN"
    assert lead.status == "idle"


async def test_a_plain_subagent_is_not_treated_as_a_member(tmp_path: Path) -> None:
    """反例：`name=None` 的普通 subagent 不是成员——端点 404、两层都拒绝、不入队。"""
    state, lead = _lead(tmp_path, [DONE])
    _, _, _ = _member(tmp_path, state, lead, session_id=MEMBER_ID, name=None)
    client = await _serve(state)
    response = await client.post(
        f"/sessions/{MEMBER_ID}/messages", json={"content": "不该进"}, headers=HEADERS
    )
    await client.close()
    assert response.status == 404, await response.text()
    assert deliver_human_message(state, MEMBER_ID, "也不该进").outcome == "TEAM_TARGET_UNKNOWN"


async def test_a_full_member_inbox_refuses_with_429(tmp_path: Path) -> None:
    """箱满 → 429 `TEAM_QUEUE_FULL`；队列长度不变、也不落任何事件（删掉闸门这条就红）。"""
    state, lead = _lead(tmp_path, [DONE])
    log, _, _ = _member(tmp_path, state, lead, session_id=MEMBER_ID)
    for index in range(AGENT_INBOX_DEPTH):
        assert deliver_human_message(state, log.session_id, f"先来的第 {index} 条").outcome == "OK"
    before = _records(log)
    client = await _serve(state)
    try:
        response = await client.post(
            f"/sessions/{log.session_id}/messages",
            json={"content": "第七十几条"},
            headers=HEADERS,
        )
        assert response.status == 429, await response.text()
        body = await response.json()
    finally:
        await client.close()
    assert body["error"]["code"] == "TEAM_QUEUE_FULL"
    assert "收件箱已满" in body["error"]["detail"]
    assert len(state.inbox(log.session_id)) == AGENT_INBOX_DEPTH
    assert _records(log) == before


async def test_a_member_message_body_must_be_json_with_content(tmp_path: Path) -> None:
    """成员端点：非 JSON 与空白 content 都是 400，且都不入队。"""
    state, lead = _lead(tmp_path, [DONE])
    log, _, _ = _member(tmp_path, state, lead, session_id=MEMBER_ID)
    client = await _serve(state)
    try:
        invalid_json = await client.post(
            f"/sessions/{log.session_id}/messages",
            data=b"not json",
            headers={**HEADERS, "Content-Type": "application/json"},
        )
        empty = await client.post(
            f"/sessions/{log.session_id}/messages", json={"content": "   "}, headers=HEADERS
        )
        codes = [
            (invalid_json.status, (await invalid_json.json())["error"]["code"]),
            (empty.status, (await empty.json())["error"]["code"]),
        ]
    finally:
        await client.close()
    assert codes == [(400, "INVALID_ARGUMENT"), (400, "INVALID_ARGUMENT")]
    assert not state.inbox(log.session_id)


async def test_every_member_turn_sends_its_own_receipt(tmp_path: Path) -> None:
    """多轮回执：3 轮各一条，轮号与累计步数逐轮递增（第 1/2/3 轮、累计 1/2/3 步）。"""
    state, lead = _lead(tmp_path, [DONE, DONE, DONE])
    log, env, cancel = _member(tmp_path, state, lead, session_id=MEMBER_ID, entries=(DONE,))
    env = _as_member(env)
    task = await _run_member(env, cancel)
    await _until(lambda: _types(log).count("turn/end") == 1)
    assert deliver_human_message(state, log.session_id, "第二件事").outcome == "OK"
    await _until(lambda: _types(log).count("turn/end") == 2)
    assert deliver_human_message(state, log.session_id, "第三件事").outcome == "OK"
    await _until(lambda: len(_receipts(lead)) == 3)
    await _stop(task, cancel)
    await _drain(lead)
    contents = [str(item["content"]) for item in _receipts(lead)]
    assert len(contents) == 3
    for turn, content in enumerate(contents, start=1):
        assert content.startswith(f"成员 builder 第 {turn} 轮收尾：")
        assert f"累计 {turn} 步" in content


async def test_a_message_waiting_during_a_tool_call_lands_at_the_turn_boundary(
    tmp_path: Path,
) -> None:
    """工具执行中投递：不打断工具、本轮 `turn/start` 不增；收尾后注入并开新轮。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    entered, release = asyncio.Event(), asyncio.Event()
    log, env, cancel = _member(
        tmp_path,
        state,
        lead,
        session_id=MEMBER_ID,
        provider=FixtureProvider(
            entries=[
                {
                    "content": "先读文件",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "name": "read",
                            "arguments": {"file_path": "a.txt"},
                        }
                    ],
                },
                DONE,
            ]
        ),
        registry=ToolRegistry([_gated_read(entered, release)]),
    )
    env = _as_member(env)
    (tmp_path / "children" / "a.txt").write_text("内容", encoding="utf-8")
    client = await _serve(state)
    try:
        task = await _run_member(env, cancel)
        await asyncio.wait_for(entered.wait(), timeout=5)
        response = await client.post(
            f"/sessions/{log.session_id}/messages",
            json={"content": "等工具跑完再做"},
            headers=HEADERS,
        )
        assert response.status == 202, await response.text()
        assert (await response.json())["queued"] is True
        # 工具还在跑：这一轮没有被打断，人话也没有提前落账。
        assert _types(log).count("turn/start") == 1
        assert _user_messages(log) == []
        release.set()
        await _until(lambda: _types(log).count("turn/start") == 2)
    finally:
        await client.close()
    await _stop(task, cancel)
    records = _records(log)
    starts = [index for index, record in enumerate(records) if record.type == "turn/start"]
    ends = [index for index, record in enumerate(records) if record.type == "turn/end"]
    results = [index for index, record in enumerate(records) if record.type == "tool/result"]
    injected = [
        index
        for index, record in enumerate(records)
        if record.type == "user/message" and record.payload.get("content") == "等工具跑完再做"
    ]
    assert len(starts) == 2 and len(injected) == 1
    # 工具结果先落、本轮先收尾，注入才发生在轮边界。
    assert results[0] < ends[0] < injected[0]


async def test_a_receipt_wakes_an_idle_lead(tmp_path: Path) -> None:
    """已裁决行为：成员一轮收尾的回执让**空闲** Lead 自己开一轮（不是缺陷，别改回不唤醒）。"""
    state, lead = _lead(tmp_path, [DONE, DONE])
    _, env, cancel = _member(tmp_path, state, lead, session_id=MEMBER_ID, entries=(DONE,))
    env = _as_member(env)
    assert lead.status == "idle" and lead.turns == 0
    task = await _run_member(env, cancel)
    await _until(lambda: lead.turns == 1)
    records = _records(lead.log)
    assert [record.type for record in records].count("turn/start") == 1
    opening = next(
        record.payload
        for record in records
        if record.type == "user/message" and record.payload.get("source") != "skill-catalog"
    )
    assert opening["source"]["kind"] == "agent"
    assert "第 1 轮收尾" in str(opening["content"])
    await _drain(lead)
    await _stop(task, cancel)


async def test_an_aborted_member_turn_still_sends_a_receipt(tmp_path: Path) -> None:
    """已裁决行为：`ABORTED` 轮也发回执（`stop_reason=ABORTED`），不因取消少一条。"""
    state, lead = _lead(tmp_path, [DONE])
    provider = _SignalProvider()
    _, env, cancel = _member(tmp_path, state, lead, session_id=MEMBER_ID, provider=provider)
    env = _as_member(env)
    task = await _run_member(env, cancel)
    await asyncio.wait_for(provider.entered.wait(), timeout=5)
    cancel.set()
    await asyncio.wait_for(task, timeout=10)
    await _until(lambda: len(_receipts(lead)) == 1)
    await _drain(lead)
    content = str(_receipts(lead)[0]["content"])
    assert "stop_reason=ABORTED" in content
    assert "累计 1 步" in content
