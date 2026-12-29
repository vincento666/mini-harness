"""seam ⑥：宿主协议 v1 冻结面的黑盒判据。

清单在这里**硬编码**，不从实现路由或规格派生：实现删端点/改方法会红；规格侧漏项由 UAT
的三方对读兜底。本 change 零运行时改动，判据对既有行为直接绿；红证由变异测试提供。
"""

from __future__ import annotations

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
    _wait_until_idle,
)

MISSING_ID = "0" * 32

# (方法, 路径, 期望状态, 期望 error.code 或 None)
FROZEN_ROUTES: tuple[tuple[str, str, int, str | None], ...] = (
    ("GET", "/health", 200, None),
    ("GET", "/sessions", 200, None),
    ("GET", f"/sessions/{MISSING_ID}", 404, "SESSION_NOT_FOUND"),
    ("DELETE", f"/sessions/{MISSING_ID}", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/messages", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/attachments", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/model", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/permission", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/commands", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/cancel", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/resume", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/approvals/x", 404, "SESSION_NOT_FOUND"),
    ("POST", f"/sessions/{MISSING_ID}/questions/x", 404, "SESSION_NOT_FOUND"),
    ("GET", f"/sessions/{MISSING_ID}/projections/todos", 404, "SESSION_NOT_FOUND"),
    ("GET", f"/sessions/{MISSING_ID}/events", 404, "SESSION_NOT_FOUND"),
    ("GET", f"/sessions/{MISSING_ID}/history/events", 404, "SESSION_NOT_FOUND"),
    ("GET", f"/sessions/{MISSING_ID}/artifacts/x", 404, "SESSION_NOT_FOUND"),
    ("GET", f"/sessions/{MISSING_ID}/artifacts", 404, "ARTIFACT_NOT_FOUND"),
    ("GET", f"/sessions/{MISSING_ID}/artifacts/", 404, "ARTIFACT_NOT_FOUND"),
    ("GET", "/commands", 200, None),
    ("GET", "/models/efforts", 200, None),
    ("GET", "/schedules", 200, None),
    ("POST", "/schedules", 400, "INVALID_ARGUMENT"),
    ("PATCH", f"/schedules/{MISSING_ID}", 404, "SCHEDULE_NOT_FOUND"),
    ("DELETE", f"/schedules/{MISSING_ID}", 404, "SCHEDULE_NOT_FOUND"),
)


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("protocol")
    (root / "ws").mkdir()
    fixture = _mock_fixture(root)
    port = _free_port()
    process = _start_host(
        root,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(root / "sessions"),
        "--fixture",
        str(fixture),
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


def _assert_json_error(response: httpx.Response, code: str) -> None:
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["error"]["code"] == code


@pytest.mark.parametrize(("method", "path", "status", "code"), FROZEN_ROUTES)
def test_frozen_route_is_routed(
    client: httpx.Client, method: str, path: str, status: int, code: str | None
) -> None:
    response = client.request(method, path, headers=_headers())
    assert response.status_code == status
    if code is not None:
        _assert_json_error(response, code)
    else:
        assert "application/json" in response.headers["content-type"]


def test_unknown_paths_are_route_missing_not_log_reads(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    session_id = _create_session(client, host.root / "ws", host.fixture)
    client.post(f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"})
    _wait_until_idle(client, session_id)

    for path in ("/protocol", f"/sessions/{session_id}/log"):
        response = client.get(path, headers=_headers())
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("text/plain")
        assert '"error"' not in response.text
        assert "session/start" not in response.text


def test_auth_is_checked_before_routing(client: httpx.Client) -> None:
    for path in ("/sessions", "/protocol", f"/sessions/{MISSING_ID}"):
        response = client.get(path)
        assert response.status_code == 401
        _assert_json_error(response, "UNAUTHORIZED")
    # 附件端点同样先鉴权：不带 Bearer 的 POST 是 401，不泄漏路径是否存在。
    attachment = client.post(
        f"/sessions/{MISSING_ID}/attachments",
        headers={"X-Attachment-Name": "shot.png"},
        content=b"\x89PNG\r\n\x1a\n",
    )
    assert attachment.status_code == 401
    _assert_json_error(attachment, "UNAUTHORIZED")


def test_options_and_head_are_frozen_exceptions(client: httpx.Client) -> None:
    assert client.options("/protocol").status_code == 204
    assert client.head("/health").status_code == 200
    assert client.head("/sessions", headers=_headers()).status_code == 200


def test_create_session_rejects_invalid_body_without_creating(
    client: httpx.Client,
) -> None:
    before = len(client.get("/sessions", headers=_headers()).json()["sessions"])
    rejected = client.post("/sessions", headers=_headers(), json={"workspace": 123})
    assert rejected.status_code == 400
    _assert_json_error(rejected, "INVALID_ARGUMENT")
    after = len(client.get("/sessions", headers=_headers()).json()["sessions"])
    assert after == before


def test_create_session_rejects_session_id_without_creating_log(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    """`session_id` 由宿主生成，不是创建请求的白名单字段：400 且不落日志。"""

    session_dir = host.root / "sessions"
    before = sorted(session_dir.glob("*.jsonl"))
    rejected = client.post(
        "/sessions",
        headers=_headers(),
        json={"session_id": "a" * 32},
    )

    assert rejected.status_code == 400
    _assert_json_error(rejected, "INVALID_ARGUMENT")
    assert "session_id" in rejected.json()["error"]["detail"]
    assert sorted(session_dir.glob("*.jsonl")) == before
    assert client.get("/health").json()["protocol"] == 1


def test_health_shape_is_v1(client: httpx.Client) -> None:
    body = client.get("/health").json()
    assert list(body) == ["protocol", "sessions", "features", "capabilities"]
    assert type(body["protocol"]) is int and body["protocol"] == 1
    # `quote` 是 S3-D 的新特性：`protocol` 仍是 1，能力只加在这一列。
    assert body["features"] == ["delta", "chunks", "quote"]
    assert type(body["sessions"]) is int
    capabilities = body["capabilities"]
    assert set(capabilities) == {
        "allow_danger_full_access",
        "allow_auto_approval",
        "max_sessions",
        "queue_depth",
        "approval_timeout_seconds",
        "schedules",
    }
    assert all(type(value) in (bool, int) for value in capabilities.values())


def test_the_model_route_has_no_get(client: httpx.Client) -> None:
    """当前选择由 durable 记录派生：同一路径 `GET` 是 405，冻结清单里没有它的 GET。"""
    response = client.get(f"/sessions/{MISSING_ID}/model", headers=_headers())
    assert response.status_code == 405
    assert "POST" in response.headers.get("Allow", "")
    assert not any(
        method == "GET" and path.endswith("/model") for method, path, _, _ in FROZEN_ROUTES
    )


def test_the_attachment_route_has_no_download_method(client: httpx.Client) -> None:
    """附件只有 POST：`GET` 与 `HEAD` 是 405，清单里也没有该路径的下载方法。"""
    for method in ("GET", "HEAD"):
        response = client.request(method, f"/sessions/{MISSING_ID}/attachments", headers=_headers())
        assert response.status_code == 405
        assert "POST" in response.headers.get("Allow", "")
        assert not any(
            frozen_method == "GET" and path.endswith("/attachments")
            for frozen_method, path, _, _ in FROZEN_ROUTES
        )


def test_wrong_method_on_a_get_route_is_405(client: httpx.Client) -> None:
    for path in ("/health", "/sessions"):
        for method in ("PUT", "PATCH"):
            response = client.request(method, path, headers=_headers())
            assert response.status_code == 405
            assert "GET" in response.headers.get("Allow", "")
