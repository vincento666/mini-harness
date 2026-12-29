"""seam ⑥：`minihns host --http` 的黑盒判据（H1）。

这些判据跑真实子进程 + 真 HTTP：token 只从环境变量读，端口取空闲端口，进程在 finally 里收掉。
"""

from __future__ import annotations

import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Iterable
from pathlib import Path

import httpx
import pytest

from cli_blackbox import _cli, _cli_process
from mini_harness.events import EventLog, read_events
from mini_harness.events.fold import fold

HOST_TOKEN = "h1-test-token-" + "x" * 32


def _user_messages(records: list[dict[str, object]]) -> list[str]:
    """真实用户输入；内置技能在会话开头注入的 `skill-catalog` 消息不算。"""
    return [
        str(record["payload"]["content"])  # type: ignore[index]
        for record in records
        if record["type"] == "user/message" and record["payload"].get("source") != "skill-catalog"  # type: ignore[union-attr]
    ]


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _host_env(token: str) -> dict[str, str]:
    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = token
    return env


def _start_host(
    cwd: Path, port: int, token: str = HOST_TOKEN, *extra: str
) -> subprocess.Popen[str]:
    # Windows 上要新进程组才能把 Ctrl-Break 只发给 host；POSIX 用 SIGTERM。
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    return _cli_process(
        "host",
        "--http",
        "--port",
        str(port),
        *extra,
        cwd=cwd,
        env=_host_env(token),
        creationflags=creationflags,
    )


def _wait_for_health(port: int, timeout: float = 25.0) -> httpx.Response:
    deadline = time.monotonic() + timeout
    # `trust_env=False`：本机的代理环境变量不该决定测试怎么连 loopback。
    with httpx.Client(trust_env=False, timeout=0.5) as client:
        while time.monotonic() < deadline:
            try:
                return client.get(f"http://127.0.0.1:{port}/health")
            except httpx.HTTPError:
                time.sleep(0.05)
    pytest.fail("host 没有在超时内响应 /health")


def _stop(process: subprocess.Popen[str]) -> int:
    """优雅收掉 host：Windows 发 Ctrl-Break（进程组已建好），POSIX 发 SIGTERM。

    硬杀会让 `coverage run` 来不及写 partial，host 那一半就看不见了；收尾必须走信号。
    """
    if process.poll() is not None:
        return process.wait(timeout=10)
    if sys.platform == "win32":
        process.send_signal(signal.CTRL_BREAK_EVENT)
    else:
        process.terminate()
    try:
        return process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill()
        return process.wait(timeout=10)


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {HOST_TOKEN}"}


def _mock_fixture(tmp_path: Path, name: str = "turns.json") -> Path:
    fixture = tmp_path / name
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    return fixture


def _create_session(
    client: httpx.Client, workspace: Path, fixture: Path, **overrides: object
) -> str:
    response = client.post(
        "/sessions",
        headers=_headers(),
        json={
            "workspace": str(workspace),
            "provider": "mock",
            "fixture": str(fixture),
            **overrides,
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["session_id"])


def _session_state(client: httpx.Client, session_id: str) -> dict[str, object]:
    response = client.get(f"/sessions/{session_id}", headers=_headers())
    assert response.status_code == 200, response.text
    return dict(response.json())


def _wait_until_idle(client: httpx.Client, session_id: str, timeout: float = 25.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _session_state(client, session_id)["status"] == "idle":
            return
        time.sleep(0.05)
    pytest.fail("会话没有在超时内回到 idle")


def _wait_for_log(log: Path, marker: str, timeout: float = 25.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if log.is_file():
            text = log.read_text(encoding="utf-8")
            if marker in text:
                return text
        time.sleep(0.05)
    pytest.fail(f"日志里没有等到 {marker}")


def _slow_fixture(workspace: Path, tmp_path: Path) -> Path:
    (workspace / "slow.py").write_text("import time\n\ntime.sleep(1.0)\n", encoding="utf-8")
    fixture = tmp_path / "slow.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "bash", "arguments": {"command": "python slow.py"}}
                    ],
                },
                {"content": "第一段完", "finish_reason": "stop"},
                {"content": "第二段完", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def test_a_full_queue_is_rejected(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(
                client, workspace, fixture, provider="mock", approval="auto"
            )
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第一句"},
            )
            log = session_dir / f"{session_id}.jsonl"
            _wait_for_log(log, '"tool/call"')
            assert (
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "第二句"},
                ).json()["queued"]
                is True
            )
            third = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第三句"},
            )
            assert third.status_code == 429
            assert third.json()["error"]["code"] == "SESSION_BUSY"
            _wait_until_idle(client, session_id)

        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        messages = _user_messages(records)
        assert messages == ["第一句", "第二句"]
    finally:
        _stop(process)


