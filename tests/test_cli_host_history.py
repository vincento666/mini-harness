"""seam ⑥：host 历史只读回放与跨重启 resume 的黑盒判据（A④）。

这些判据跑真实子进程 + 真 HTTP：历史回放对日志零写入，跨重启 resume 只在日志事实
上重装配；工作区围栏与索引边界都按 host-api / session-resume 的规格判。
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

import httpx
import pytest

from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _mock_fixture,
    _session_state,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_until_idle,
)

MACOS = sys.platform == "darwin"
BWRAP = shutil.which("bwrap")
WRITE_DENY_AVAILABLE = MACOS or bool(BWRAP)


def _client(port: int, timeout: float = 10.0) -> httpx.Client:
    return httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=timeout)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _records(log: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def _all_frames(response: httpx.Response) -> list[dict[str, str]]:
    """读完整个 SSE 响应：帧以空行分隔，字段形如 `name: value`。"""
    frames: list[dict[str, str]] = []
    fields: dict[str, str] = {}
    for line in response.iter_lines():
        if line == "":
            if fields:
                frames.append(fields)
                fields = {}
            continue
        name, _, value = line.partition(":")
        fields[name] = value.removeprefix(" ")
    if fields:
        frames.append(fields)
    return frames


def _history(client: httpx.Client, session_id: str, query: str = "?from=0") -> list[dict[str, str]]:
    with client.stream(
        "GET", f"/sessions/{session_id}/history/events{query}", headers=_headers()
    ) as response:
        assert response.status_code == 200, response.read()
        return _all_frames(response)


def _ended_session(
    tmp_path: Path, fixture: Path, *, server_args: tuple[str, ...] = (), **overrides: object
) -> tuple[str, Path, Path]:
    """起 host、建会话、跑一轮、DELETE 收尾；返回 (sid, workspace, session_dir)。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir(exist_ok=True)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--fixture",
        str(fixture),
        *server_args,
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture, **overrides)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "任务"},
            )
            _wait_until_idle(client, session_id)
            assert client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200
    finally:
        _stop(process)
    return session_id, workspace, session_dir


def test_history_replays_after_restart_without_writing(tmp_path: Path) -> None:
    """重启后逐帧等于日志、末帧 history_complete；两次回放不改日志与状态。"""
    fixture = _mock_fixture(tmp_path)
    session_id, _workspace, session_dir = _ended_session(tmp_path, fixture)
    log = session_dir / f"{session_id}.jsonl"
    records = _records(log)
    before_sha = _sha256(log)
    before_mtime = log.stat().st_mtime_ns

    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--fixture", str(fixture)
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            before_state = _session_state(client, session_id)
            frames = _history(client, session_id)
            durable, tail = frames[:-1], frames[-1]

            assert tail["event"] == "stream/end"
            assert "id" not in tail
            assert json.loads(tail["data"]) == {"reason": "history_complete"}
            assert len(durable) == len(records)
            for frame, record in zip(durable, records, strict=True):
                assert frame["id"] == str(record["seq"])
                assert frame["event"] == record["type"]
                assert json.loads(frame["data"]) == record
            # 只读回放不带 snapshot / ephemeral 帧。
            assert all(frame["event"] not in {"snapshot", "model/delta"} for frame in frames)

            _history(client, session_id)
            after_state = _session_state(client, session_id)
    finally:
        _stop(process)

    assert _sha256(log) == before_sha
    assert log.stat().st_mtime_ns == before_mtime
    assert after_state["status"] == before_state["status"] == "ended"
    assert after_state["last_seq"] == before_state["last_seq"]


