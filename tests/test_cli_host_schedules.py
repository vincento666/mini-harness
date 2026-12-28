"""seam ⑥：`/schedules` 的黑盒判据——CRUD、校验、重启后仍在、能力键。

真实 host 子进程 + 真 HTTP；配置目录用 `MINIHNS_CONFIG_DIR` 隔离（与 providers 同一个根），
所以判据碰不到用户真实的 `schedules.json`。
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from mini_harness.cli.host import HostServer
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import HostState
from test_cli_host import (
    _free_port,
    _headers,
    _start_host,
    _stop,
    _wait_for_health,
)


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[httpx.Client]:
    config = tmp_path / "conf"
    monkeypatch.setenv("MINIHNS_CONFIG_DIR", str(config))
    (tmp_path / "ws").mkdir()
    port = _free_port()
    process = _start_host(tmp_path, port)
    _wait_for_health(port)
    try:
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as opened:
            yield opened
    finally:
        _stop(process)


def _body(tmp_path: Path, **overrides: object) -> dict[str, object]:
    return {
        "name": "每日简报",
        "prompt": "汇总今天的变更",
        "kind": "interval",
        "expression": "15m",
        "timezone": "Asia/Shanghai",
        "workspace": str(tmp_path / "ws"),
        "provider_id": "",
        **overrides,
    }


def test_list_is_empty_at_start(client: httpx.Client) -> None:
    assert client.get("/schedules", headers=_headers()).json() == {"schedules": []}


def test_capabilities_advertise_schedules(client: httpx.Client) -> None:
    capabilities = client.get("/health").json()["capabilities"]
    assert capabilities["schedules"] == 20
    assert client.get("/health").json()["protocol"] == 1


def test_create_list_patch_delete(client: httpx.Client, tmp_path: Path) -> None:
    assert client.get("/schedules", headers=_headers()).json() == {"schedules": []}

    created = client.post("/schedules", headers=_headers(), json=_body(tmp_path))
    assert created.status_code == 201
    task = created.json()
    assert task["id"] != ""
    assert task["enabled"] is True
    assert task["kind"] == "interval" and task["expression"] == "15m"
    assert task["permissions"] == {
        "danger_full_access": False,
        "auto_approval": False,
        "network": False,
    }
    assert task["last_run"] is None
    assert str(task["next_run_at"]).endswith("+00:00")

    listed = client.get("/schedules", headers=_headers()).json()["schedules"]
    assert [item["id"] for item in listed] == [task["id"]]

    patched = client.patch(f"/schedules/{task['id']}", headers=_headers(), json={"enabled": False})
    assert patched.status_code == 200
    assert patched.json()["enabled"] is False
    assert client.get("/schedules", headers=_headers()).json()["schedules"][0]["enabled"] is False

    deleted = client.delete(f"/schedules/{task['id']}", headers=_headers())
    assert deleted.status_code == 200
    assert deleted.json() == {"id": task["id"]}
    assert client.get("/schedules", headers=_headers()).json() == {"schedules": []}
    missing = client.delete(f"/schedules/{task['id']}", headers=_headers())
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "SCHEDULE_NOT_FOUND"


def test_validation_happens_before_writing(client: httpx.Client, tmp_path: Path) -> None:
    for overrides in (
        {"expression": "bad"},
        {"timezone": "Mars/Olympus"},
        {"workspace": "/definitely/not/here"},
        {"cwd": "/tmp"},
    ):
        rejected = client.post("/schedules", headers=_headers(), json=_body(tmp_path, **overrides))
        assert rejected.status_code == 400
        assert rejected.json()["error"]["code"] == "INVALID_ARGUMENT"
    assert client.get("/schedules", headers=_headers()).json() == {"schedules": []}


def test_danger_permission_needs_host_flag(client: httpx.Client, tmp_path: Path) -> None:
    rejected = client.post(
        "/schedules",
        headers=_headers(),
        json=_body(tmp_path, permissions={"danger_full_access": True}),
    )
    assert rejected.status_code == 400
    assert "--allow-danger-full-access" in rejected.json()["error"]["detail"]


def test_tasks_survive_a_restart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MINIHNS_CONFIG_DIR", str(tmp_path / "conf"))
    (tmp_path / "ws").mkdir()
    first_port = _free_port()
    process = _start_host(tmp_path, first_port)
    try:
        _wait_for_health(first_port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{first_port}", timeout=10.0
        ) as client:
            created = client.post("/schedules", headers=_headers(), json=_body(tmp_path))
            assert created.status_code == 201
            task_id = created.json()["id"]
    finally:
        _stop(process)

    second_port = _free_port()
    process = _start_host(tmp_path, second_port)
    try:
        _wait_for_health(second_port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{second_port}", timeout=10.0
        ) as client:
            listed = client.get("/schedules", headers=_headers()).json()["schedules"]
            assert [item["id"] for item in listed] == [task_id]
            assert listed[0]["enabled"] is True
    finally:
        _stop(process)
    assert (tmp_path / "conf" / "schedules.json").exists()


def test_task_limit(client: httpx.Client, tmp_path: Path) -> None:
    for index in range(20):
        created = client.post(
            "/schedules", headers=_headers(), json=_body(tmp_path, name=f"任务 {index}")
        )
        assert created.status_code == 201
    rejected = client.post("/schedules", headers=_headers(), json=_body(tmp_path))
    assert rejected.status_code == 400
    assert "上限" in rejected.json()["error"]["detail"]


def test_patch_validates_before_writing(client: httpx.Client, tmp_path: Path) -> None:
    created = client.post("/schedules", headers=_headers(), json=_body(tmp_path))
    assert created.status_code == 201
    task_id = created.json()["id"]
    rejected = client.patch(f"/schedules/{task_id}", headers=_headers(), json={"expression": "bad"})
    assert rejected.status_code == 400
    listed = client.get("/schedules", headers=_headers()).json()["schedules"][0]
    assert listed["expression"] == "15m"


def test_patch_unknown_field(client: httpx.Client, tmp_path: Path) -> None:
    created = client.post("/schedules", headers=_headers(), json=_body(tmp_path))
    assert created.status_code == 201
    task_id = created.json()["id"]
    rejected = client.patch(f"/schedules/{task_id}", headers=_headers(), json={"cwd": "/tmp"})
    assert rejected.status_code == 400
    assert "cwd" in rejected.json()["error"]["detail"]


def test_create_with_enabled_false(client: httpx.Client, tmp_path: Path) -> None:
    created = client.post("/schedules", headers=_headers(), json=_body(tmp_path, enabled=False))
    assert created.status_code == 201
    assert created.json()["enabled"] is False


def test_provider_from_task_def(client: httpx.Client, tmp_path: Path) -> None:
    config = tmp_path / "conf"
    config.mkdir(exist_ok=True)
    (config / "providers.json").write_text(
        json.dumps(
            {
                "version": 1,
                "default_id": "p1",
                "providers": [
                    {
                        "id": "p1",
                        "mode": "custom",
                        "preset": "",
                        "provider": "mock",
                        "base_url": "http://127.0.0.1:9/v1",
                        "model": "m1",
                        "proxy": "",
                        "token": "tk",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    created = client.post("/schedules", headers=_headers(), json=_body(tmp_path, provider_id="p1"))
    assert created.status_code == 201
    assert created.json()["provider_id"] == "p1"


def _server_without_scheduler() -> HostServer:
    """没装配调度器的宿主：端点必须明确回 503，而不是假装支持。"""
    return HostServer(
        host="127.0.0.1",
        port=0,
        tokens=("t" * 40,),
        state=HostState(defaults=AssemblyRequest(provider="mock")),
    )


class TestSchedulerMissing:
    async def test_list_reports_503(self) -> None:
        response = await _server_without_scheduler()._list_schedules(None)  # type: ignore[arg-type]
        assert response.status == 503
        assert json.loads(response.body)["error"]["code"] == "SCHEDULES_UNAVAILABLE"

    async def test_mutating_endpoints_report_503(self) -> None:
        server = _server_without_scheduler()
        handlers = (
            server._create_schedule,
            server._patch_schedule,
            server._delete_schedule,
        )
        for handler in handlers:
            response = await handler(None)  # type: ignore[arg-type]
            assert response.status == 503
            assert json.loads(response.body)["error"]["code"] == "SCHEDULES_UNAVAILABLE"