def test_an_empty_message_is_rejected(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            for body in ({"content": ""}, {"content": "   "}, {}):
                response = client.post(
                    f"/sessions/{session_id}/messages", headers=_headers(), json=body
                )
                assert response.status_code == 400
                assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
            state = _session_state(client, session_id)

        assert state["status"] == "idle"
        records = [
            json.loads(line)
            for line in (session_dir / f"{session_id}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        assert not any(record["type"] == "user/message" for record in records)
    finally:
        _stop(process)


def _read_frames(response: httpx.Response, count: int) -> list[dict[str, str]]:
    frames: list[dict[str, str]] = []
    fields: dict[str, str] = {}
    for line in response.iter_lines():
        if line == "":
            if fields:
                frames.append(fields)
                fields = {}
                if len(frames) >= count:
                    break
        elif line.startswith("id: "):
            fields["id"] = line[len("id: ") :]
        elif line.startswith("event: "):
            fields["event"] = line[len("event: ") :]
        elif line.startswith("data: "):
            fields["data"] = line[len("data: ") :]
    return frames


def test_cancel_while_waiting_for_approval_is_unavailable(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _write_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "写"},
            )
            log = session_dir / f"{session_id}.jsonl"
            _wait_for_approval(log)
            cancelled = client.post(f"/sessions/{session_id}/cancel", headers=_headers())
            assert cancelled.status_code == 202
            _wait_until_idle(client, session_id)

        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        responses = [
            record["payload"] for record in records if record["type"] == "approval/response"
        ]
        ends = [record["payload"] for record in records if record["type"] == "turn/end"]
        assert responses[-1]["decision"] == "UNAVAILABLE"
        assert ends[-1]["stop_reason"] == "ABORTED"
        assert not (workspace / "notes.md").exists()
    finally:
        _stop(process)


def test_the_event_stream_carries_cors_headers(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            with client.stream(
                "GET",
                f"/sessions/{session_id}/events",
                headers={**_headers(), "Origin": f"http://127.0.0.1:{port}"},
            ) as response:
                assert response.status_code == 200
                assert response.headers["Access-Control-Allow-Origin"] == f"http://127.0.0.1:{port}"
                _next_frame(response.iter_lines())
    finally:
        _stop(process)


def test_host_frames_equal_the_log(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)
            log = session_dir / f"{session_id}.jsonl"
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                assert response.status_code == 200
                frames = _read_frames(response, len(records))

        assert len(frames) == len(records)
        for frame, record in zip(frames, records, strict=True):
            assert frame["event"] == record["type"]
            assert frame["id"] == str(record["seq"])
            assert json.loads(frame["data"]) == record
    finally:
        _stop(process)


def test_a_cursor_resumes_without_gaps(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)

            for path, headers in (
                (f"/sessions/{session_id}/events?from=3", _headers()),
                (
                    f"/sessions/{session_id}/events",
                    {**_headers(), "Last-Event-ID": "3"},
                ),
            ):
                with client.stream("GET", path, headers=headers) as response:
                    frames = _read_frames(response, 1)
                assert frames[0]["id"] == "4"

            with client.stream(
                "GET", f"/sessions/{session_id}/events?from=0", headers=_headers()
            ) as response:
                frames = _read_frames(response, 1)
            assert frames[0]["id"] == "1"

            negative = client.get(f"/sessions/{session_id}/events?from=-1", headers=_headers())
            not_a_number = client.get(f"/sessions/{session_id}/events?from=abc", headers=_headers())
            still_there = _session_state(client, session_id)

        assert negative.status_code == 400
        assert negative.json()["error"]["code"] == "INVALID_ARGUMENT"
        assert not_a_number.status_code == 400
        assert still_there["status"] == "idle"
    finally:
        _stop(process)


def _parse_sse(lines: Iterable[str]) -> list[dict[str, str]]:
    """把一串 SSE 行切成帧：空行结束一帧，`字段名: 值`。"""
    frames: list[dict[str, str]] = []
    fields: dict[str, str] = {}
    for line in lines:
        if not line:
            if fields:
                frames.append(fields)
                fields = {}
            continue
        name, _, value = line.partition(":")
        fields[name] = value.removeprefix(" ")
    if fields:
        frames.append(fields)
    return frames


def _next_frame(lines: Iterable[str]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in lines:
        text = str(line)
        if text == "":
            if fields:
                return fields
        elif text.startswith("id: "):
            fields["id"] = text[len("id: ") :]
        elif text.startswith("event: "):
            fields["event"] = text[len("event: ") :]
        elif text.startswith("data: "):
            fields["data"] = text[len("data: ") :]
    raise AssertionError("事件流提前结束")


def test_snapshot_messages_are_the_model_context_not_the_control_plane(
    tmp_path: Path,
) -> None:
    """seam ⑥ 追认：snapshot 的 `messages` 就是 fold 出的模型上下文。

    会话里有工具调用与审批，snapshot 也只给模型视角的消息（system/user/assistant/tool），
    与最后一次 `context/assembled` 逐字段相等——远端壳要完整 UI 必须自己从 seq 0 读 durable 帧。
    """
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "a.md").write_text("文件内容", encoding="utf-8")
    fixture = tmp_path / "tool.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "读一个文件",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}
                    ],
                },
                {"content": "读到了", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)

            log = session_dir / f"{session_id}.jsonl"
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            # 控制面记录确实存在（工具调用被记录），追认才有意义。
            assert any(record["type"].startswith("tool/") for record in records)
            durable = read_events(log)

            with client.stream(
                "GET",
                f"/sessions/{session_id}/events?snapshot=1",
                headers=_headers(),
            ) as response:
                first = _next_frame(response.iter_lines())
                assert first["event"] == "snapshot"
                snapshot = json.loads(first["data"])
        # snapshot 就是同前缀 fold 出的模型上下文（含折叠进上下文的工具结果），
        # 不是完整 UI：approval/取消这类控制面记录不在其中。
        assert snapshot["messages"] == [
            message.model_dump(mode="json") for message in fold(durable).messages
        ]
        assert {message["role"] for message in snapshot["messages"]} <= {
            "system",
            "user",
            "assistant",
            "tool",
        }
    finally:
        _stop(process)


def test_snapshot_precedes_only_new_frames(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "three.json"
    fixture.write_text(
        json.dumps(
            [
                {"content": "一", "finish_reason": "stop"},
                {"content": "二", "finish_reason": "stop"},
                {"content": "三", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            for content in ("第一句", "第二句"):
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": content},
                )
                _wait_until_idle(client, session_id)
            log = session_dir / f"{session_id}.jsonl"
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            expected_last = records[-1]["seq"]

            with client.stream(
                "GET",
                f"/sessions/{session_id}/events?snapshot=1",
                headers=_headers(),
            ) as response:
                lines = response.iter_lines()
                first = _next_frame(lines)
                assert first["event"] == "snapshot"
                snapshot = json.loads(first["data"])
                assert snapshot["session_id"] == session_id
                assert snapshot["last_seq"] == expected_last
                assert isinstance(snapshot["messages"], list)
                assert snapshot["messages"][0]["role"] == "system"

                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "第三句"},
                )
                new_frame = _next_frame(lines)

        assert int(new_frame["id"]) == expected_last + 1
        assert json.loads(new_frame["data"])["type"] == "turn/start"
    finally:
        _stop(process)


def test_session_end_sends_stream_end_without_id(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                lines = response.iter_lines()
                assert _next_frame(lines)["event"] == "session/start"
                deleted = client.delete(f"/sessions/{session_id}", headers=_headers())
                assert deleted.status_code == 200

                frames = []
                while True:
                    frame = _next_frame(lines)
                    frames.append(frame)
                    if frame["event"] == "stream/end":
                        break

        assert frames[-1]["data"] == '{"reason": "session_ended"}'
        assert "id" not in frames[-1]
        log = session_dir / f"{session_id}.jsonl"
        assert "stream/end" not in log.read_text(encoding="utf-8")
    finally:
        _stop(process)


def test_a_broken_log_sends_stream_end_on_reconnect(tmp_path: Path) -> None:
    """日志读不动时 Host 先发 `stream/end`（LOG_UNREADABLE）再关流，客户端分得清异常终止。

    当前线用 append observer 推 live 事件、不轮询文件（host-event-observer），所以读失败在
    重连读 backlog 时暴露——这也是唯一会读盘的时刻。
    """
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            log = session_dir / f"{session_id}.jsonl"
            with log.open("a", encoding="utf-8") as handle:
                handle.write("not-json\n")

            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                frames = []
                while True:
                    frame = _next_frame(response.iter_lines())
                    frames.append(frame)
                    if frame["event"] == "stream/end":
                        break

        payload = json.loads(frames[-1]["data"])
        assert payload == {"reason": "error", "code": "LOG_UNREADABLE"}
        assert "id" not in frames[-1]
    finally:
        _stop(process)


def test_a_broken_log_sends_stream_end_for_snapshot(tmp_path: Path) -> None:
    """`?snapshot=1` 遇坏日志与裸 `/events` 同口径：SSE 终止帧，不是 500 INTERNAL（1.2-I1）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            log = session_dir / f"{session_id}.jsonl"
            with log.open("a", encoding="utf-8") as handle:
                handle.write("not-json\n")

            with client.stream(
                "GET", f"/sessions/{session_id}/events?snapshot=1", headers=_headers()
            ) as response:
                assert response.status_code == 200
                assert response.headers["content-type"].startswith("text/event-stream")
                frames = []
                while True:
                    frame = _next_frame(response.iter_lines())
                    frames.append(frame)
                    if frame["event"] == "stream/end":
                        break

        assert [frame["event"] for frame in frames] == ["stream/end"]
        assert json.loads(frames[-1]["data"]) == {"reason": "error", "code": "LOG_UNREADABLE"}
        assert "id" not in frames[-1]
    finally:
        _stop(process)


def test_error_frame_preserves_code_and_detail(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "empty.json"
    fixture.write_text("[]", encoding="utf-8")
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                lines = response.iter_lines()
                assert _next_frame(lines)["event"] == "session/start"
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
                while True:
                    frame = _next_frame(lines)
                    if frame["event"] == "error/model":
                        break

        payload = json.loads(frame["data"])["payload"]
        assert payload["code"] == "PROVIDER_EXHAUSTED"
        assert payload["detail"]
    finally:
        _stop(process)


def test_no_log_download_route(tmp_path: Path) -> None:
    process = _start_host(tmp_path, _free_port(), HOST_TOKEN)
    try:
        port = int(process.args[process.args.index("--port") + 1])
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            response = client.get("/log?path=anything", headers=_headers())
        assert response.status_code == 404
    finally:
        _stop(process)


def test_missing_session_and_bad_json_return_http_errors(tmp_path: Path) -> None:
    process = _start_host(tmp_path, _free_port(), HOST_TOKEN)
    try:
        port = int(process.args[process.args.index("--port") + 1])
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            assert (
                client.get(
                    "/sessions/00000000000000000000000000000000", headers=_headers()
                ).status_code
                == 404
            )
            assert (
                client.post(
                    "/sessions/00000000000000000000000000000000/messages",
                    headers=_headers(),
                    json={},
                ).status_code
                == 404
            )
            assert (
                client.post(
                    "/sessions/00000000000000000000000000000000/cancel", headers=_headers()
                ).status_code
                == 404
            )
            assert (
                client.delete(
                    "/sessions/00000000000000000000000000000000", headers=_headers()
                ).status_code
                == 404
            )
            bad = client.post(
                "/sessions",
                headers={**_headers(), "Content-Type": "application/json"},
                content="not-json",
            )
            assert bad.status_code == 400

            workspace = tmp_path / "workspace"
            workspace.mkdir(exist_ok=True)
            session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
            bad_message = client.post(
                f"/sessions/{session_id}/messages",
                headers={**_headers(), "Content-Type": "application/json"},
                content="not-json",
            )
            assert bad_message.status_code == 400
            bad_approval = client.post(
                f"/sessions/{session_id}/approvals/c1",
                headers={**_headers(), "Content-Type": "application/json"},
                content="not-json",
            )
            assert bad_approval.status_code == 400
            bad_decision = client.post(
                f"/sessions/{session_id}/approvals/c1",
                headers=_headers(),
                json={"decision": "maybe"},
            )
            assert bad_decision.status_code == 400
    finally:
        _stop(process)


def _normalized_log(path: Path) -> list[dict[str, object]]:
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    # `streamed` / `first_token_ms` 是观测字段：是否装了 delta 订阅者会让它们不同，
    # 但会话本身（消息、工具、停止理由）不该因此改变。
    observation_keys = {"streamed", "first_token_ms"}
    normalized: list[dict[str, object]] = []
    for record in records:
        item = {key: value for key, value in record.items() if key not in {"ts", "session_id"}}
        payload = item.get("payload")
        if record.get("type") == "model/response" and isinstance(payload, dict):
            item["payload"] = {
                key: value for key, value in payload.items() if key not in observation_keys
            }
        normalized.append(item)
    return normalized


def test_the_event_stream_mixes_durable_and_delta_frames(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "delta.json"
    fixture.write_text(
        json.dumps(
            [{"content": "你好", "deltas": ["你", "好"], "finish_reason": "stop"}],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                lines = response.iter_lines()
                first = _next_frame(lines)
                assert first["event"] == "session/start"
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
                frames: list[dict[str, str]] = []
                while True:
                    frame = _next_frame(lines)
                    frames.append(frame)
                    if frame["event"] == "model/response":
                        break

        events = [frame["event"] for frame in frames]
        assert "model/request" in events
        assert events.count("model/delta") == 2
        assert events.index("model/request") < events.index("model/delta")
        deltas = [json.loads(frame["data"]) for frame in frames if frame["event"] == "model/delta"]
        assert all("id" not in frame for frame in frames if frame["event"] == "model/delta")
        assert [delta["text"] for delta in deltas] == ["你", "好"]
        response_payload = json.loads(
            next(frame["data"] for frame in frames if frame["event"] == "model/response")
        )
        assert response_payload["payload"]["content"] == "".join(delta["text"] for delta in deltas)
        # 增量属于步：键名是 `step_id`，且与同一步的 `model/response` 对得上（不是轮的 id）。
        assert all(set(delta) == {"step_id", "index", "text"} for delta in deltas)
        assert {delta["step_id"] for delta in deltas} == {response_payload["payload"]["step_id"]}
        log = session_dir / f"{session_id}.jsonl"
        assert "model/delta" not in log.read_text(encoding="utf-8")
    finally:
        _stop(process)


def test_host_emits_durable_assistant_chunks_before_tool_call(tmp_path: Path) -> None:
    """`assistant/chunk` 在 `tool/call` 之前到达；帧带 `id=seq` 并落日志；兼容 reasoning 帧仍在。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "a.md").write_text("alpha\n", encoding="utf-8")
    fixture = tmp_path / "chunks.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "",
                    "finish_reason": "tool_calls",
                    "reasoning_deltas": ["想"],
                    "tool_calls": [
                        {"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}
                    ],
                    "tool_deltas": [{"index": 0, "arguments": '{"file_path"'}],
                },
                {"content": "完成", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--workspace", str(workspace)
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                lines = response.iter_lines()
                assert _next_frame(lines)["event"] == "session/start"
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
                frames: list[dict[str, str]] = []
                while True:
                    frame = _next_frame(lines)
                    frames.append(frame)
                    if frame["event"] == "tool/call":
                        break

        events = [frame["event"] for frame in frames]
        chunk_indexes = [index for index, name in enumerate(events) if name == "assistant/chunk"]
        assert chunk_indexes
        assert events.index("model/request") < chunk_indexes[0]
        assert chunk_indexes[-1] < events.index("tool/call")
        chunk_records = [
            json.loads(frame["data"]) for frame in frames if frame["event"] == "assistant/chunk"
        ]
        assert all(
            str(record["seq"]) == frame["id"]
            for record, frame in zip(
                chunk_records,
                [frame for frame in frames if frame["event"] == "assistant/chunk"],
                strict=True,
            )
        )
        assert all(record["type"] == "assistant/chunk" for record in chunk_records)

        chunks = [record["payload"] for record in chunk_records]
        tool_deltas = [chunk for chunk in chunks if chunk["type"] == "tool-call-delta"]
        assert tool_deltas == [
            {
                "type": "tool-call-delta",
                "step_id": "t1",
                "block_index": 1,
                "index": 0,
                "call_id": "c1",
                "name": "read",
                "fragment": '{"file_path"',
            }
        ]
        starts = sorted(chunk["block_index"] for chunk in chunks if chunk["type"] == "block-start")
        ends = sorted(chunk["block_index"] for chunk in chunks if chunk["type"] == "block-end")
        assert starts == ends == [0, 1]

        reasoning = [
            json.loads(frame["data"]) for frame in frames if frame["event"] == "reasoning/delta"
        ]
        assert [item["text"] for item in reasoning] == ["想"]
        assert all(item["kind"] == "reasoning" for item in reasoning)
        assert all("id" not in frame for frame in frames if frame["event"] == "reasoning/delta")

        log_text = (session_dir / f"{session_id}.jsonl").read_text(encoding="utf-8")
        assert '"type": "assistant/chunk"' in log_text
        assert "model/chunk" not in log_text
    finally:
        _stop(process)


def _normalized_frames(frames: list[dict[str, str]]) -> list[tuple[str, object]]:
    """跨入口比较用：去掉每条记录的会话标识与时间，归一化首 token；保留 chunk 载荷原样。

    入口派生差异不进比较：host 由人发消息、写 `user/message`，且多挂 `present` / `ask_user`
    两个宿主工具，所以 `session/start`、`user/message` 与 `context/assembled`（系统提示与
    指纹随工具集变）整体排除；流式帧与其余 durable 事件必须逐项相等。
    """
    normalized: list[tuple[str, object]] = []
    for frame in frames:
        if frame["event"] in {"session/start", "user/message", "context/assembled"}:
            continue
        data = json.loads(frame["data"])
        data.pop("session_id", None)
        data.pop("ts", None)
        data.pop("seq", None)
        payload = data.get("payload")
        if isinstance(payload, dict) and data.get("type") == "model/response":
            payload.pop("first_token_ms", None)
        if isinstance(payload, dict) and data.get("type") == "model/request":
            payload.pop("tools", None)
        normalized.append((frame["event"], data))
    return normalized


def test_serve_stream_matches_host_frame_sequence(tmp_path: Path) -> None:
    """同一 fixture：`serve --stream` 与 host 的 durable + 兼容 delta + chunk 帧逐项相等。

    第一步跑一条 3 秒的 bash，给 serve 的客户端留出在增量产生之前连上的窗口。
    """
    fixture = tmp_path / "parity.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "先等一会",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "bash", "arguments": {"command": "python slowly.py"}}
                    ],
                },
                {
                    "content": "答案",
                    "deltas": ["答", "案"],
                    "reasoning_deltas": ["想", "一下"],
                    "finish_reason": "stop",
                },
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    slow_script = "import time\n\ntime.sleep(3)\n"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "slowly.py").write_text(slow_script, encoding="utf-8")

    host_port = _free_port()
    host = _start_host(
        tmp_path,
        host_port,
        HOST_TOKEN,
        "--session-dir",
        str(tmp_path / "host-sessions"),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(host_port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{host_port}", timeout=60.0
        ) as client:
            session_id = _create_session(client, workspace, fixture, approval="auto")
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                lines = response.iter_lines()
                assert _next_frame(lines)["event"] == "session/start"
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
                host_frames: list[dict[str, str]] = []
                while True:
                    frame = _next_frame(lines)
                    host_frames.append(frame)
                    if frame["event"] == "turn/end":
                        break
                # host 的 `stream/end(session_ended)` 由显式关闭触发（serve 由进程收尾触发）。
                assert (
                    client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200
                )
                while True:
                    frame = _next_frame(lines)
                    host_frames.append(frame)
                    if frame["event"] == "stream/end":
                        break
    finally:
        _stop(host)

    serve_dir = tmp_path / "serve"
    serve_dir.mkdir()
    (serve_dir / "slowly.py").write_text(slow_script, encoding="utf-8")
    serve_port = _free_port()
    serve = _cli_process(
        "serve",
        "--http",
        "--stream",
        "-p",
        "任务",
        "--port",
        str(serve_port),
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        "--workspace",
        str(workspace),
        "--yes",
        cwd=serve_dir,
    )
    try:
        with httpx.Client(trust_env=False, timeout=60.0) as client:
            deadline = time.monotonic() + 15.0
            serve_frames: list[dict[str, str]] = []
            while time.monotonic() < deadline:
                try:
                    with client.stream("GET", f"http://127.0.0.1:{serve_port}/events") as response:
                        serve_frames = _parse_sse(response.iter_lines())
                    break
                except httpx.HTTPError:
                    time.sleep(0.05)
            assert serve_frames, "serve 没有在超时内给出事件流"
    finally:
        # serve 收尾会自己退出；等它正常结束而不是 SIGTERM，否则子进程的覆盖率 partial 写不下来。
        try:
            serve.wait(timeout=30)
        except subprocess.TimeoutExpired:
            _stop(serve)

    assert _normalized_frames(serve_frames) == _normalized_frames(host_frames)
    assert serve_frames[-1]["event"] == "stream/end"
    assert json.loads(serve_frames[-1]["data"]) == {"reason": "session_ended"}


def test_reasoning_delta_is_a_separate_ephemeral_frame(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "reasoning.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "答案",
                    "deltas": ["答", "案"],
                    "reasoning_deltas": ["想", "一下"],
                    "blocks": [
                        {"type": "reasoning", "text": "想一下"},
                        {"type": "text", "text": "答案"},
                    ],
                    "finish_reason": "stop",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                lines = response.iter_lines()
                assert _next_frame(lines)["event"] == "session/start"
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
                frames = []
                while True:
                    frame = _next_frame(lines)
                    frames.append(frame)
                    if frame["event"] == "model/response":
                        break

        events = [frame["event"] for frame in frames]
        assert events.count("reasoning/delta") == 2
        assert events.count("model/delta") == 2
        assert events.index("reasoning/delta") < events.index("model/delta")
        reasoning = [
            json.loads(frame["data"]) for frame in frames if frame["event"] == "reasoning/delta"
        ]
        assert [item["text"] for item in reasoning] == ["想", "一下"]
        assert all("id" not in frame for frame in frames if frame["event"] == "reasoning/delta")
        response_frame = next(frame for frame in frames if frame["event"] == "model/response")
        response_payload = json.loads(response_frame["data"])
        assert [block["type"] for block in response_payload["payload"]["blocks"]] == [
            "reasoning",
            "text",
        ]
        log = session_dir / f"{session_id}.jsonl"
        assert "reasoning/delta" not in log.read_text(encoding="utf-8")
    finally:
        _stop(process)


def test_a_delta_does_not_move_the_cursor(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "delta-cursor.json"
    fixture.write_text(
        json.dumps(
            [{"content": "你好", "deltas": ["你", "好"], "finish_reason": "stop"}],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)
            log = session_dir / f"{session_id}.jsonl"
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            last_seq = records[-1]["seq"]

            with client.stream(
                "GET",
                f"/sessions/{session_id}/events?snapshot=1",
                headers=_headers(),
            ) as response:
                snapshot = json.loads(_next_frame(response.iter_lines())["data"])

        assert snapshot["last_seq"] == last_seq
        assert snapshot["messages"][-1]["content"] == "你好"
        assert "model/delta" not in log.read_text(encoding="utf-8")
    finally:
        _stop(process)


def test_reconnect_does_not_replay_lost_deltas(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "delta-reconnect.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "你好",
                    "deltas": ["你", "好"],
                    "reasoning_deltas": ["想"],
                    "finish_reason": "stop",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                lines = response.iter_lines()
                assert _next_frame(lines)["event"] == "session/start"
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
                while _next_frame(lines)["event"] != "model/delta":
                    pass
            _wait_until_idle(client, session_id)

            with client.stream(
                "GET",
                f"/sessions/{session_id}/events?snapshot=1",
                headers=_headers(),
            ) as response:
                snapshot = json.loads(_next_frame(response.iter_lines())["data"])

            log = session_dir / f"{session_id}.jsonl"
            text = log.read_text(encoding="utf-8")
        assert snapshot["messages"][-1]["content"] == "你好"
        assert "model/delta" not in text
        assert "reasoning/delta" not in text
        assert text.count('"type": "model/response"') == 1
    finally:
        _stop(process)


def test_a_disconnected_delta_reader_does_not_stop_the_turn(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "delta-disconnect.json"
    fixture.write_text(
        json.dumps(
            [{"content": "你好", "deltas": ["你", "好"], "finish_reason": "stop"}],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            baseline = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{baseline}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, baseline)

            watched = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{watched}/events", headers=_headers()
            ) as response:
                _next_frame(response.iter_lines())
                client.post(
                    f"/sessions/{watched}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
            _wait_until_idle(client, watched)

        assert _normalized_log(session_dir / f"{watched}.jsonl") == _normalized_log(
            session_dir / f"{baseline}.jsonl"
        )
        assert "stream/end" not in (session_dir / f"{watched}.jsonl").read_text(encoding="utf-8")
    finally:
        _stop(process)


def test_a_disconnect_does_not_change_the_session(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            baseline = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{baseline}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, baseline)

            watched = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{watched}/events", headers=_headers()
            ) as response:
                lines = response.iter_lines()
                _next_frame(lines)
                client.post(
                    f"/sessions/{watched}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
                _next_frame(lines)
            _wait_until_idle(client, watched)
            state = _session_state(client, watched)

        assert state["status"] == "idle"
        baseline_log = session_dir / f"{baseline}.jsonl"
        watched_log = session_dir / f"{watched}.jsonl"
        assert _normalized_log(watched_log) == _normalized_log(baseline_log)
    finally:
        _stop(process)


def test_host_outlives_a_session(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)
            health = client.get("/health")
            listed = client.get("/sessions", headers=_headers())

        assert health.status_code == 200
        assert health.json()["sessions"] == 1
        assert [item["session_id"] for item in listed.json()["sessions"]] == [session_id]
    finally:
        _stop(process)


def test_the_session_view_counts_turns_not_steps(tmp_path: Path) -> None:
    """视图的 `turns` 数的是轮（`turn/start`），不是步（`step/start`）：一轮两步时它是 1。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "a.md").write_text("内容", encoding="utf-8")
    fixture = tmp_path / "two-steps.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "读一个文件",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}
                    ],
                },
                {"content": "好", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)
            state = _session_state(client, session_id)

        log = session_dir / f"{session_id}.jsonl"
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        types = [record["type"] for record in records]
        assert types.count("turn/start") == 1
        assert types.count("step/start") == 2
        assert state["turns"] == 1
    finally:
        _stop(process)


def test_a_restarted_list_rebuilds_turns_from_turn_starts(tmp_path: Path) -> None:
    """重启后列表从日志重建 `turns`：数 `turn/start`（轮），不是 `step/start`（步）。"""
    session_dir = tmp_path / "sessions"
    log = EventLog.create(session_dir=session_dir, session_id="s-restart")
    log.append("session/start", {"workspace": str(tmp_path), "prompt": "任务", "provider": "mock"})
    log.append("turn/start", {"turn_id": "s1"})
    log.append("step/start", {"step_id": "t1"})
    log.append("step/end", {"step_id": "t1", "stop_reason": "MODEL_COMPLETED"})
    log.append("step/start", {"step_id": "t2"})
    log.append("step/end", {"step_id": "t2", "stop_reason": "MODEL_COMPLETED"})
    log.append("turn/end", {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 2})
    log.append("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 2})

    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            listed = client.get("/sessions", headers=_headers())

        assert listed.status_code == 200
        items = listed.json()["sessions"]
        assert [(item["session_id"], item["turns"]) for item in items] == [("s-restart", 1)]
    finally:
        _stop(process)


@pytest.mark.skipif(
    sys.platform == "win32", reason="SIGINT 子进程判据在 Linux runner 上跑（与 M7 一致）"
)
def test_sigint_cancels_all_turns_and_writes_session_end(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(
                client, workspace, fixture, provider="mock", approval="auto"
            )
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            log = session_dir / f"{session_id}.jsonl"
            _wait_for_log(log, '"tool/call"')
            process.send_signal(signal.SIGINT)
            code = process.wait(timeout=20)

        assert code == 0
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        types = [record["type"] for record in records]
        ends = [record["payload"] for record in records if record["type"] == "turn/end"]
        assert "error/abort" in types
        assert ends[-1]["stop_reason"] == "ABORTED"
        assert types[-1] == "session/end"
    finally:
        _stop(process)


def test_shutdown_leaves_no_orphan_session(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_ids = [
                _create_session(client, workspace, fixture, provider="mock", approval="auto")
                for _ in range(2)
            ]
            for session_id in session_ids:
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "任务"},
                )
            for session_id in session_ids:
                _wait_for_log(session_dir / f"{session_id}.jsonl", '"tool/call"')
            code = _stop(process)

        assert code == 0
        for session_id in session_ids:
            log = session_dir / f"{session_id}.jsonl"
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            assert records[-1]["type"] == "session/end"
            assert records[-1]["payload"]["stop_reason"] == "MODEL_COMPLETED"
    finally:
        _stop(process)


def test_every_host_error_uses_the_envelope(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(
                client, workspace, fixture, provider="mock", approval="auto"
            )
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第一句"},
            )
            _wait_for_log(session_dir / f"{session_id}.jsonl", '"tool/call"')
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第二句"},
            )
            third = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第三句"},
            )
            running_delete = client.delete(f"/sessions/{session_id}", headers=_headers())
            unknown = client.get("/sessions/" + "0" * 32, headers=_headers())

            responses = {
                401: client.get("/sessions"),
                403: client.get(
                    "/sessions",
                    headers={**_headers(), "Origin": "https://example.com"},
                ),
                404: unknown,
                409: running_delete,
                429: third,
            }
            _wait_until_idle(client, session_id)

        expected_codes = {
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "SESSION_NOT_FOUND",
            409: "SESSION_BUSY",
            429: "SESSION_BUSY",
        }
        for status, response in responses.items():
            assert response.status_code == status
            envelope = response.json()
            assert envelope["error"]["code"] == expected_codes[status]
            detail = str(envelope["error"]["detail"])
            assert HOST_TOKEN[:8] not in detail
            assert "Traceback" not in detail
    finally:
        _stop(process)


def test_the_token_never_reaches_the_log(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _write_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "写"},
            )
            log = session_dir / f"{session_id}.jsonl"
            tool_call_id = _wait_for_approval(log)
            _resolve_approval(client, session_id, tool_call_id, "approve")
            _wait_until_idle(client, session_id)

        assert HOST_TOKEN[:8] not in log.read_text(encoding="utf-8")
    finally:
        _stop(process)


def test_danger_full_access_needs_the_server_flag(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    body = {
        "workspace": str(workspace),
        "provider": "mock",
        "fixture": str(fixture),
        "sandbox": "danger-full-access",
    }

    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            rejected = client.post("/sessions", headers=_headers(), json=body)
        assert rejected.status_code == 400
        assert rejected.json()["error"]["code"] == "INVALID_ARGUMENT"
    finally:
        _stop(process)

    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-danger-full-access",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            allowed = client.post("/sessions", headers=_headers(), json=body)
        assert allowed.status_code == 201
        session_id = allowed.json()["session_id"]
        records = [
            json.loads(line)
            for line in (session_dir / f"{session_id}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        started = next(record["payload"] for record in records if record["type"] == "session/start")
        assert started["sandbox"] == "danger-full-access"
    finally:
        _stop(process)


def test_auto_approval_needs_the_server_flag(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _write_fixture(tmp_path)
    body = {
        "workspace": str(workspace),
        "provider": "mock",
        "fixture": str(fixture),
        "approval": "auto",
    }

    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            rejected = client.post("/sessions", headers=_headers(), json=body)
        assert rejected.status_code == 400
        assert rejected.json()["error"]["code"] == "INVALID_ARGUMENT"
    finally:
        _stop(process)

    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            created = client.post("/sessions", headers=_headers(), json=body)
            assert created.status_code == 201
            session_id = created.json()["session_id"]
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "写"},
            )
            _wait_until_idle(client, session_id)

        records = [
            json.loads(line)
            for line in (session_dir / f"{session_id}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        types = [record["type"] for record in records]
        results = [record["payload"] for record in records if record["type"] == "tool/result"]
        assert results[-1]["outcome"] == "OK"
        assert not any(event_type.startswith("approval/") for event_type in types)
    finally:
        _stop(process)


def _wait_for_approvals(log: Path, count: int) -> list[str]:
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if log.is_file():
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            ids = [
                str(record["payload"]["tool_call_id"])
                for record in records
                if record["type"] == "approval/request"
            ]
            if len(ids) >= count:
                return ids
        time.sleep(0.05)
    pytest.fail(f"没有等到第 {count} 条 approval/request")


def _completion_fixture(workspace: Path, tmp_path: Path) -> Path:
    (workspace / "slow.py").write_text("import time\n\ntime.sleep(1.0)\n", encoding="utf-8")
    fixture = tmp_path / "completion.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "写一个文件",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "name": "write",
                            "arguments": {"file_path": "notes.md", "content": "hello\n"},
                        }
                    ],
                },
                {"content": "第一段完", "finish_reason": "stop"},
                {
                    "content": "跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "call-2", "name": "bash", "arguments": {"command": "python slow.py"}}
                    ],
                },
                {"content": "取消后", "finish_reason": "stop"},
                {"content": "第三段完", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def test_the_host_completion_script(tmp_path: Path) -> None:
    """H1 完成判据：两句话排队、批准一次写、取消一段、snapshot 重连，帧与日志相等。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _completion_fixture(workspace, tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=15.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            log = session_dir / f"{session_id}.jsonl"
            first = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第一句"},
            )
            assert first.status_code == 202
            call_ids = _wait_for_approvals(log, 1)
            second = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第二句"},
            )
            assert second.json()["queued"] is True
            _resolve_approval(client, session_id, call_ids[0], "approve")

            call_ids = _wait_for_approvals(log, 2)
            _resolve_approval(client, session_id, call_ids[1], "approve")
            time.sleep(0.2)
            cancelled = client.post(f"/sessions/{session_id}/cancel", headers=_headers())
            assert cancelled.status_code == 202
            _wait_until_idle(client, session_id)

            third = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第三句"},
            )
            assert third.status_code == 202
            _wait_until_idle(client, session_id)

            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            with client.stream(
                "GET",
                f"/sessions/{session_id}/events?snapshot=1",
                headers=_headers(),
            ) as response:
                snapshot = json.loads(_next_frame(response.iter_lines())["data"])
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                frames = _read_frames(response, len(records))

        assert snapshot["last_seq"] == records[-1]["seq"]
        assert isinstance(snapshot["messages"], list)
        assert len(frames) == len(records)
        for frame, record in zip(frames, records, strict=True):
            assert json.loads(frame["data"]) == record
        types = [record["type"] for record in records]
        ends = [
            record["payload"]["stop_reason"] for record in records if record["type"] == "turn/end"
        ]
        assert types[0] == "session/start"
        assert records[0]["payload"]["entry"] == "host"
        assert ends == ["MODEL_COMPLETED", "ABORTED", "MODEL_COMPLETED"]
        assert "error/abort" in types
        assert (workspace / "notes.md").read_text(encoding="utf-8") == "hello\n"
    finally:
        _stop(process)


def _write_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "write.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "写一个文件",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "name": "write",
                            "arguments": {"file_path": "notes.md", "content": "hello\n"},
                        }
                    ],
                },
                {"content": "写完了", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def _wait_for_approval(log: Path) -> str:
    text = _wait_for_log(log, '"approval/request"')
    records = [json.loads(line) for line in text.splitlines()]
    request = next(record for record in records if record["type"] == "approval/request")
    return str(request["payload"]["tool_call_id"])


def _resolve_approval(
    client: httpx.Client, session_id: str, tool_call_id: str, decision: str
) -> httpx.Response:
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        response = client.post(
            f"/sessions/{session_id}/approvals/{tool_call_id}",
            headers=_headers(),
            json={"decision": decision},
        )
        if response.status_code != 404:
            return response
        time.sleep(0.05)
    pytest.fail(f"审批 {tool_call_id} 一直没有登记")


def test_host_approves_a_write_over_http(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _write_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "写"},
            )
            log = session_dir / f"{session_id}.jsonl"
            tool_call_id = _wait_for_approval(log)
            response = _resolve_approval(client, session_id, tool_call_id, "approve")
            assert response.status_code == 200
            _wait_until_idle(client, session_id)

        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        responses = [
            record["payload"] for record in records if record["type"] == "approval/response"
        ]
        results = [record["payload"] for record in records if record["type"] == "tool/result"]
        assert responses[-1]["decision"] == "APPROVED"
        assert results[-1]["outcome"] == "OK"
        assert (workspace / "notes.md").read_text(encoding="utf-8") == "hello\n"
    finally:
        _stop(process)


def test_host_denies_a_write_over_http(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _write_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "写"},
            )
            log = session_dir / f"{session_id}.jsonl"
            tool_call_id = _wait_for_approval(log)
            response = _resolve_approval(client, session_id, tool_call_id, "deny")
            assert response.status_code == 200
            _wait_until_idle(client, session_id)
            unknown = client.post(
                f"/sessions/{session_id}/approvals/not-a-call",
                headers=_headers(),
                json={"decision": "approve"},
            )
            assert unknown.status_code == 404

        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        responses = [
            record["payload"] for record in records if record["type"] == "approval/response"
        ]
        results = [record["payload"] for record in records if record["type"] == "tool/result"]
        ends = [record["payload"] for record in records if record["type"] == "turn/end"]
        assert responses[-1]["decision"] == "DENIED"
        assert results[-1]["outcome"] == "DENIED_BY_APPROVAL"
        assert ends[-1]["stop_reason"] == "FENCE_DENIED"
        assert not (workspace / "notes.md").exists()
    finally:
        _stop(process)


def test_cancel_ends_only_the_turn(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(
                client, workspace, fixture, provider="mock", approval="auto"
            )
            log = session_dir / f"{session_id}.jsonl"
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第一句"},
            )
            _wait_for_log(log, '"tool/call"')
            queued = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "排队句"},
            )
            assert queued.json()["queued"] is True
            cancelled = client.post(f"/sessions/{session_id}/cancel", headers=_headers())
            assert cancelled.status_code == 202
            _wait_until_idle(client, session_id)

            again = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第三句"},
            )
            assert again.status_code == 202
            _wait_until_idle(client, session_id)

        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        types = [record["type"] for record in records]
        ends = [record["payload"] for record in records if record["type"] == "turn/end"]
        messages = _user_messages(records)
        assert "error/abort" in types
        assert [end["stop_reason"] for end in ends] == [
            "ABORTED",
            "MODEL_COMPLETED",
            "MODEL_COMPLETED",
        ]
        assert messages == ["第一句", "排队句", "第三句"]
    finally:
        _stop(process)


