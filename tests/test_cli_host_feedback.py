"""seam ⑥：反馈建单端点（feedback-token）。

判据钉「值」：token 只在宿主进程里活着——响应体、台账、子进程 stdout/stderr 都不含它；
未配置且没带 token 不发起外网请求；PAT 无效映射 422 而不是 401（401 在壳侧是宿主登录失效）；
记住到本机写 0600 并在下一次用上；不记住不改已存文件。
"""

from __future__ import annotations

import json
import os
import stat
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from typing import ClassVar

import httpx
import pytest

from cli_blackbox import _LiveStreams
from test_cli_host import HOST_TOKEN, _free_port, _headers, _start_host, _stop, _wait_for_health

TOKEN = "github_pat_feedback_secret_0123456789"
OTHER_TOKEN = "github_pat_other_secret_9876543210"


class _GithubHandler(BaseHTTPRequestHandler):
    """最小建单端点：`good-token` 成功、`bad-token` 401，其余 201。"""

    seen: ClassVar[list[dict[str, object]]] = []

    def do_POST(self) -> None:
        length = int(self.headers.get("content-length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        authorization = self.headers.get("Authorization", "")
        _GithubHandler.seen.append({"path": self.path, "authorization": authorization, "body": raw})
        if "bad-token" in authorization:
            payload = {"message": "Bad credentials"}
            status = 401
        elif "reject-token" in authorization:
            payload = {"message": "Validation Failed"}
            status = 422
        elif "broken-token" in authorization:
            payload = {"message": "Server Error"}
            status = 500
        elif "garbage-token" in authorization:
            payload = {"unexpected": True}
            status = 201
        else:
            number = 40 + len(_GithubHandler.seen)
            payload = {
                "html_url": f"https://github.com/vincento666/mini-harness/issues/{number}",
                "number": number,
            }
            status = 201
        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, *_args: object) -> None:
        return


@pytest.fixture(scope="module")
def stub_github() -> SimpleNamespace:
    _GithubHandler.seen.clear()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _GithubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield SimpleNamespace(
        base_url=f"http://127.0.0.1:{server.server_address[1]}", seen=_GithubHandler.seen
    )
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory, stub_github: SimpleNamespace) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("feedback")
    (root / "ws").mkdir()
    port = _free_port()
    previous = os.environ.get("MINIHNS_FEEDBACK_API")
    os.environ["MINIHNS_FEEDBACK_API"] = stub_github.base_url
    try:
        process = _start_host(
            root,
            port,
            HOST_TOKEN,
            "--session-dir",
            str(root / "sessions"),
            "--allow-auto-approval",
        )
        _wait_for_health(port)
    finally:
        if previous is None:
            os.environ.pop("MINIHNS_FEEDBACK_API", None)
        else:
            os.environ["MINIHNS_FEEDBACK_API"] = previous
    streams = _LiveStreams(process).start()
    yield SimpleNamespace(
        root=root,
        port=port,
        home=root / ".minihns-home",
        process=process,
        stub=stub_github,
        streams=streams,
    )
    _stop(process)


@pytest.fixture(autouse=True)
def forget_token(host: SimpleNamespace) -> None:
    """每个判据从「本机没有 token」开始，互不继承。"""
    path = host.home / "feedback-token"
    if path.exists():
        path.unlink()


@pytest.fixture
def client(host: SimpleNamespace) -> httpx.Client:
    with httpx.Client(
        trust_env=False, base_url=f"http://127.0.0.1:{host.port}", timeout=10.0
    ) as opened:
        yield opened


def _post(client: httpx.Client, **body: object) -> httpx.Response:
    return client.post("/feedback", headers=_headers(), json=body)


def _ledger(host: SimpleNamespace) -> list[dict[str, object]]:
    path = host.home / "feedback-ledger.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _stub_calls(host: SimpleNamespace) -> list[dict[str, object]]:
    return list(host.stub.seen)


def test_token_required_without_stored(client: httpx.Client, host: SimpleNamespace) -> None:
    before = len(_stub_calls(host))
    response = _post(client, title="标题", body="正文")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "FEEDBACK_TOKEN_REQUIRED"
    # 没 token 不发起外网请求，但台账要留下这次尝试。
    assert len(_stub_calls(host)) == before
    assert _ledger(host)[-1]["status"] == "failed"
    assert _ledger(host)[-1]["code"] == "FEEDBACK_TOKEN_REQUIRED"


