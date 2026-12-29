"""seam ⑥：会话标题（A③）——列表 / 详情 / resume / delete 的 `title` 派生，与模型总结。"""

from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import httpx
import pytest

import mini_harness.session.host as host_module
from cli_blackbox import _cli
from mini_harness.events import EventLog
from mini_harness.session.host import HostSession, request_title
from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _mock_fixture,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_until_idle,
)


def _start(tmp_path: Path, session_dir: Path, *extra: str) -> tuple[int, subprocess.Popen[str]]:
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), *extra)
    _wait_for_health(port)
    return port, process


def _client(port: int) -> httpx.Client:
    return httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0)


def _title(client: httpx.Client, session_id: str) -> str:
    response = client.get(f"/sessions/{session_id}", headers=_headers())
    assert response.status_code == 200, response.text
    return str(response.json()["title"])


def test_a_new_session_title_is_the_id_prefix_in_every_view(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            expected = session_id[:8]

            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
            assert [item["title"] for item in listed] == [expected]
            assert _title(client, session_id) == expected

            closed = client.delete(f"/sessions/{session_id}", headers=_headers())
            assert closed.status_code == 200, closed.text
            assert closed.json()["title"] == expected

            resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 200, resumed.text
            assert resumed.json()["title"] == expected
    finally:
        _stop(process)


def test_the_first_message_becomes_the_title(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "  帮我\n修一下   这个 bug  "},
            )
            _wait_until_idle(client, session_id)

            assert _title(client, session_id) == "帮我 修一下 这个 bug"

        records = [
            json.loads(line)
            for line in (session_dir / f"{session_id}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        assert all("title" not in record["payload"] for record in records)
    finally:
        _stop(process)


def test_title_truncates_at_eighty_code_points(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            exactly = _create_session(client, workspace, fixture)
            longer = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{exactly}/messages",
                headers=_headers(),
                json={"content": "中" * 80},
            )
            client.post(
                f"/sessions/{longer}/messages",
                headers=_headers(),
                json={"content": "中" * 81},
            )
            _wait_until_idle(client, exactly)
            _wait_until_idle(client, longer)

            assert _title(client, exactly) == "中" * 80
            truncated = _title(client, longer)
            assert len(truncated) == 81
            assert truncated.endswith("…")
            assert truncated[:-1] == "中" * 80
    finally:
        _stop(process)


def test_later_messages_do_not_replace_the_title(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            normal = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{normal}/messages", headers=_headers(), json={"content": "第一条任务"}
            )
            _wait_until_idle(client, normal)
            client.post(
                f"/sessions/{normal}/messages", headers=_headers(), json={"content": "第二条"}
            )
            _wait_until_idle(client, normal)
            assert _title(client, normal) == "第一条任务"

            # 首条消息恰好等于 id 前 8 位：第二条也不能覆盖。
            boundary = _create_session(client, workspace, fixture)
            prefix = boundary[:8]
            client.post(
                f"/sessions/{boundary}/messages", headers=_headers(), json={"content": prefix}
            )
            _wait_until_idle(client, boundary)
            client.post(
                f"/sessions/{boundary}/messages", headers=_headers(), json={"content": "第二条"}
            )
            _wait_until_idle(client, boundary)
            assert _title(client, boundary) == prefix
    finally:
        _stop(process)


def test_a_rejected_blank_message_does_not_occupy_the_title(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            for body in ({"content": ""}, {"content": "   "}):
                rejected = client.post(
                    f"/sessions/{session_id}/messages", headers=_headers(), json=body
                )
                assert rejected.status_code == 400
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "真正的任务"},
            )
            _wait_until_idle(client, session_id)

            assert _title(client, session_id) == "真正的任务"
    finally:
        _stop(process)


def test_injected_messages_do_not_become_the_title(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    session_dir.mkdir()
    injected = EventLog.create(session_dir=session_dir, session_id="injected-only")
    injected.append("session/start", {"workspace": str(tmp_path), "prompt": "", "provider": "mock"})
    injected.append("turn/start", {"turn_id": "s1"})
    injected.append(
        "user/message",
        {"turn_id": "s1", "content": "AGENTS 正文", "source": "workspace-instructions"},
    )
    injected.append(
        "user/message",
        {"turn_id": "s1", "content": "目标轮", "source": {"kind": "goal", "round": 1}},
    )
    injected.append("turn/end", {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 0})
    injected.append("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 0})

    # 旧日志缺 `source`：按人类消息处理。
    old = EventLog.create(session_dir=session_dir, session_id="old-style")
    old.append("session/start", {"workspace": str(tmp_path), "prompt": "", "provider": "mock"})
    old.append("turn/start", {"turn_id": "s1"})
    old.append("user/message", {"turn_id": "s1", "content": "旧日志的任务"})
    old.append("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 0})

    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
        titles = {item["session_id"]: item["title"] for item in listed}
        assert titles == {"injected-only": "injected", "old-style": "旧日志的任务"}
    finally:
        _stop(process)


def test_a_skill_command_uses_its_raw_input(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    skill = workspace / ".minihns" / "skills" / "review"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\nname: review\ndescription: 审查改动\n---\n\n审查正文\n", encoding="utf-8"
    )
    fixture = _mock_fixture(tmp_path)
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            accepted = client.post(
                f"/sessions/{session_id}/commands",
                headers=_headers(),
                json={"name": "review", "arguments": "检查一下"},
            )
            assert accepted.status_code == 202, accepted.text
            _wait_until_idle(client, session_id)

            assert _title(client, session_id) == "/review 检查一下"
    finally:
        _stop(process)


def test_a_run_session_uses_its_prompt(tmp_path: Path) -> None:
    ended = tmp_path / "ended"
    ended.mkdir()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    other = tmp_path / "other"
    other.mkdir()
    fixture = _mock_fixture(tmp_path)
    for prompt in ("整理报告", "   "):
        result = _cli(
            "run",
            "-p",
            prompt,
            "--provider",
            "mock",
            "--fixture",
            str(fixture),
            "--workspace",
            str(workspace),
            "--session-dir",
            str(ended),
            cwd=tmp_path,
        )
        assert result.returncode == 0, result.stderr

    port, process = _start(tmp_path, ended, "--workspace", str(other))
    try:
        with _client(port) as client:
            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
        titles = {item["session_id"]: item["title"] for item in listed}
        for path in ended.glob("*.jsonl"):
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            prompt = next(
                record["payload"].get("prompt", "")
                for record in records
                if record["type"] == "session/start"
            )
            expected = prompt.strip() or path.stem[:8]
            assert titles[path.stem] == expected
    finally:
        _stop(process)


def _delegating_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "delegating.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "派一个子代理",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "subagent", "arguments": {"task": "子任务"}}
                    ],
                },
                {"content": "子会话的答案", "finish_reason": "stop"},
                {"content": "父结束", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def test_a_subagent_title_is_its_task(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _delegating_fixture(tmp_path)
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            parent = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{parent}/messages", headers=_headers(), json={"content": "任务"}
            )
            _wait_until_idle(client, parent)

            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
        child = next(item for item in listed if item.get("parent_session_id") == parent)
        assert child["title"] == "子任务"
    finally:
        _stop(process)


def _fixture(tmp_path: Path, entries: list[dict[str, Any]]) -> Path:
    fixture = tmp_path / "title-fixture.json"
    fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    return fixture


def _records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _ask_title(client: httpx.Client, session_id: str) -> dict[str, Any]:
    response = client.post(f"/sessions/{session_id}/title", headers=_headers())
    assert response.status_code == 200, response.text
    return cast(dict[str, Any], response.json())


def test_the_model_summary_becomes_the_persistent_title(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    # mock 的标题请求用独立 provider 实例：它和首轮各从第 0 条读起。
    fixture = _fixture(tmp_path, [{"content": "修复登录崩溃", "finish_reason": "stop"}])
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "请帮我查一下登录接口为什么会崩，顺便补一个回归测试"},
            )
            _wait_until_idle(client, session_id)
            log_path = session_dir / f"{session_id}.jsonl"
            before = _records(log_path)

            result = _ask_title(client, session_id)

            assert result == {"title": "修复登录崩溃", "generated": True}
            assert _title(client, session_id) == "修复登录崩溃"
            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
            assert [item["title"] for item in listed] == ["修复登录崩溃"]

            # 标题请求不落事件：日志逐行一致，只有首条消息那一轮。
            after = _records(log_path)
            assert after == before
            assert sum(1 for record in after if record["type"] == "turn/start") == 1
            # 内置技能在会话开头注入一条 `skill-catalog` 消息，真实输入只有这一条。
            assert (
                sum(
                    1
                    for record in after
                    if record["type"] == "user/message"
                    and record["payload"].get("source") != "skill-catalog"
                )
                == 1
            )
            assert all("title" not in record["payload"] for record in after)

        sidecar = session_dir / f"{session_id}.jsonl.title"
        assert sidecar.read_text(encoding="utf-8") == "修复登录崩溃"
    finally:
        _stop(process)

    # 重启后扫描优先读 sidecar：不是从首条消息重新派生。
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
        assert [item["title"] for item in listed] == ["修复登录崩溃"]
    finally:
        _stop(process)


def test_an_empty_model_reply_keeps_the_derived_title(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _fixture(tmp_path, [{"content": "", "finish_reason": "stop"}])
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "帮我总结一下这次需求"},
            )
            _wait_until_idle(client, session_id)

            result = _ask_title(client, session_id)

            assert result == {"title": "帮我总结一下这次需求", "generated": False}
            assert not (session_dir / f"{session_id}.jsonl.title").exists()
    finally:
        _stop(process)


def test_a_title_before_any_message_requests_nothing(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port, process = _start(tmp_path, session_dir)
    try:
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            result = _ask_title(client, session_id)
            assert result == {"title": session_id[:8], "generated": False}
            records = _records(session_dir / f"{session_id}.jsonl")
            assert all(record["type"] != "turn/start" for record in records)
    finally:
        _stop(process)


def _title_handle(tmp_path: Path, provider: Any) -> Any:
    log = EventLog.create(session_dir=tmp_path, session_id="0" * 32)
    log.append("session/start", {"workspace": str(tmp_path), "prompt": "", "provider": "mock"})
    log.append("turn/start", {"turn_id": "s1"})
    log.append(
        "user/message",
        {"turn_id": "s1", "content": "修登录 bug", "source": {"kind": "user"}},
    )
    return SimpleNamespace(
        log=log,
        title="修登录 bug",
        title_provider=provider,
        title_task=None,
        title_attempted=False,
        title_generated=False,
    )


class _SlowProvider:
    async def generate(self, *args: object, **kwargs: object) -> object:
        await asyncio.sleep(60)
        raise AssertionError("超时之后不该走到这里")


class _BrokenProvider:
    async def generate(self, *args: object, **kwargs: object) -> object:
        # 适配器里的意外异常是 Exception 族里不显眼的成员：捕获范围要能接住它。
        raise ValueError("adapter exploded")


def test_a_slow_title_request_times_out_and_keeps_the_derived_title(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(host_module, "TITLE_TIMEOUT_SECONDS", 0.01)
    handle = _title_handle(tmp_path, _SlowProvider())

    asyncio.run(request_title(cast(HostSession, handle)))

    assert handle.title == "修登录 bug"
    assert handle.title_generated is False
    assert not (tmp_path / f"{handle.log.session_id}.jsonl.title").exists()


def test_a_crashing_title_provider_keeps_the_derived_title(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(host_module, "TITLE_TIMEOUT_SECONDS", 1.0)
    handle = _title_handle(tmp_path, _BrokenProvider())

    asyncio.run(request_title(cast(HostSession, handle)))

    assert handle.title == "修登录 bug"
    assert handle.title_generated is False
