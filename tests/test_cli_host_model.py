"""seam ⑥：会话内模型选择端点（真实 host 子进程）。"""

from __future__ import annotations

import subprocess
from pathlib import Path

import httpx
import pytest

from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _mock_fixture,
    _start_host,
    _stop,
    _wait_for_health,
)


def _start(tmp_path: Path, *extra: str) -> tuple[httpx.Client, subprocess.Popen[str]]:
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(tmp_path / "sessions"), *extra
    )
    _wait_for_health(port)
    client = httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0)
    return client, process


def test_the_switch_returns_the_resolved_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """成功响应回显解析后的生效值：`api_key_env` 只有变量名，`applies` 是下一轮。"""
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key-not-a-real-secret")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        response = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"provider": "deepseek", "model": "deepseek-chat"},
        )

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["selection"] == {
            "provider": "deepseek",
            "model": "deepseek-chat",
            "base_url": "https://api.deepseek.com",
            "api_key_env": "DEEPSEEK_API_KEY",
            "window": 128000,
            "reserve": 8192,
        }
        assert body["applies"] == "next_turn"
        assert (
            body["cursor"]
            == client.get(f"/sessions/{session_id}", headers=_headers()).json()["last_seq"]
        )
        assert "test-key-not-a-real-secret" not in response.text
    finally:
        client.close()
        _stop(process)


def test_the_route_only_accepts_post(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        response = client.get(f"/sessions/{session_id}/model", headers=_headers())
        assert response.status_code == 405
    finally:
        client.close()
        _stop(process)