def test_create_issue_keeps_token_out_of_everywhere(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    response = _post(client, title="标题", body="正文", token=TOKEN)
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["recorded"] is True
    assert payload["issue_url"].startswith("https://github.com/vincento666/mini-harness/issues/")
    assert payload["issue_number"] >= 41
    # 响应、台账、子进程两条流都没有 token 原文。
    assert TOKEN not in response.text
    ledger_text = (host.home / "feedback-ledger.jsonl").read_text(encoding="utf-8")
    assert TOKEN not in ledger_text
    assert TOKEN not in (
        (host.home / "feedback-token").read_text(encoding="utf-8")
        if (host.home / "feedback-token").exists()
        else ""
    )
    # 桩收到的是这个 token 的 Bearer，且路径是建单路径。
    call = _stub_calls(host)[-1]
    assert call["authorization"] == f"Bearer {TOKEN}"
    assert call["path"] == "/repos/vincento666/mini-harness/issues"
    # 台账先 pending 后 created。
    statuses = [row["status"] for row in _ledger(host)]
    assert statuses[-2:] == ["pending", "created"]
    assert TOKEN not in host.streams.stdout() and TOKEN not in host.streams.stderr()


def test_remember_writes_0600_and_reuses(client: httpx.Client, host: SimpleNamespace) -> None:
    response = _post(client, body="正文", token=TOKEN, remember=True)
    assert response.status_code == 201, response.text
    path = host.home / "feedback-token"
    assert path.exists()
    assert path.read_text(encoding="utf-8").strip() == TOKEN
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(host.home.stat().st_mode) == 0o700

    config = client.get("/feedback/config", headers=_headers())
    assert config.status_code == 200
    assert config.json() == {"configured": True}
    assert TOKEN not in config.text

    # 不带 token 的第二次提交沿用文件里那份。
    again = _post(client, body="第二次")
    assert again.status_code == 201, again.text
    assert _stub_calls(host)[-1]["authorization"] == f"Bearer {TOKEN}"


def test_remember_false_keeps_stored_token(client: httpx.Client, host: SimpleNamespace) -> None:
    (host.home / "feedback-token").write_text(TOKEN, encoding="utf-8")
    response = _post(client, body="正文", token=OTHER_TOKEN, remember=False)
    assert response.status_code == 201, response.text
    assert (host.home / "feedback-token").read_text(encoding="utf-8").strip() == TOKEN
    assert _stub_calls(host)[-1]["authorization"] == f"Bearer {OTHER_TOKEN}"


def test_bad_pat_maps_to_422_not_401(client: httpx.Client, host: SimpleNamespace) -> None:
    response = _post(client, body="正文", token="bad-token")
    # 401 在壳侧是「宿主登录失效」，这里必须是 422，否则会把人踢回令牌弹窗。
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "FEEDBACK_TOKEN_INVALID"
    assert "bad-token" not in response.text
    assert _ledger(host)[-1]["status"] == "failed"
    assert _ledger(host)[-1]["code"] == "FEEDBACK_TOKEN_INVALID"


def test_invalid_body_rejected(client: httpx.Client, host: SimpleNamespace) -> None:
    assert _post(client, body="   ").json()["error"]["code"] == "INVALID_ARGUMENT"
    assert _post(client, body="x" * 8001).status_code == 400
    assert _post(client, body="正常", token=TOKEN, unexpected=1).status_code == 400
    assert _post(client, body="正常", token=TOKEN, remember="yes").status_code == 400
    assert _post(client, body="正常", title="x" * 121, token=TOKEN).status_code == 400
    assert client.post("/feedback", headers=_headers(), content=b"[]").status_code == 400


@pytest.mark.parametrize(
    ("token", "status", "code"),
    [
        ("reject-token", 502, "FEEDBACK_REJECTED"),
        ("broken-token", 502, "FEEDBACK_FAILED"),
        ("garbage-token", 502, "FEEDBACK_FAILED"),
    ],
)
def test_github_failures_are_classified(
    client: httpx.Client, host: SimpleNamespace, token: str, status: int, code: str
) -> None:
    response = _post(client, body="正文", token=token)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert token not in response.text
    assert _ledger(host)[-1]["code"] == code