def test_a_quote_survives_resume_and_replays_unchanged(tmp_path: Path) -> None:
    """Q6：引用快照随日志复原——重装配零写盘、历史逐帧原样带 `quote`，不重算。"""
    fixture = tmp_path / "two.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}] * 2, ensure_ascii=False),
        encoding="utf-8",
    )
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    args = ("--session-dir", str(session_dir), "--fixture", str(fixture))
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, *args)
    try:
        _wait_for_health(port)
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
            )
            _wait_until_idle(client, session_id)
            log = session_dir / f"{session_id}.jsonl"
            target = next(record for record in _records(log) if record["type"] == "model/response")
            assert (
                client.post(
                    f"/sessions/{session_id}/messages",
                    headers=_headers(),
                    json={"content": "引用", "quote_seq": target["seq"]},
                ).status_code
                == 202
            )
            _wait_until_idle(client, session_id)
            assert client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200
    finally:
        _stop(process)

    records = _records(log)
    pinned = [record for record in records if record["type"] == "user/message"][-1]["payload"]
    assert pinned["quote"]["seq"] == target["seq"]
    before_sha = _sha256(log)

    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, *args)
    try:
        _wait_for_health(port)
        with _client(port) as client:
            assert (
                client.post(f"/sessions/{session_id}/resume", headers=_headers()).status_code == 200
            )
            # 重装配不重算快照：日志逐字节不变。
            assert _sha256(log) == before_sha
            frames = _history(client, session_id)[:-1]
    finally:
        _stop(process)

    replayed = [json.loads(frame["data"]) for frame in frames]
    assert replayed == records
    assert [record for record in replayed if record["type"] == "user/message"][-1]["payload"][
        "quote"
    ] == pinned["quote"]


def test_history_cursor_and_error_envelope(tmp_path: Path) -> None:
    """Last-Event-ID 续读、坏游标 400、未知 id 404、无 token 401。"""
    fixture = _mock_fixture(tmp_path)
    session_id, _workspace, session_dir = _ended_session(tmp_path, fixture)

    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--fixture", str(fixture)
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            frames = _history(client, session_id, "?from=3")
            assert frames[0]["id"] == "3"

            with client.stream(
                "GET",
                f"/sessions/{session_id}/history/events",
                headers={**_headers(), "Last-Event-ID": "2"},
            ) as response:
                frames = _all_frames(response)
            assert frames[0]["id"] == "3"

            for query in ("?from=-1", "?from=abc"):
                bad = client.get(
                    f"/sessions/{session_id}/history/events{query}", headers=_headers()
                )
                assert bad.status_code == 400
                assert bad.json()["error"]["code"] == "INVALID_ARGUMENT"

            missing = client.get(f"/sessions/{'0' * 32}/history/events", headers=_headers())
            assert missing.status_code == 404
            assert missing.json()["error"]["code"] == "SESSION_NOT_FOUND"

            anonymous = client.get(f"/sessions/{session_id}/history/events")
            assert anonymous.status_code == 401
            assert anonymous.json()["error"]["code"] == "UNAUTHORIZED"
    finally:
        _stop(process)


def test_history_reports_unreadable_log(tmp_path: Path) -> None:
    """日志读不动时先发 stream/end(error, LOG_UNREADABLE) 再关。"""
    fixture = _mock_fixture(tmp_path)
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--fixture", str(fixture)
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
            )
            _wait_until_idle(client, session_id)
            log = session_dir / f"{session_id}.jsonl"
            with log.open("a", encoding="utf-8") as handle:
                handle.write("{坏行\n")
            frames = _history(client, session_id)
    finally:
        _stop(process)

    assert frames[-1]["event"] == "stream/end"
    assert json.loads(frames[-1]["data"]) == {"reason": "error", "code": "LOG_UNREADABLE"}


def test_history_ignores_path_parameters(tmp_path: Path) -> None:
    """`?path=` / `?log=` / 请求体路径都不产生按路径读文件的行为。"""
    fixture = _mock_fixture(tmp_path)
    session_id, _workspace, session_dir = _ended_session(tmp_path, fixture)
    log = session_dir / f"{session_id}.jsonl"
    records = _records(log)

    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--fixture", str(fixture)
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            for query in ("?from=0&path=/etc/passwd", "?from=0&log=/etc/passwd"):
                frames = _history(client, session_id, query)
                assert len(frames) - 1 == len(records)
                assert all("root:" not in frame.get("data", "") for frame in frames)
            body = client.request(
                "GET",
                f"/sessions/{session_id}/history/events?from=0",
                headers=_headers(),
                json={"path": "/etc/passwd"},
            )
            assert "root:" not in body.text
    finally:
        _stop(process)


