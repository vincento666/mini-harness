"""seam ⑥：`GET /sessions/{id}/files`（B2 工作区文件列举）。

判据钉外部可观察值：路径是工作区相对的 posix 串、只回 `path` / `type` / `size`（不含内容）、
坏前缀 400、越界与软链逃逸 403、默认 100 与上限 200 的 `truncated`。
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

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

MISSING_ID = "0" * 32


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("files")
    fixture = _mock_fixture(root)
    port = _free_port()
    process = _start_host(
        root, port, HOST_TOKEN, "--session-dir", str(root / "sessions"), "--fixture", str(fixture)
    )
    _wait_for_health(port)
    yield SimpleNamespace(root=root, port=port, fixture=fixture)
    _stop(process)


@pytest.fixture
def client(host: SimpleNamespace) -> httpx.Client:
    with httpx.Client(
        trust_env=False, base_url=f"http://127.0.0.1:{host.port}", timeout=10.0
    ) as opened:
        yield opened


@pytest.fixture(autouse=True)
def _close_after_each(client: httpx.Client) -> object:
    """每个用例收尾关掉自己开的活会话：同一 host 的活跃会话上限是 4。"""
    yield None
    for item in client.get("/sessions", headers=_headers()).json()["sessions"]:
        if item["status"] != "ended":
            client.delete(f"/sessions/{item['session_id']}", headers=_headers())


def _workspace(root: Path, name: str) -> Path:
    workspace = root / name
    (workspace / "notes").mkdir(parents=True, exist_ok=True)
    (workspace / "a.txt").write_text("abc", encoding="utf-8")
    (workspace / "notes" / "plan.md").write_text("hello", encoding="utf-8")
    return workspace


def _listing(client: httpx.Client, session_id: str, query: str = "") -> httpx.Response:
    return client.get(f"/sessions/{session_id}/files{query}", headers=_headers())


def test_listing_is_workspace_relative_without_content(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    workspace = _workspace(host.root, "ws-a")
    session_id = _create_session(client, workspace, host.fixture)

    response = _listing(client, session_id)
    assert response.status_code == 200, response.text
    body = response.json()
    assert list(body) == ["files", "truncated"]
    assert body["truncated"] is False

    by_path = {entry["path"]: entry for entry in body["files"]}
    assert set(by_path) == {"a.txt", "notes", "notes/plan.md"}
    assert by_path["a.txt"] == {"path": "a.txt", "type": "file", "size": 3}
    assert by_path["notes"] == {"path": "notes", "type": "dir", "size": 0}
    assert by_path["notes/plan.md"]["type"] == "file"
    assert by_path["notes/plan.md"]["size"] == len("hello")
    # 列举不含内容：回包里没有正文、也没有日志路径。
    text = response.text
    assert "hello" not in text
    assert str(workspace) not in text


def test_prefix_filters_by_path_prefix(client: httpx.Client, host: SimpleNamespace) -> None:
    workspace = _workspace(host.root, "ws-b")
    (workspace / "abc.txt").write_text("x", encoding="utf-8")
    session_id = _create_session(client, workspace, host.fixture)

    scoped = _listing(client, session_id, "?prefix=notes")
    assert scoped.status_code == 200, scoped.text
    paths = [entry["path"] for entry in scoped.json()["files"]]
    assert paths and all(path.startswith("notes") for path in paths)
    assert "abc.txt" not in paths

    partial = _listing(client, session_id, "?prefix=notes/p")
    assert [entry["path"] for entry in partial.json()["files"]] == ["notes/plan.md"]


@pytest.mark.parametrize("prefix", ["../../etc/passwd", "/etc/passwd", "notes//plan.md", "notes/"])
def test_bad_prefixes_are_400(client: httpx.Client, host: SimpleNamespace, prefix: str) -> None:
    workspace = _workspace(host.root, "ws-bad")
    session_id = _create_session(client, workspace, host.fixture)

    response = _listing(client, session_id, f"?prefix={prefix}")
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"


def test_a_symlink_that_escapes_the_workspace_is_403(
    client: httpx.Client, host: SimpleNamespace, tmp_path: Path
) -> None:
    workspace = _workspace(host.root, "ws-link")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    try:
        os.symlink(outside, workspace / "escape")
    except (OSError, NotImplementedError):  # pragma: no cover - Windows 无权限时跳过
        pytest.skip("本机不支持建符号链接")

    session_id = _create_session(client, workspace, host.fixture)

    escaped = _listing(client, session_id, "?prefix=escape")
    assert escaped.status_code == 403, escaped.text
    assert escaped.json()["error"]["code"] == "FORBIDDEN"

    # 整棵树的列举也不列出逃逸链与链后面的内容。
    everything = _listing(client, session_id)
    assert everything.status_code == 200, everything.text
    paths = [entry["path"] for entry in everything.json()["files"]]
    assert not any(path == "escape" or path.startswith("escape/") for path in paths)
    assert "secret" not in everything.text


def test_default_limit_is_100_and_200_is_the_cap(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    workspace = host.root / "ws-many"
    workspace.mkdir()
    for index in range(201):
        (workspace / f"f{index:03d}.txt").write_text("x", encoding="utf-8")
    session_id = _create_session(client, workspace, host.fixture)

    default = _listing(client, session_id)
    assert default.status_code == 200, default.text
    assert len(default.json()["files"]) == 100
    assert default.json()["truncated"] is True

    capped = _listing(client, session_id, "?limit=500")
    assert capped.status_code == 200, capped.text
    assert len(capped.json()["files"]) == 200
    assert capped.json()["truncated"] is True


def test_exactly_the_limit_is_not_truncated(client: httpx.Client, host: SimpleNamespace) -> None:
    workspace = host.root / "ws-exact"
    workspace.mkdir()
    for index in range(3):
        (workspace / f"f{index}.txt").write_text("x", encoding="utf-8")
    session_id = _create_session(client, workspace, host.fixture)

    body = _listing(client, session_id, "?limit=3").json()
    assert len(body["files"]) == 3
    assert body["truncated"] is False


@pytest.mark.parametrize("limit", ["0", "-1", "abc", "1.5"])
def test_bad_limits_are_400(client: httpx.Client, host: SimpleNamespace, limit: str) -> None:
    workspace = _workspace(host.root, "ws-limit")
    session_id = _create_session(client, workspace, host.fixture)
    response = _listing(client, session_id, f"?limit={limit}")
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"


def test_unknown_and_ended_sessions_are_404(client: httpx.Client, host: SimpleNamespace) -> None:
    unknown = _listing(client, MISSING_ID)
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "SESSION_NOT_FOUND"

    workspace = _workspace(host.root, "ws-ended")
    session_id = _create_session(client, workspace, host.fixture)
    assert client.delete(f"/sessions/{session_id}", headers=_headers()).status_code == 200
    after = _listing(client, session_id)
    assert after.status_code == 404
    assert after.json()["error"]["code"] == "SESSION_NOT_FOUND"


def test_only_get_is_registered(client: httpx.Client, host: SimpleNamespace) -> None:
    workspace = _workspace(host.root, "ws-method")
    session_id = _create_session(client, workspace, host.fixture)
    response = client.post(f"/sessions/{session_id}/files", headers=_headers(), json={})
    assert response.status_code == 405
    assert "GET" in response.headers.get("Allow", "")
