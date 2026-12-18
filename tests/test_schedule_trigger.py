"""seam ②：定时任务触发的消息在日志里落 `trigger`（加法字段，`protocol` 仍 1）。

判据钉「值」：`user/message.payload.trigger` 的键与值；人发的消息没有这一项。
"""

from __future__ import annotations

import json
from pathlib import Path

from mini_harness.events import read_events
from mini_harness.events.record import EventRecord
from mini_harness.session.assembly import AssemblyRequest, Failure
from mini_harness.session.host import HostSession, HostState, create_session, submit_message


def _handle(tmp_path: Path) -> HostSession:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    state = HostState(
        defaults=AssemblyRequest(
            provider="mock",
            fixture=str(fixture),
            session_dir=str(tmp_path / "sessions"),
        )
    )
    handle = create_session(state, state.defaults, {})
    assert isinstance(handle, HostSession)
    return handle


def _user_message(handle: HostSession, content: str) -> EventRecord:
    """按正文挑出被测的那条：同一轮里还可能有技能目录 / 工作区约定的注入消息。"""
    events = read_events(handle.log.path)
    assert not hasattr(events, "reason"), events
    matched = [
        event
        for event in events
        if event.type == "user/message" and event.payload.get("content") == content
    ]
    assert len(matched) == 1, matched
    return matched[0]


async def test_trigger_is_recorded_on_user_message(tmp_path: Path) -> None:
    handle = _handle(tmp_path)
    accepted = submit_message(handle, "跑一次", trigger={"kind": "schedule", "id": "abc123"})
    assert not isinstance(accepted, Failure)
    assert handle.task is not None
    await handle.task

    payload = _user_message(handle, "跑一次").payload
    assert payload["trigger"] == {"kind": "schedule", "id": "abc123"}
    assert payload["source"] == {"kind": "user"}
    assert payload["content"] == "跑一次"


async def test_plain_message_has_no_trigger(tmp_path: Path) -> None:
    handle = _handle(tmp_path)
    accepted = submit_message(handle, "你好")
    assert not isinstance(accepted, Failure)
    assert handle.task is not None
    await handle.task

    payload = _user_message(handle, "你好").payload
    assert "trigger" not in payload