def test_cancel_on_an_idle_session_is_a_noop(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            log = session_dir / f"{session_id}.jsonl"
            before = log.read_bytes()
            response = client.post(f"/sessions/{session_id}/cancel", headers=_headers())
            after = log.read_bytes()

        assert response.status_code == 200
        assert after == before
    finally:
        _stop(process)


def test_delete_closes_only_an_idle_session(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(
                client, workspace, fixture, provider="mock", approval="auto"
            )
            log = session_dir / f"{session_id}.jsonl"
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第一句"},
            )
            _wait_for_log(log, '"tool/call"')
            while_running = client.delete(f"/sessions/{session_id}", headers=_headers())
            assert while_running.status_code == 409
            _wait_until_idle(client, session_id)

            closed = client.delete(f"/sessions/{session_id}", headers=_headers())
            again = client.delete(f"/sessions/{session_id}", headers=_headers())
            replacement = _create_session(
                client, workspace, fixture, provider="mock", approval="auto"
            )

        assert closed.status_code == 200
        assert again.status_code == 404
        assert replacement != session_id
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert records[-1]["type"] == "session/end"
        assert records[-1]["payload"]["stop_reason"] == "MODEL_COMPLETED"
    finally:
        _stop(process)


def test_a_second_message_queues_and_runs_after_the_first(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "slow.py").write_text("import time\n\ntime.sleep(1.0)\n", encoding="utf-8")
    fixture = tmp_path / "slow.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "bash", "arguments": {"command": "python slow.py"}}
                    ],
                },
                {"content": "第一段完", "finish_reason": "stop"},
                {"content": "第二段完", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(
                client, workspace, fixture, provider="mock", approval="auto"
            )
            first = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第一句"},
            )
            assert first.status_code == 202
            assert first.json()["queued"] is False
            log = session_dir / f"{session_id}.jsonl"
            _wait_for_log(log, '"tool/call"')

            second = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第二句"},
            )
            third = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第三句"},
            )
            assert second.status_code == 202
            assert second.json()["queued"] is True
            assert third.status_code == 429
            assert third.json()["error"]["code"] == "SESSION_BUSY"
            _wait_until_idle(client, session_id)

        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        starts = [
            record["payload"]["turn_id"] for record in records if record["type"] == "turn/start"
        ]
        ends = [
            record["payload"]["stop_reason"] for record in records if record["type"] == "turn/end"
        ]
        messages = _user_messages(records)
        types = [record["type"] for record in records]
        first_end = types.index("turn/end")
        second_start = types.index("turn/start", first_end)
        assert starts == ["s1", "s2"]
        assert ends == ["MODEL_COMPLETED", "MODEL_COMPLETED"]
        assert messages == ["第一句", "第二句"]
        assert first_end < second_start
    finally:
        _stop(process)


