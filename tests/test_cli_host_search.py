"""seam ⑥：`GET /search`（B6 会话内容搜索）。

判据钉外部可观察值：命中 `seq` 等于日志行 `seq`、`snippet` 是命中词前后各 40 字符、
默认 20 / 上限 100、`q` 空 400；搜索零写盘（`last_seq` 与文件 mtime 不变）。
"""

from __future__ import annotations

import json
import os
from types import SimpleNamespace

import httpx
import pytest

from mini_harness.events import LogReadFailure, read_events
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
TOKEN = "甲乙丙坐标"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("search")
    fixture = _mock_fixture(root)
    port = _free_port()
    process = _start_host(
        root, port, HOST_TOKEN, "--session-dir", str(root / "sessions"), "--fixture", str(fixture)
    )
    _wait_for_health(port)
    (root / "ws").mkdir()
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


def _seed_session(client: httpx.Client, host: SimpleNamespace, name: str) -> str:
    workspace = host.root / name
    workspace.mkdir(exist_ok=True)
    session_id = _create_session(client, workspace, host.fixture)
    response = client.post(
        f"/sessions/{session_id}/messages", headers=_headers(), json={"content": f"请记住 {TOKEN}"}
    )
    assert response.status_code == 202, response.text
    _wait_until_idle(client, session_id)
    return session_id


def _records(host: SimpleNamespace, session_id: str) -> list[dict[str, object]]:
    path = host.root / "sessions" / f"{session_id}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_hit_carries_the_log_seq_and_a_snippet(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    session_id = _seed_session(client, host, "ws-hit")

    response = client.get(f"/search?q={TOKEN}", headers=_headers())
    assert response.status_code == 200, response.text
    body = response.json()
    assert list(body) == ["hits", "scanned", "truncated"]
    hit = next(item for item in body["hits"] if item["session_id"] == session_id)
    assert set(hit) == {"session_id", "title", "seq", "type", "snippet"}

    message = next(
        record
        for record in _records(host, session_id)
        if record["type"] == "user/message" and TOKEN in json.dumps(record, ensure_ascii=False)
    )
    assert hit["seq"] == message["seq"]
    assert hit["type"] == "user/message"
    assert TOKEN in hit["snippet"]
    title = client.get(f"/sessions/{session_id}", headers=_headers()).json()["title"]
    assert hit["title"] == title


def test_the_snippet_is_forty_characters_each_side(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    before = "左" * 50
    after = "右" * 50
    session_id = _create_session(client, host.root / "ws", host.fixture)
    content = f"{before}{TOKEN}{after}"
    client.post(f"/sessions/{session_id}/messages", headers=_headers(), json={"content": content})
    _wait_until_idle(client, session_id)

    body = client.get(f"/search?q={TOKEN}&session_id={session_id}", headers=_headers()).json()
    hit = next(item for item in body["hits"] if TOKEN in item["snippet"])
    assert hit["snippet"] == f"{'左' * 40}{TOKEN}{'右' * 40}"


@pytest.mark.parametrize("query", ["", "?q=", "?q=%20%20", "?limit=1"])
def test_an_empty_query_is_400(client: httpx.Client, query: str) -> None:
    response = client.get(f"/search{query}", headers=_headers())
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"


def test_the_default_limit_is_20_and_the_cap_is_100(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    bulk = "子丑寅卯批量"
    session_id = "f" * 32
    path = host.root / "sessions" / f"{session_id}.jsonl"
    records = [
        {
            "schema_version": 2,
            "type": "user/message",
            "session_id": session_id,
            "seq": index,
            "ts": "2026-12-16T00:00:00+00:00",
            "payload": {"content": f"第 {index} 条 {bulk}"},
        }
        for index in range(25)
    ]
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )

    default = client.get(f"/search?q={bulk}", headers=_headers()).json()
    available = [hit for hit in default["hits"] if hit["session_id"] == session_id]
    assert len(available) == 20
    assert default["truncated"] is True
    assert default["scanned"] > 0

    capped = client.get(f"/search?q={bulk}&limit=1000", headers=_headers()).json()
    available = [hit for hit in capped["hits"] if hit["session_id"] == session_id]
    assert [hit["seq"] for hit in available] == list(range(25))
    assert capped["truncated"] is False


def test_the_session_filter_only_scans_that_session(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    first = _seed_session(client, host, "ws-one")
    second = _seed_session(client, host, "ws-two")

    scoped = client.get(f"/search?q={TOKEN}&session_id={first}", headers=_headers())
    assert scoped.status_code == 200, scoped.text
    sessions = {hit["session_id"] for hit in scoped.json()["hits"]}
    assert sessions == {first}
    assert second not in sessions

    unknown = client.get(f"/search?q={TOKEN}&session_id={MISSING_ID}", headers=_headers())
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "SESSION_NOT_FOUND"

    traversal = client.get("/search?q=x&session_id=../../etc/passwd", headers=_headers())
    assert traversal.status_code == 400
    assert traversal.json()["error"]["code"] == "INVALID_ARGUMENT"


def test_search_writes_nothing(client: httpx.Client, host: SimpleNamespace) -> None:
    session_id = _seed_session(client, host, "ws-readonly")
    path = host.root / "sessions" / f"{session_id}.jsonl"
    before_state = client.get(f"/sessions/{session_id}", headers=_headers()).json()
    before_mtime = os.stat(path).st_mtime_ns
    before_bytes = path.read_bytes()

    response = client.get(f"/search?q={TOKEN}", headers=_headers())
    assert response.status_code == 200, response.text

    after_state = client.get(f"/sessions/{session_id}", headers=_headers()).json()
    assert after_state["last_seq"] == before_state["last_seq"]
    assert after_state["turns"] == before_state["turns"]
    assert os.stat(path).st_mtime_ns == before_mtime
    assert path.read_bytes() == before_bytes
    records = read_events(path)
    assert not isinstance(records, LogReadFailure)
    assert records[-1].seq == before_state["last_seq"]
