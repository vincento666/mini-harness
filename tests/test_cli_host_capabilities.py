"""seam ⑥：`/health` 的 capabilities 快照（A⑤）。

壳不建会话就要知道宿主的权限开关与上限；这里判它等于启动 flags、只含布尔/整数、
不泄漏密钥与工作区路径，并且 `approval_timeout_seconds` 能如实表达 0。
"""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from mini_harness.cli.host import _capabilities
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import HostState
from test_cli_host import HOST_TOKEN, _free_port, _start_host, _stop, _wait_for_health

DEFAULT_CAPABILITIES = {
    "allow_danger_full_access": False,
    "allow_auto_approval": False,
    "max_sessions": 4,
    "queue_depth": 1,
    "approval_timeout_seconds": 300,
    # 定时任务支持：上限条数；壳以此决定是否显示定时任务入口。
    "schedules": 20,
}


def _health(port: int) -> tuple[dict[str, object], str]:
    with httpx.Client(trust_env=False, timeout=10.0) as client:
        response = client.get(f"http://127.0.0.1:{port}/health")
        assert response.status_code == 200
        return response.json(), response.text


def test_health_reports_default_capabilities(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port)
    try:
        response = _wait_for_health(port)
        body = response.json()
    finally:
        _stop(process)

    assert body["capabilities"] == DEFAULT_CAPABILITIES
    timeout = body["capabilities"]["approval_timeout_seconds"]
    assert type(timeout) is int and timeout == 300
    # 兼容面：旧字段名/值/顺序不变，capabilities 追加在最后。
    assert list(body) == ["protocol", "sessions", "features", "capabilities"]
    assert body["protocol"] == 1
    assert body["features"] == ["delta", "chunks", "quote"]
    assert type(body["sessions"]) is int


@pytest.mark.parametrize(
    ("extra", "auto", "danger"),
    [
        (("--allow-auto-approval",), True, False),
        (("--allow-danger-full-access",), False, True),
    ],
)
def test_capabilities_follow_the_startup_flags(
    tmp_path: Path, extra: tuple[str, ...], auto: bool, danger: bool
) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, *extra)
    try:
        response = _wait_for_health(port)
        capabilities = response.json()["capabilities"]
    finally:
        _stop(process)

    assert capabilities["allow_auto_approval"] is auto
    assert capabilities["allow_danger_full_access"] is danger
    assert capabilities["max_sessions"] == 4
    assert capabilities["queue_depth"] == 1
    assert capabilities["approval_timeout_seconds"] == 300


def test_capabilities_leak_nothing_and_hold_only_bools_and_ints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    canary = "known-canary-secret-value-001"
    monkeypatch.setenv("MINIHNS_TEST_SECRET", canary)

    port = _free_port()
    process = _start_host(tmp_path, port)
    try:
        _wait_for_health(port)
        body, text = _health(port)
    finally:
        _stop(process)

    capabilities = body["capabilities"]
    assert set(capabilities) == set(DEFAULT_CAPABILITIES)
    assert all(isinstance(value, (bool, int)) for value in capabilities.values())
    assert all(not isinstance(value, str) for value in capabilities.values())
    assert canary not in text
    assert HOST_TOKEN not in text
    assert str(tmp_path) not in text


def test_capabilities_are_a_stable_snapshot_until_restart(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port)
    try:
        _wait_for_health(port)
        first = _health(port)[0]["capabilities"]
        second = _health(port)[0]["capabilities"]
        third = _health(port)[0]["capabilities"]
    finally:
        _stop(process)
    assert first == second == third == DEFAULT_CAPABILITIES

    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--allow-auto-approval")
    try:
        _wait_for_health(port)
        restarted = _health(port)[0]["capabilities"]
    finally:
        _stop(process)
    assert restarted["allow_auto_approval"] is True
    assert restarted["approval_timeout_seconds"] == 300


def test_capabilities_report_zero_timeout_as_infinite(tmp_path: Path) -> None:
    state = HostState(
        defaults=AssemblyRequest(session_dir=str(tmp_path / "sessions")),
        approval_timeout_seconds=0,
    )
    capabilities = _capabilities(state)
    assert capabilities["approval_timeout_seconds"] == 0
    assert type(capabilities["approval_timeout_seconds"]) is int
