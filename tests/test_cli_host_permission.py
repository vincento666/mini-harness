"""seam ⑥：会话内权限切换端点（真实 host 子进程）。"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx
import pytest

from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _mock_fixture,
    _slow_fixture,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_for_log,
    _wait_until_idle,
)


def _start(tmp_path: Path, *extra: str) -> tuple[httpx.Client, subprocess.Popen[str]]:
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(tmp_path / "sessions"), *extra
    )
    _wait_for_health(port)
    client = httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0)
    return client, process


def _entries(log: Path) -> list[dict[str, Any]]:
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if log.is_file():
            text = log.read_text(encoding="utf-8")
            if text.strip():
                return [json.loads(line) for line in text.splitlines() if line.strip()]
        time.sleep(0.05)
    raise AssertionError(f"日志没有出现：{log}")


def _turns(log: Path) -> list[dict[str, Any]]:
    return [entry["payload"] for entry in _entries(log) if entry["type"] == "turn/start"]


def _last_seq(client: httpx.Client, session_id: str) -> int:
    return int(client.get(f"/sessions/{session_id}", headers=_headers()).json()["last_seq"])


def _permission(client: httpx.Client, session_id: str, body: object) -> httpx.Response:
    return client.post(f"/sessions/{session_id}/permission", headers=_headers(), json=body)


def _send(client: httpx.Client, session_id: str, content: str = "任务") -> None:
    response = client.post(
        f"/sessions/{session_id}/messages", headers=_headers(), json={"content": content}
    )
    assert response.status_code == 202, response.text
    _wait_until_idle(client, session_id)


def _write_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "permission-write.json"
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


def _outside_write_fixture(tmp_path: Path, target: Path) -> Path:
    fixture = tmp_path / "permission-outside-write.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "写工作区外的文件",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "name": "write",
                            "arguments": {"file_path": str(target), "content": "outside\n"},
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


def test_the_switch_echoes_the_resolved_axes(tmp_path: Path) -> None:
    """成功回显两条轴与`next_turn`，`cursor` 是当前 `last_seq`，切换本身不落记录。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path, "--allow-danger-full-access", "--allow-auto-approval")
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        before = _last_seq(client, session_id)
        response = _permission(
            client, session_id, {"sandbox": "danger-full-access", "approval": "auto"}
        )

        assert response.status_code == 200, response.text
        assert response.json() == {
            "permission": {"sandbox": "danger-full-access", "approval": "auto"},
            "applies": "next_turn",
            "cursor": before,
        }
        assert _last_seq(client, session_id) == before
    finally:
        client.close()
        _stop(process)