def _fence_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "fence.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "越界写",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "name": "write",
                            "arguments": {"file_path": "../escaped.txt", "content": "x"},
                        }
                    ],
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def test_resume_same_process_keeps_the_live_stream_open(tmp_path: Path) -> None:
    """同进程 close → resume 后活流不得立刻 session_ended（S4 续聊的宿主前提）。"""
    fixture = _mock_fixture(tmp_path)
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir(exist_ok=True)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--fixture",
        str(fixture),
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第一轮"},
            )
            _wait_until_idle(client, session_id)
            assert client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200
            resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 200, resumed.text

            frames: list[str] = []
            try:
                with client.stream(
                    "GET",
                    f"/sessions/{session_id}/events?from=0",
                    headers=_headers(),
                    timeout=2.0,
                ) as response:
                    assert response.status_code == 200
                    for line in response.iter_lines():
                        frames.append(line)
            except httpx.ReadTimeout:
                # 流保持打开、没有帧可读：这正是续聊后期望的状态。
                pass

            assert not any(line == "event: stream/end" for line in frames), frames[-5:]
    finally:
        _stop(process)


def test_resume_after_restart_continues_log_and_keeps_the_fence(tmp_path: Path) -> None:
    """重启后 resume 重装配：零写盘、seq 续号、围栏根仍是日志里的工作区。"""
    fixture = _fence_fixture(tmp_path)
    session_id, workspace, session_dir = _ended_session(
        tmp_path, fixture, server_args=("--allow-auto-approval",), approval="auto"
    )
    log = session_dir / f"{session_id}.jsonl"
    last_seq = _records(log)[-1]["seq"]
    before_sha = _sha256(log)
    before_mtime = log.stat().st_mtime_ns

    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--fixture",
        str(fixture),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            indexed = _session_state(client, session_id)
            assert indexed["status"] == "ended"

            resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 200, resumed.text
            assert resumed.json()["status"] == "idle"
            assert resumed.json()["workspace"] == str(workspace.resolve())

            # 重装配本身零写盘。
            assert _sha256(log) == before_sha
            assert log.stat().st_mtime_ns == before_mtime

            accepted = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "再来一句"},
            )
            assert accepted.status_code == 202
            _wait_until_idle(client, session_id)
            state = _session_state(client, session_id)
    finally:
        _stop(process)

    records = _records(log)
    starts = [record for record in records if record["type"] == "session/start"]
    new_records = [record for record in records if record["seq"] > last_seq]
    turns = [record for record in records if record["type"] == "turn/end"]
    assert len(starts) == 1
    assert new_records[0]["seq"] == last_seq + 1
    assert turns[-1]["payload"]["stop_reason"] == "FENCE_DENIED"
    assert not (tmp_path / "escaped.txt").exists()
    assert state["workspace"] == str(workspace.resolve())


def test_resume_of_a_hard_killed_log_is_not_found(tmp_path: Path) -> None:
    """无 session/end 的日志不进索引，Host 的 resume 路径 404。"""
    fixture = _mock_fixture(tmp_path)
    session_id, _workspace, session_dir = _ended_session(tmp_path, fixture)
    log = session_dir / f"{session_id}.jsonl"
    lines = log.read_text(encoding="utf-8").splitlines()
    log.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")

    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--fixture", str(fixture)
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 404
            assert resumed.json()["error"]["code"] == "SESSION_NOT_FOUND"
            history = client.get(f"/sessions/{session_id}/history/events", headers=_headers())
            assert history.status_code == 404
    finally:
        _stop(process)


