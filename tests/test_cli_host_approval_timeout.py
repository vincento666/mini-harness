"""seam ⑥：`--approval-timeout` 的 CLI 边界、审批等待与 capabilities 回报。"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from cli_blackbox import _cli, _cli_process
from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _start_host,
    _stop,
    _wait_for_approval,
    _wait_for_health,
    _write_fixture,
)


def _log(session_dir: Path, session_id: str) -> Path:
    return session_dir / f"{session_id}.jsonl"


def _records(log: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def _wait_for_records(
    log: Path, predicate: Callable[[list[dict[str, object]]], bool], timeout: float = 20.0
) -> list[dict[str, object]]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if log.exists():
            records = _records(log)
            if predicate(records):
                return records
        time.sleep(0.05)
    pytest.fail(f"日志没有在 {timeout}s 内出现预期记录")


def _payload(records: list[dict[str, object]], kind: str) -> dict[str, object]:
    record = next(record for record in records if record["type"] == kind)
    payload = record["payload"]
    assert isinstance(payload, dict)
    return payload


def test_host_help_lists_approval_timeout(tmp_path: Path) -> None:
    result = _cli("host", "--help", cwd=tmp_path)

    assert result.returncode == 0
    assert "--approval-timeout" in result.stdout


def test_a_negative_timeout_is_rejected_before_bind(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--approval-timeout", "-1", "--session-dir", str(session_dir)
    )
    _, stderr = process.communicate(timeout=20)

    assert process.returncode == 2
    assert "INVALID_ARGUMENT" in stderr
    assert not session_dir.exists() or not list(session_dir.iterdir())
    with pytest.raises(httpx.HTTPError):
        httpx.get(f"http://127.0.0.1:{port}/health", trust_env=False, timeout=0.5)


def test_a_non_integer_timeout_is_rejected(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    process = _start_host(
        tmp_path,
        _free_port(),
        HOST_TOKEN,
        "--approval-timeout",
        "abc",
        "--session-dir",
        str(session_dir),
    )
    _, stderr = process.communicate(timeout=20)

    assert process.returncode == 2
    assert "approval-timeout" in stderr
    assert not session_dir.exists() or not list(session_dir.iterdir())


@pytest.mark.parametrize(
    "argv",
    [
        ("run", "-p", "x"),
        ("chat",),
        ("serve",),
    ],
)
def test_other_entries_reject_the_flag(tmp_path: Path, argv: tuple[str, ...]) -> None:
    process = _cli_process(*argv, "--approval-timeout", "0", cwd=tmp_path)
    _, stderr = process.communicate(timeout=20)

    assert process.returncode == 2
    assert "unrecognized arguments" in stderr


def test_health_reports_the_configured_timeout(tmp_path: Path) -> None:
    for configured in (120, 0):
        port = _free_port()
        process = _start_host(tmp_path, port, HOST_TOKEN, "--approval-timeout", str(configured))
        try:
            body = _wait_for_health(port).json()
        finally:
            _stop(process)

        capabilities = body["capabilities"]
        assert capabilities["approval_timeout_seconds"] == configured
        assert type(capabilities["approval_timeout_seconds"]) is int
        assert body["protocol"] == 1


def test_a_bounded_timeout_falls_back_to_unavailable(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _write_fixture(tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--approval-timeout", "1", "--session-dir", str(session_dir)
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "写"}
            )
            records = _wait_for_records(
                _log(session_dir, session_id),
                lambda rows: any(row["type"] == "approval/response" for row in rows),
            )
    finally:
        _stop(process)

    response = _payload(records, "approval/response")
    assert response["decision"] == "UNAVAILABLE"
    result = _payload(records, "tool/result")
    assert result["outcome"] == "DENIED_BY_APPROVAL"
    fence = _payload(records, "error/fence")
    assert fence["code"] == "APPROVAL_UNAVAILABLE"
    assert not (workspace / "notes.md").exists()


def test_zero_timeout_waits_for_the_http_answer(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _write_fixture(tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--approval-timeout", "0", "--session-dir", str(session_dir)
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            client.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "写"}
            )
            tool_call_id = _wait_for_approval(_log(session_dir, session_id))
            time.sleep(0.2)
            response = client.post(
                f"/sessions/{session_id}/approvals/{tool_call_id}",
                headers=_headers(),
                json={"decision": "approve"},
            )
            assert response.status_code == 200, response.text
            records = _wait_for_records(
                _log(session_dir, session_id),
                lambda rows: any(row["type"] == "approval/response" for row in rows),
            )
    finally:
        _stop(process)

    assert _payload(records, "approval/response")["decision"] == "APPROVED"
    assert _payload(records, "tool/result")["outcome"] == "OK"
    assert (workspace / "notes.md").exists()