def test_network_access_travels_from_the_request_into_session_start(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(
            client, workspace, _mock_fixture(tmp_path), network_access=False
        )
        start = next(
            entry["payload"]
            for entry in _entries(tmp_path / "sessions" / f"{session_id}.jsonl")
            if entry["type"] == "session/start"
        )
        assert start["network_access"] is False
    finally:
        client.close()
        _stop(process)


def test_network_access_must_be_a_boolean(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        response = client.post(
            "/sessions",
            headers=_headers(),
            json={
                "workspace": str(workspace),
                "provider": "mock",
                "fixture": str(_mock_fixture(tmp_path)),
                "network_access": "no",
            },
        )
        assert response.status_code == 400, response.text
        assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
        assert "network_access" in response.json()["error"]["detail"]
    finally:
        client.close()
        _stop(process)


def test_the_permission_route_has_no_get(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        response = client.get(f"/sessions/{session_id}/permission", headers=_headers())
        assert response.status_code == 405
        assert "POST" in response.headers.get("Allow", "")
    finally:
        client.close()
        _stop(process)


@pytest.mark.parametrize(
    "body",
    [
        {"sandbox": "read-only"},
        {"approval": "ask"},
        {"sandbox": "yolo", "approval": "ask"},
        {"sandbox": "read-only", "approval": "always"},
        {"sandbox": "read-only", "approval": "ask", "proxy": "http://127.0.0.1:9"},
        {"sandbox": "read-only", "approval": "ask", "workspace": "/tmp"},
        {"sandbox": 1, "approval": "ask"},
        ["read-only", "ask"],
    ],
)
def test_a_bad_shape_is_invalid_argument(tmp_path: Path, body: object) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        before = _last_seq(client, session_id)
        response = _permission(client, session_id, body)

        assert response.status_code == 400, response.text
        assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
        assert _last_seq(client, session_id) == before
    finally:
        client.close()
        _stop(process)


def test_an_unavailable_axis_is_permission_unavailable(tmp_path: Path) -> None:
    """能力门控在宿主：没开启动开关就是 400 `PERMISSION_UNAVAILABLE`，detail 写明缺哪个。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        for body, flag in (
            ({"sandbox": "danger-full-access", "approval": "ask"}, "--allow-danger-full-access"),
            ({"sandbox": "workspace-write", "approval": "auto"}, "--allow-auto-approval"),
        ):
            response = _permission(client, session_id, body)
            assert response.status_code == 400, response.text
            assert response.json()["error"]["code"] == "PERMISSION_UNAVAILABLE"
            assert flag in response.json()["error"]["detail"]
    finally:
        client.close()
        _stop(process)


def test_a_missing_or_ended_session_is_404(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        body = {"sandbox": "read-only", "approval": "ask"}
        missing = _permission(client, "0" * 32, body)
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "SESSION_NOT_FOUND"

        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        assert client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200
        ended = _permission(client, session_id, body)
        assert ended.status_code == 404
        assert ended.json()["error"]["code"] == "SESSION_NOT_FOUND"
    finally:
        client.close()
        _stop(process)


def test_a_rejected_switch_keeps_the_old_permission(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        rejected = _permission(
            client, session_id, {"sandbox": "danger-full-access", "approval": "ask"}
        )
        assert rejected.status_code == 400
        _send(client, session_id)

        turn = _turns(tmp_path / "sessions" / f"{session_id}.jsonl")[0]
        assert turn["sandbox"] == "workspace-write"
        assert turn["approval"] == "ask"
    finally:
        client.close()
        _stop(process)


def test_the_next_turn_uses_the_new_axes(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        _send(client, session_id)
        switched = _permission(client, session_id, {"sandbox": "read-only", "approval": "ask"})
        assert switched.status_code == 200, switched.text
        before = _last_seq(client, session_id)
        _send(client, session_id, "第二句")

        turns = _turns(tmp_path / "sessions" / f"{session_id}.jsonl")
        assert [(turn["sandbox"], turn["approval"]) for turn in turns] == [
            ("workspace-write", "ask"),
            ("read-only", "ask"),
        ]
        assert _last_seq(client, session_id) > before
    finally:
        client.close()
        _stop(process)


def test_the_switch_can_happen_during_a_running_turn(tmp_path: Path) -> None:
    """运行中切换不打断当前轮：该轮结束后才落地，下一轮才是新值。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    client, process = _start(tmp_path, "--allow-auto-approval")
    try:
        session_id = _create_session(client, workspace, fixture, approval="auto")
        log = tmp_path / "sessions" / f"{session_id}.jsonl"
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一句"}
        )
        _wait_for_log(log, '"tool/call"')

        switched = _permission(client, session_id, {"sandbox": "read-only", "approval": "ask"})
        assert switched.status_code == 200, switched.text
        _wait_until_idle(client, session_id)

        turns = _turns(log)
        assert turns[0]["sandbox"] == "workspace-write"
        assert any(entry["type"] == "turn/end" for entry in _entries(log))

        _send(client, session_id, "第二句")
        assert _turns(log)[-1]["sandbox"] == "read-only"
    finally:
        client.close()
        _stop(process)


def test_two_switches_in_a_row_take_the_last(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        for sandbox in ("read-only", "workspace-write"):
            response = _permission(client, session_id, {"sandbox": sandbox, "approval": "ask"})
            assert response.status_code == 200, response.text
        _send(client, session_id)

        assert _turns(tmp_path / "sessions" / f"{session_id}.jsonl")[0]["sandbox"] == (
            "workspace-write"
        )
    finally:
        client.close()
        _stop(process)


def test_switching_to_read_only_denies_a_write(tmp_path: Path) -> None:
    """围栏真的换了：`read-only` 下 `write` 是 `DENIED_BY_FENCE`，文件没有落地。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, _write_fixture(tmp_path))
        switched = _permission(client, session_id, {"sandbox": "read-only", "approval": "ask"})
        assert switched.status_code == 200, switched.text
        _send(client, session_id)

        entries = _entries(tmp_path / "sessions" / f"{session_id}.jsonl")
        results = [entry["payload"] for entry in entries if entry["type"] == "tool/result"]
        ends = [entry["payload"] for entry in entries if entry["type"] == "turn/end"]
        assert results[-1]["outcome"] == "DENIED_BY_FENCE"
        assert ends[-1]["stop_reason"] == "FENCE_DENIED"
        assert not (workspace / "notes.md").exists()
    finally:
        client.close()
        _stop(process)


def test_switching_to_auto_skips_the_approval(tmp_path: Path) -> None:
    """`auto` 下 `write` 直接 `OK`，日志里没有 `approval/*`。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    client, process = _start(tmp_path, "--allow-auto-approval")
    try:
        session_id = _create_session(client, workspace, _write_fixture(tmp_path))
        switched = _permission(
            client, session_id, {"sandbox": "workspace-write", "approval": "auto"}
        )
        assert switched.status_code == 200, switched.text
        _send(client, session_id)

        entries = _entries(tmp_path / "sessions" / f"{session_id}.jsonl")
        results = [entry["payload"] for entry in entries if entry["type"] == "tool/result"]
        assert results[-1]["outcome"] == "OK"
        assert not any(entry["type"].startswith("approval") for entry in entries)
        assert (workspace / "notes.md").read_text(encoding="utf-8") == "hello\n"
    finally:
        client.close()
        _stop(process)


def test_full_access_writes_outside_the_workspace_without_approval(tmp_path: Path) -> None:
    """两个许可都给了时「完全访问」是真的放行：工作区外写落地、无审批、两轴进轮记录。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside" / "proof.txt"
    outside.parent.mkdir()
    client, process = _start(tmp_path, "--allow-danger-full-access", "--allow-auto-approval")
    try:
        session_id = _create_session(
            client,
            workspace,
            _outside_write_fixture(tmp_path, outside),
            sandbox="danger-full-access",
            approval="auto",
        )
        _send(client, session_id)

        entries = _entries(tmp_path / "sessions" / f"{session_id}.jsonl")
        results = [entry["payload"] for entry in entries if entry["type"] == "tool/result"]
        turns = [entry["payload"] for entry in entries if entry["type"] == "turn/start"]
        assert (turns[-1]["sandbox"], turns[-1]["approval"]) == ("danger-full-access", "auto")
        assert results[-1]["outcome"] == "OK"
        assert outside.read_text(encoding="utf-8") == "outside\n"
        assert not any(entry["type"].startswith("approval") for entry in entries)
    finally:
        client.close()
        _stop(process)


def test_resume_without_the_flag_fails_loud(tmp_path: Path) -> None:
    """最后一条轮记录是危险档而重启宿主没给开关：resume 是 INVALID_ARGUMENT，不静默降档。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    session_id: str
    client, process = _start(tmp_path, "--allow-danger-full-access", "--allow-auto-approval")
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        switched = _permission(
            client, session_id, {"sandbox": "danger-full-access", "approval": "auto"}
        )
        assert switched.status_code == 200, switched.text
        _send(client, session_id)
    finally:
        client.close()
        _stop(process)

    client, process = _start(tmp_path)
    try:
        resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
        assert resumed.status_code == 400, resumed.text
        assert resumed.json()["error"]["code"] == "INVALID_ARGUMENT"
    finally:
        client.close()
        _stop(process)


def test_resume_restores_the_last_turn_permission(tmp_path: Path) -> None:
    """resume 取最后一条带 `approval` 的 `turn/start`，不回落创建快照。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    session_id: str
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, _mock_fixture(tmp_path))
        switched = _permission(client, session_id, {"sandbox": "read-only", "approval": "ask"})
        assert switched.status_code == 200, switched.text
        _send(client, session_id)
    finally:
        client.close()
        _stop(process)

    client, process = _start(tmp_path)
    try:
        resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
        assert resumed.status_code == 200, resumed.text
        _send(client, session_id, "重启后")

        assert _turns(tmp_path / "sessions" / f"{session_id}.jsonl")[-1]["sandbox"] == "read-only"
    finally:
        client.close()
        _stop(process)