def test_a_resumed_tail_without_session_end_is_not_indexed(tmp_path: Path) -> None:
    """resume 续写后又被硬杀：日志里留旧 session/end 但尾部未闭合，仍不进索引。"""
    fixture = _mock_fixture(tmp_path)
    session_id, _workspace, session_dir = _ended_session(tmp_path, fixture)
    log = session_dir / f"{session_id}.jsonl"
    records = _records(log)
    tail = dict(next(record for record in records if record["type"] == "turn/start"))
    tail["seq"] = records[-1]["seq"] + 1
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(tail, ensure_ascii=False) + "\n")

    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--fixture", str(fixture)
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 404
            assert resumed.json()["error"]["code"] == "SESSION_NOT_FOUND"
            history = client.get(f"/sessions/{session_id}/history/events", headers=_headers())
            assert history.status_code == 404
    finally:
        _stop(process)


def test_resume_with_a_missing_workspace_is_409(tmp_path: Path) -> None:
    """loopback 重装配时工作区目录不存在：409 WORKSPACE_MISSING、不登记句柄、零写入。"""
    fixture = _mock_fixture(tmp_path)
    session_id, workspace, session_dir = _ended_session(tmp_path, fixture)
    log = session_dir / f"{session_id}.jsonl"
    before_sha = _sha256(log)
    shutil.rmtree(workspace)

    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--fixture", str(fixture)
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 409
            assert resumed.json()["error"]["code"] == "WORKSPACE_MISSING"
            state = _session_state(client, session_id)
    finally:
        _stop(process)

    assert state["status"] == "ended"
    assert _sha256(log) == before_sha


@pytest.mark.skipif(not WRITE_DENY_AVAILABLE, reason="远程门槛需要一个可用的 OS 写拒绝后端")
def test_remote_fixed_root_conflict_is_400(tmp_path: Path) -> None:
    """远程可达模式重装配不静默改根：日志工作区与启动固定根不同是 400。"""
    fixture = _mock_fixture(tmp_path)
    session_id, _workspace, session_dir = _ended_session(tmp_path, fixture)
    root = tmp_path / "fixed-root"
    root.mkdir()

    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--fixture",
        str(fixture),
        "--trusted-host",
        "app.example",
        "--os-write-deny",
        "--workspace",
        str(root),
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            headers = {**_headers(), "Host": "app.example"}
            resumed = client.post(f"/sessions/{session_id}/resume", headers=headers)
            assert resumed.status_code == 400
            assert resumed.json()["error"]["code"] == "INVALID_ARGUMENT"
            indexed = client.get(f"/sessions/{session_id}", headers=headers)
            assert indexed.json()["workspace"] != str(root)
    finally:
        _stop(process)


def _slow_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "slow.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "bash", "arguments": {"command": "sleep 2"}}
                    ],
                },
                {"content": "完了", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def test_history_of_a_live_session_is_bounded(tmp_path: Path) -> None:
    """活会话只读回放：送请求时刻已落盘记录后终止，不接管、不推后续追加。"""
    fixture = _slow_fixture(tmp_path)
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--fixture",
        str(fixture),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with _client(port) as client:
            session_id = _create_session(client, workspace, fixture, approval="auto")
            client.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "跑"}
            )
            log = session_dir / f"{session_id}.jsonl"
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if '"tool/call"' in log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.05)
            else:
                pytest.fail("日志里没有等到 tool/call")
            assert _session_state(client, session_id)["status"] == "running"

            frames = _history(client, session_id)
            assert frames[-1]["event"] == "stream/end"
            assert json.loads(frames[-1]["data"]) == {"reason": "history_complete"}
            assert all(frame["event"] != "snapshot" for frame in frames)

            _wait_until_idle(client, session_id)
            final_seqs = {record["seq"] for record in _records(log)}
            assert all(int(frame["id"]) in final_seqs for frame in frames[:-1])
    finally:
        _stop(process)