def test_a_message_starts_a_turn(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            response = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            assert response.status_code == 202
            assert response.json()["queued"] is False
            _wait_until_idle(client, session_id)

        records = [
            json.loads(line)
            for line in (session_dir / f"{session_id}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        types = [record["type"] for record in records]
        start = types.index("turn/start")
        user = types.index("user/message")
        end = types.index("turn/end")
        assert start < user < end
        assert records[user]["payload"]["content"] == "任务"
        assert records[end]["payload"]["stop_reason"] == "MODEL_COMPLETED"
    finally:
        _stop(process)


def test_a_quoted_reply_pins_the_target_snapshot(tmp_path: Path) -> None:
    """S3-D（卡 5 的 Q1 / Q2 / Q4 / Q5 / Q7）：引用只认服务端按 `quote_seq` 固化的快照。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    short = tmp_path / "short.json"
    short.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}] * 2, ensure_ascii=False),
        encoding="utf-8",
    )
    long_text = "长" * 2500
    long_fixture = tmp_path / "long.json"
    long_fixture.write_text(
        json.dumps(
            [
                {"content": long_text, "finish_reason": "stop"},
                {"content": "好", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, short)
            client.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
            )
            _wait_until_idle(client, session_id)
            log = session_dir / f"{session_id}.jsonl"
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            target = next(record for record in records if record["type"] == "model/response")
            stray_user = next(record for record in records if record["type"] == "user/message")
            stray_request = next(record for record in records if record["type"] == "model/request")
            before = sum(1 for record in records if record["type"] == "user/message")

            quoted = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "引用一句", "quote_seq": target["seq"]},
            )
            assert quoted.status_code == 202, quoted.text
            _wait_until_idle(client, session_id)
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            messages = [record for record in records if record["type"] == "user/message"]
            # Q1：五键快照，目标与正文按 `quote_seq` 固化；Q2：`content` 只放本次输入。
            snapshot = messages[-1]["payload"]["quote"]
            assert set(snapshot) == {"seq", "role", "text", "digest", "truncated"}
            assert (snapshot["seq"], snapshot["role"], snapshot["text"]) == (
                target["seq"],
                "assistant",
                "好",
            )
            assert snapshot["truncated"] is False
            assert re.fullmatch(r"[0-9a-f]{64}", snapshot["digest"])
            assert messages[-1]["payload"]["content"] == "引用一句"

            # Q4 / Q5：目标不存在、摘要或非 assistant 行都拒绝，且日志一个字节不新增。
            for quote_seq, code in (
                (987_654_321, "QUOTE_TARGET_NOT_FOUND"),
                (stray_user["seq"], "QUOTE_TARGET_NOT_QUOTABLE"),
                (stray_request["seq"], "QUOTE_TARGET_NOT_QUOTABLE"),
            ):
                refused = client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "再来", "quote_seq": quote_seq},
                )
                assert refused.status_code == 400, refused.text
                assert refused.json()["error"]["code"] == code
            after = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            assert sum(1 for record in after if record["type"] == "user/message") == before + 1

            # Q7：超 2000 字符只截断、不摘要，`digest` 仍对原文取。
            long_id = _create_session(client, workspace, long_fixture)
            client.post(
                f"/sessions/{long_id}/messages", headers=_headers(), json={"content": "任务"}
            )
            _wait_until_idle(client, long_id)
            long_log = session_dir / f"{long_id}.jsonl"
            long_records = [
                json.loads(line) for line in long_log.read_text(encoding="utf-8").splitlines()
            ]
            long_target = next(
                record for record in long_records if record["type"] == "model/response"
            )
            client.post(
                f"/sessions/{long_id}/messages",
                headers=_headers(),
                json={"content": "引用长文", "quote_seq": long_target["seq"]},
            )
            _wait_until_idle(client, long_id)
            long_records = [
                json.loads(line) for line in long_log.read_text(encoding="utf-8").splitlines()
            ]
            long_quote = [record for record in long_records if record["type"] == "user/message"][
                -1
            ]["payload"]["quote"]
            assert long_quote["truncated"] is True
            assert long_quote["text"] == long_text[:2000]
            assert re.fullmatch(r"[0-9a-f]{64}", long_quote["digest"])
    finally:
        _stop(process)


def test_create_session_writes_the_host_entry(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            response = client.post(
                "/sessions",
                headers=_headers(),
                json={
                    "workspace": str(workspace),
                    "provider": "mock",
                    "fixture": str(fixture),
                    "max_steps": 3,
                },
            )
        assert response.status_code == 201
        created = response.json()
        session_id = created["session_id"]
        assert re.fullmatch(r"[0-9a-f]{32}", session_id)
        assert isinstance(created["cursor"], int)

        log = session_dir / f"{session_id}.jsonl"
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        started = next(record["payload"] for record in records if record["type"] == "session/start")
        assert started["entry"] == "host"
        assert started["prompt"] == ""
        assert started["workspace"] == str(workspace.resolve())
        assert started["provider"] == "mock"
        assert started["max_steps"] == 3
    finally:
        _stop(process)


def test_host_rejects_all_interfaces_binding(tmp_path: Path) -> None:
    """通配地址在启动期拒绝（host-single-user-remote）：只接受具体接口字面量。"""
    for wildcard in ("0.0.0.0", "::"):
        result = _cli(
            "host",
            "--http",
            "--host",
            wildcard,
            cwd=tmp_path,
            env=_host_env(HOST_TOKEN),
        )

        assert result.returncode == 2, wildcard
        assert "INVALID_ARGUMENT" in result.stderr, wildcard
        assert list(tmp_path.rglob("*.jsonl")) == []


def test_invalid_bind_arguments_exit_two_without_a_log(tmp_path: Path) -> None:
    for argument in (["--port", "0"], ["--port", "70000"], ["--host", "example.com"]):
        result = _cli(
            "host",
            "--http",
            *argument,
            cwd=tmp_path,
            env=_host_env(HOST_TOKEN),
        )

        assert result.returncode == 2, argument
        assert "INVALID_ARGUMENT" in result.stderr, argument
        assert list(tmp_path.rglob("*.jsonl")) == []


def test_a_bind_failure_exits_two_without_a_log(tmp_path: Path) -> None:
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen()
        port = int(occupied.getsockname()[1])

        result = _cli(
            "host",
            "--http",
            "--port",
            str(port),
            cwd=tmp_path,
            env=_host_env(HOST_TOKEN),
        )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert list(tmp_path.rglob("*.jsonl")) == []


def test_a_bad_session_request_leaves_no_log(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    fixture = _mock_fixture(tmp_path)
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    invalid_config_workspace = tmp_path / "invalid-config"
    invalid_config_workspace.mkdir()
    (invalid_config_workspace / "mini.config.toml").write_text(
        'max_steps = "three"\n', encoding="utf-8"
    )
    unknown_tool_workspace = tmp_path / "unknown-tool"
    unknown_tool_workspace.mkdir()
    (unknown_tool_workspace / "mini.config.toml").write_text(
        'tools = ["web_search"]\n', encoding="utf-8"
    )

    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        bad_bodies = [
            {
                "workspace": str(invalid_config_workspace),
                "provider": "mock",
                "fixture": str(fixture),
            },
            {
                "workspace": str(workspace),
                "provider": "openai",
                "base_url": "http://127.0.0.1:1/v1",
                "model": "m",
                "api_key_env": "MINIHNS_HOST_TEST_UNSET_KEY",
            },
            {"workspace": str(unknown_tool_workspace), "provider": "mock", "fixture": str(fixture)},
            {"auto_approve": True},
            {"max_steps": "three"},
        ]
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            for body in bad_bodies:
                response = client.post("/sessions", headers=_headers(), json=body)
                assert response.status_code == 400, body
                assert response.json()["error"]["code"] == "INVALID_ARGUMENT"

        assert list(session_dir.glob("*.jsonl")) == []
    finally:
        _stop(process)


def test_the_session_cap_is_enforced(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    body = {"workspace": str(workspace), "provider": "mock", "fixture": str(fixture)}
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            for _ in range(4):
                created = client.post("/sessions", headers=_headers(), json=body)
                assert created.status_code == 201

            fifth = client.post("/sessions", headers=_headers(), json=body)
            listed = client.get("/sessions", headers=_headers())

        assert fifth.status_code == 429
        assert fifth.json()["error"]["code"] == "TOO_MANY_SESSIONS"
        assert len(listed.json()["sessions"]) == 4
        assert len(list(session_dir.glob("*.jsonl"))) == 4
    finally:
        _stop(process)


def test_live_children_do_not_take_root_slots(tmp_path: Path) -> None:
    """4 个根各带一个活子会话：列表超过 4 条，根配额仍是 4（第 5 个仍 429）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "with-child.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "派一个子代理",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "subagent", "arguments": {"task": "慢任务"}}
                    ],
                },
                {
                    "content": "先跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c2",
                            "name": "bash",
                            "arguments": {"command": "sleep 10", "timeout_seconds": 10},
                        }
                    ],
                },
                {"content": "子完成", "finish_reason": "stop"},
                {"content": "父结束", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            roots = [_create_session(client, workspace, fixture, approval="auto") for _ in range(4)]
            for root in roots:
                posted = client.post(
                    f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
                )
                assert posted.status_code == 202, posted.text

            deadline = time.monotonic() + 25.0
            listed: list[dict[str, object]] = []
            while time.monotonic() < deadline:
                listed = list(client.get("/sessions", headers=_headers()).json()["sessions"])
                running = [
                    item
                    for item in listed
                    if item.get("status") == "running" and item.get("depth") == 1
                ]
                if len(running) == 4:
                    break
                time.sleep(0.05)
            assert len(running) == 4
            assert len(listed) > 4
            # 活子会话不进 `state.sessions`：根配额与上限数值都不动。
            health = client.get("/health").json()
            assert health["sessions"] == 4
            assert health["capabilities"]["max_sessions"] == 4

            fifth = client.post(
                "/sessions",
                headers=_headers(),
                json={"workspace": str(workspace), "provider": "mock", "fixture": str(fixture)},
            )
            assert fifth.status_code == 429
            assert fifth.json()["error"]["code"] == "TOO_MANY_SESSIONS"

            for root in roots:
                assert (
                    client.post(f"/sessions/{root}/cancel", headers=_headers()).status_code == 202
                )
            for root in roots:
                _wait_until_idle(client, root)
    finally:
        _stop(process)


def test_live_children_do_not_consume_root_slots(tmp_path: Path) -> None:
    """3 个根各带一个活子会话：根额度只数根，第 4 个 `POST /sessions` 仍是 201。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "with-child.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "派一个子代理",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "subagent", "arguments": {"task": "慢任务"}}
                    ],
                },
                {
                    "content": "先跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c2",
                            "name": "bash",
                            "arguments": {"command": "sleep 10", "timeout_seconds": 10},
                        }
                    ],
                },
                {"content": "子完成", "finish_reason": "stop"},
                {"content": "父结束", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            roots = [_create_session(client, workspace, fixture, approval="auto") for _ in range(3)]
            for root in roots:
                posted = client.post(
                    f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
                )
                assert posted.status_code == 202, posted.text

            deadline = time.monotonic() + 25.0
            running: list[dict[str, object]] = []
            while time.monotonic() < deadline:
                running = [
                    item
                    for item in client.get("/sessions", headers=_headers()).json()["sessions"]
                    if item.get("status") == "running" and item.get("depth") == 1
                ]
                if len(running) == 3:
                    break
                time.sleep(0.05)
            assert len(running) == 3
            # 三条活子会话不在根额度里：`/health` 的会话数仍是 3 个根。
            assert client.get("/health").json()["sessions"] == 3

            fourth = client.post(
                "/sessions",
                headers=_headers(),
                json={"workspace": str(workspace), "provider": "mock", "fixture": str(fixture)},
            )
            assert fourth.status_code == 201, fourth.text
            assert fourth.json()["session_id"] != ""

            for root in roots:
                assert (
                    client.post(f"/sessions/{root}/cancel", headers=_headers()).status_code == 202
                )
            for root in roots:
                _wait_until_idle(client, root)
    finally:
        _stop(process)


def test_an_invalid_session_id_is_rejected(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            short = client.get("/sessions/xyz", headers=_headers())
            traversal = client.get("/sessions/%2E%2E/secret/events", headers=_headers())
            unknown = client.get("/sessions/" + "0" * 32, headers=_headers())

        assert short.status_code == 400
        assert short.json()["error"]["code"] == "INVALID_ARGUMENT"
        assert traversal.status_code == 400
        assert traversal.json()["error"]["code"] == "INVALID_ARGUMENT"
        assert unknown.status_code == 404
        assert unknown.json()["error"]["code"] == "SESSION_NOT_FOUND"
    finally:
        _stop(process)


def test_a_foreign_origin_is_forbidden(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port)
    try:
        _wait_for_health(port)
        base_url = f"http://127.0.0.1:{port}"
        with httpx.Client(trust_env=False, base_url=base_url, timeout=5.0) as client:
            foreign = client.post(
                "/sessions",
                json={"provider": "mock"},
                headers={
                    "Authorization": f"Bearer {HOST_TOKEN}",
                    "Origin": "https://example.com",
                },
            )
            assert foreign.status_code == 403
            assert foreign.json()["error"]["code"] == "FORBIDDEN"

            null_preflight = client.options(
                "/sessions",
                headers={
                    "Origin": "null",
                    "Access-Control-Request-Method": "POST",
                },
            )
            assert null_preflight.status_code == 403

            preflight = client.options(
                "/sessions",
                headers={
                    "Origin": base_url,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type",
                },
            )
            assert preflight.status_code == 204
            assert preflight.headers["Access-Control-Allow-Origin"] == base_url
            allow_headers = preflight.headers["Access-Control-Allow-Headers"].lower()
            assert "authorization" in allow_headers
            assert "content-type" in allow_headers
    finally:
        _stop(process)


def test_host_rejects_missing_or_wrong_token(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port)
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            missing = client.get("/sessions")
            wrong = client.get("/sessions", headers={"Authorization": "Bearer wrong"})
            allowed = client.get("/sessions", headers={"Authorization": f"Bearer {HOST_TOKEN}"})

        assert missing.status_code == 401
        assert missing.json()["error"]["code"] == "UNAUTHORIZED"
        assert wrong.status_code == 401
        assert wrong.json()["error"]["code"] == "UNAUTHORIZED"
        assert allowed.status_code == 200
        assert allowed.json() == {"sessions": []}
    finally:
        _stop(process)


def test_host_starts_and_health_is_public(tmp_path: Path) -> None:
    port = _free_port()
    env_without_token = dict(os.environ)
    env_without_token.pop("MINIHNS_HOST_TOKEN", None)

    missing = _cli(
        "host",
        "--http",
        "--port",
        str(port),
        cwd=tmp_path,
        env=env_without_token,
    )

    assert missing.returncode == 2
    assert "INVALID_ARGUMENT" in missing.stderr
    assert list(tmp_path.rglob("*.jsonl")) == []

    process = _start_host(tmp_path, port)
    try:
        response = _wait_for_health(port)

        assert response.status_code == 200
        assert response.json() == {
            "protocol": 1,
            "sessions": 0,
            "features": ["delta", "chunks", "quote"],
            "capabilities": {
                "allow_danger_full_access": False,
                "allow_auto_approval": False,
                "max_sessions": 4,
                "queue_depth": 1,
                "approval_timeout_seconds": 300,
                "schedules": 20,
            },
        }
    finally:
        _stop(process)


def test_host_resume_uses_existing_session(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "resume.json"
    fixture.write_text(
        json.dumps(
            [
                {"content": "一", "finish_reason": "stop"},
                {"content": "二", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "一"},
            )
            _wait_until_idle(client, session_id)
            assert client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200

            resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 200
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "二"},
            )
            _wait_until_idle(client, session_id)

        log = session_dir / f"{session_id}.jsonl"
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert sum(1 for record in records if record["type"] == "session/start") == 1
        assert len(_user_messages(records)) == 2
    finally:
        _stop(process)


def test_host_lists_ended_sessions_after_restart(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    first_port = _free_port()
    first = _start_host(tmp_path, first_port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(first_port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{first_port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)
            assert client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200
    finally:
        _stop(first)

    second_port = _free_port()
    second = _start_host(tmp_path, second_port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(second_port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{second_port}", timeout=10.0
        ) as client:
            listed = client.get("/sessions", headers=_headers())
        assert listed.status_code == 200
        entries = {entry["session_id"]: entry for entry in listed.json()["sessions"]}
        assert entries[session_id]["status"] == "ended"
    finally:
        _stop(second)


def test_a_resumed_session_is_listed_once(tmp_path: Path) -> None:
    """跨重启 resume 后同一 id 只出一条：磁盘索引里的旧 `ended` 不得与活句柄并列。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    first_port = _free_port()
    first = _start_host(tmp_path, first_port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(first_port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{first_port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)
            assert client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200
    finally:
        _stop(first)

    second_port = _free_port()
    second = _start_host(tmp_path, second_port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(second_port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{second_port}", timeout=10.0
        ) as client:
            resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 200, resumed.text
            listed = client.get("/sessions", headers=_headers())
        matches = [
            entry for entry in listed.json()["sessions"] if entry["session_id"] == session_id
        ]
        assert len(matches) == 1
        assert matches[0]["status"] == "idle"
    finally:
        _stop(second)


def test_unknown_session_ids_are_404_on_every_route(tmp_path: Path) -> None:
    """未登记的 id 在每条会话路由上都是同一个 404 信封，不是 500 或静默成功。"""
    local = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(local))
    missing = "0" * 32
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            requests = [
                ("POST", f"/sessions/{missing}/messages", {"content": "任务"}),
                ("POST", f"/sessions/{missing}/cancel", None),
                ("POST", f"/sessions/{missing}/resume", None),
                ("POST", f"/sessions/{missing}/approvals/c1", {"decision": "approve"}),
                ("DELETE", f"/sessions/{missing}", None),
                ("GET", f"/sessions/{missing}/events", None),
            ]
            for method, path, body in requests:
                response = client.request(method, path, headers=_headers(), json=body)
                assert response.status_code == 404, (method, path, response.text)
                assert response.json()["error"]["code"] == "SESSION_NOT_FOUND"
    finally:
        _stop(process)


def test_bad_json_and_bad_field_types_are_400(tmp_path: Path) -> None:
    """请求体读不成 JSON、或形状/类型不对，都是 400 的 INVALID_ARGUMENT 信封。"""
    local = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(local))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            broken = {"Authorization": f"Bearer {HOST_TOKEN}", "Content-Type": "application/json"}
            for path in (
                "/sessions",
                f"/sessions/{session_id}/messages",
                f"/sessions/{session_id}/approvals/c1",
            ):
                response = client.post(path, headers=broken, content=b"{not json")
                assert response.status_code == 400, (path, response.text)
                assert response.json()["error"]["code"] == "INVALID_ARGUMENT"

            for body in ([1, 2], {"max_steps": "many"}):
                response = client.post("/sessions", headers=_headers(), json=body)
                assert response.status_code == 400, response.text
                assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
    finally:
        _stop(process)


def test_projections_endpoint_returns_todos(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    session_dir.mkdir()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            listed = client.get(f"/sessions/{session_id}/projections/todos", headers=_headers())
            assert listed.status_code == 200, listed.text
            body = listed.json()
            assert body["name"] == "todos"
            assert body["state_version"] == 1
            assert body["value"] == []

            unknown = client.get(f"/sessions/{session_id}/projections/nope", headers=_headers())
            assert unknown.status_code == 404
    finally:
        _stop(process)


def test_events_emit_todo_projection_frame(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    session_dir.mkdir()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "todo.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "先记一笔",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "name": "todo",
                            "arguments": {
                                "items": [{"id": "t1", "text": "写判据", "status": "pending"}]
                            },
                        }
                    ],
                },
                {"content": "完", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                assert response.status_code == 200
                seen: dict[str, str] = {}
                for line in response.iter_lines():
                    if line == "":
                        if seen.get("event") == "session/projection":
                            break
                        seen = {}
                    elif line.startswith("event: "):
                        seen["event"] = line[len("event: ") :]
                    elif line.startswith("data: "):
                        seen["data"] = line[len("data: ") :]
                assert seen.get("event") == "session/projection"
                assert "t1" in seen.get("data", "")
    finally:
        _stop(process)


def test_question_endpoint_rejects_unknown_id(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    session_dir.mkdir()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            response = client.post(
                f"/sessions/{session_id}/questions/nope",
                headers=_headers(),
                json={"answer": "A"},
            )
            assert response.status_code == 404
            bad = client.post(
                f"/sessions/{session_id}/questions/nope",
                headers=_headers(),
                json={"answer": ""},
            )
            assert bad.status_code == 400
    finally:
        _stop(process)
