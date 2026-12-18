"""seam ⑥：`minihns host` 上的委派视图（M12 design D7）。

子会话有自己的日志与列表条目；父会话的事件流只转发父自己的记录。
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterable
from pathlib import Path

import httpx
import pytest

from mini_harness.provider import FixtureProvider
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import (
    HostState,
    register_child_finished,
    register_child_started,
)
from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _next_frame,
    _session_state,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_until_idle,
)
from tool_harness import build_session_env


def _delegating_fixture(tmp_path: Path) -> Path:
    """父回合声明一个 subagent；子会话说一句带标记的话；父再收尾。"""
    fixture = tmp_path / "delegating.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "派一个子代理",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "subagent", "arguments": {"task": "子任务"}}
                    ],
                },
                {"content": "子会话的答案", "finish_reason": "stop"},
                {"content": "父结束", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def _frames_until(lines: Iterable[str], event: str) -> list[dict[str, str]]:
    frames: list[dict[str, str]] = []
    while True:
        frame = _next_frame(lines)
        frames.append(frame)
        if frame["event"] == event:
            return frames


def _slow_child_fixture(
    tmp_path: Path, *, task: str = "慢任务", sleeps: tuple[int, ...] = (2,)
) -> Path:
    """父派一个慢子会话：子会话逐条跑 `sleep`，父在子收尾后再收尾。"""
    entries: list[dict[str, object]] = [
        {
            "content": "派一个子代理",
            "finish_reason": "tool_calls",
            "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": task}}],
        }
    ]
    for index, seconds in enumerate(sleeps):
        entries.append(
            {
                "content": "跑一条慢命令",
                "finish_reason": "tool_calls",
                "tool_calls": [
                    {
                        "id": f"s{index}",
                        "name": "bash",
                        "arguments": {
                            "command": f"sleep {seconds}",
                            "timeout_seconds": seconds + 5,
                        },
                    }
                ],
            }
        )
    entries.append({"content": "子完成", "finish_reason": "stop"})
    entries.append({"content": "父结束", "finish_reason": "stop"})
    fixture = tmp_path / "slow-child.json"
    fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    return fixture


def _listed(client: httpx.Client) -> list[dict[str, object]]:
    return list(client.get("/sessions", headers=_headers()).json()["sessions"])


def _running_child(
    client: httpx.Client, parent_id: str, *, timeout: float = 15.0
) -> dict[str, object]:
    """轮询到运行中的子会话出现在列表里；父轮还没结束才可能看到 `running`。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for item in _listed(client):
            if item.get("parent_session_id") == parent_id and item["status"] == "running":
                return item
        time.sleep(0.05)
    pytest.fail("运行中的子会话没有在超时内出现在 GET /sessions 里")


def test_session_views_carry_parent_and_depth(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _delegating_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture)
            response = client.post(
                f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
            )
            assert response.status_code == 202, response.text
            _wait_until_idle(client, root)

            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
            child = next(item for item in listed if item.get("parent_session_id") == root)
            assert child["depth"] == 1
            assert child["status"] == "ended"

            detail = client.get(f"/sessions/{child['session_id']}", headers=_headers())
            assert detail.status_code == 200, detail.text
            assert detail.json()["parent_session_id"] == root
            assert detail.json()["depth"] == 1

            root_view = _session_state(client, root)
            assert root_view["parent_session_id"] is None
            assert root_view["depth"] == 0
    finally:
        _stop(process)


def test_the_parent_stream_does_not_forward_child_events(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _delegating_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture)
            with client.stream("GET", f"/sessions/{root}/events", headers=_headers()) as response:
                lines = response.iter_lines()
                first = _next_frame(lines)
                assert first["event"] == "session/start"
                client.post(
                    f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
                )
                frames = [first, *_frames_until(lines, "turn/end")]

            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
            child = next(item for item in listed if item.get("parent_session_id") == root)

        streamed = "\n".join(frame["data"] for frame in frames)
        # 父流里只有父自己的记录：子会话的 id 与它的 session/start 一次都不出现。
        assert child["session_id"] not in streamed
        starts = [
            json.loads(frame["data"])["payload"]
            for frame in frames
            if frame["event"] == "session/start"
        ]
        assert [payload["entry"] for payload in starts] == ["host"]
    finally:
        _stop(process)


def test_a_cancelled_child_is_still_listed(tmp_path: Path) -> None:
    """被取消的子会话也登记进列表：它的日志是完整的 ABORTED 收尾（design D7）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = tmp_path / "slow-child.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "派一个慢的",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "subagent", "arguments": {"task": "慢任务"}}
                    ],
                },
                {
                    "content": "先跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c2",
                            "name": "bash",
                            "arguments": {"command": "sleep 5", "timeout_seconds": 5},
                        }
                    ],
                },
                {"content": "父结束", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})

            # 子会话的日志一建出来就取消父段：取消落在子代理还在跑的时候。
            child_id: str | None = None
            deadline = time.monotonic() + 15.0
            while time.monotonic() < deadline:
                others = [path.stem for path in session_dir.glob("*.jsonl") if path.stem != root]
                if others:
                    child_id = others[0]
                    break
                time.sleep(0.05)
            assert child_id is not None, "子会话没有建出日志"

            response = client.post(f"/sessions/{root}/cancel", headers=_headers())
            assert response.status_code == 202, response.text
            _wait_until_idle(client, root)

            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
            child = next(item for item in listed if item["session_id"] == child_id)
        assert child["parent_session_id"] == root
        assert child["status"] == "ended"
        records = [
            json.loads(line)
            for line in (session_dir / f"{child_id}.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        assert records[-1]["type"] == "session/end"
        assert records[-1]["payload"]["stop_reason"] == "ABORTED"
    finally:
        _stop(process)


def test_a_running_child_is_listed_before_the_parent_turn_ends(tmp_path: Path) -> None:
    """派发成功即可见：父轮结束前 `GET /sessions` 里已有 `running` 子会话（Phase 1.1 task 2.1）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path, sleeps=(2,))
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            response = client.post(
                f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
            )
            assert response.status_code == 202, response.text

            child = _running_child(client, root)
            child_id = str(child["session_id"])
            assert child["depth"] == 1
            assert child["title"] == "慢任务"
            assert child["parent_tool_call_id"] == "c1"
            # 派发后、子会话写出 `session/start` 之前就能查到：`last_seq` 允许还是 -1。
            assert isinstance(child["last_seq"], int) and child["last_seq"] >= -1
            assert child["turns"] == 0

            _wait_until_idle(client, root)
            listed = _listed(client)
        matches = [item for item in listed if item["session_id"] == child_id]
        assert len(matches) == 1
        assert matches[0]["status"] == "ended"
        assert matches[0]["parent_session_id"] == root
        assert matches[0]["depth"] == 1
    finally:
        _stop(process)


def test_a_running_child_detail_matches_the_list_and_keeps_advancing(tmp_path: Path) -> None:
    """详情与列表同源；`last_seq` 现算而不缓存，查询本身不写子日志（task 2.2）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path, sleeps=(3, 1))
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})

            child = _running_child(client, root)
            child_id = str(child["session_id"])
            child_log = session_dir / f"{child_id}.jsonl"

            # 等子会话走进第一条 `sleep`（`tool/call` 已落盘）：这段窗口里它自己不再写日志。
            stable: int | None = None
            deadline = time.monotonic() + 15.0
            while time.monotonic() < deadline:
                current = int(_session_state(client, child_id)["last_seq"])
                if current >= 6:
                    stable = current
                    break
                time.sleep(0.05)
            assert stable is not None, "子会话没有写出第一条 tool/call"

            # 连查两次，日志文件一个字节都不该被查询改动。
            before = child_log.read_text(encoding="utf-8")
            detail = _session_state(client, child_id)
            listed = next(item for item in _listed(client) if item["session_id"] == child_id)
            after = child_log.read_text(encoding="utf-8")
            assert before == after
            assert int(detail["last_seq"]) == stable
            assert detail["title"] == listed["title"] == "慢任务"
            assert detail["status"] == listed["status"] == "running"
            assert detail["parent_session_id"] == listed["parent_session_id"] == root
            assert detail["depth"] == listed["depth"] == 1

            # 子日志往前走：第二条命令开始前，last_seq 必须比首次采样大。
            first = int(listed["last_seq"])
            deadline = time.monotonic() + 15.0
            grown: dict[str, object] | None = None
            while time.monotonic() < deadline:
                current = _session_state(client, child_id)
                if int(current["last_seq"]) > first:
                    grown = current
                    break
                time.sleep(0.05)
            assert grown is not None, "运行中 last_seq 没有随子日志增长"
            assert grown["status"] == "running"

            _wait_until_idle(client, root)
            ended = _session_state(client, child_id)
        assert ended["status"] == "ended"
        assert int(ended["last_seq"]) > first
    finally:
        _stop(process)


def test_an_unknown_id_is_still_404_while_a_child_runs(tmp_path: Path) -> None:
    """活登记表不是兜底：没派发过的 id 仍是 `SESSION_NOT_FOUND`（task 2.3）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path, sleeps=(2,))
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})
            _running_child(client, root)

            response = client.get(f"/sessions/{'0' * 32}", headers=_headers())
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "SESSION_NOT_FOUND"
    finally:
        _stop(process)


def test_a_child_with_an_unreadable_log_leaves_no_running_entry(tmp_path: Path) -> None:
    """收尾时读不出子日志：索引登记不了（基线语义），但活条目必须先移除（task 2.3）。

    这一半不起子进程：要在子会话运行中把它的日志写坏，黑盒路径无法跨平台做到。
    """
    session_dir = tmp_path / "sessions"
    state = HostState(defaults=AssemblyRequest(session_dir=str(session_dir)))
    _, env = build_session_env(
        tmp_path, "child", FixtureProvider(entries=[]), session_dir=session_dir
    )
    env.log.path.write_text("不是 JSON\n", encoding="utf-8")

    register_child_started(state, env, "c1")
    assert "child" in state.children

    register_child_finished(state, env)
    assert "child" not in state.children
    assert "child" not in state.index


def test_live_children_do_not_consume_the_root_quota(tmp_path: Path) -> None:
    """四个根各带一个活子会话：列表超过四条，第五个根仍被 429 拒绝（task 3.1）。"""
    session_dir = tmp_path / "sessions"
    fixture = _slow_child_fixture(tmp_path, sleeps=(5,))
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            roots: list[str] = []
            first_workspace = tmp_path / "workspace-0"
            first_workspace.mkdir()
            roots.append(_create_session(client, first_workspace, fixture, approval="auto"))
            client.post(
                f"/sessions/{roots[0]}/messages", headers=_headers(), json={"content": "任务"}
            )
            # 活子会话不占根槽：它还在跑的时候，其余三个根会话照样建得出来。
            _running_child(client, roots[0])
            for index in range(1, 4):
                workspace = tmp_path / f"workspace-{index}"
                workspace.mkdir()
                roots.append(_create_session(client, workspace, fixture, approval="auto"))
            for root in roots[1:]:
                client.post(
                    f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
                )

            deadline = time.monotonic() + 20.0
            running: list[dict[str, object]] = []
            while time.monotonic() < deadline:
                running = [
                    item
                    for item in _listed(client)
                    if item["status"] == "running" and item.get("parent_session_id") in roots
                ]
                if len(running) == 4:
                    break
                time.sleep(0.05)
            assert len(running) == 4

            listed = _listed(client)
            assert len(listed) > 4
            assert {str(item["session_id"]) for item in running} <= {
                str(item["session_id"]) for item in listed
            }

            fifth = client.post(
                "/sessions",
                headers=_headers(),
                json={
                    "workspace": str(first_workspace),
                    "provider": "mock",
                    "fixture": str(fixture),
                },
            )
            assert fifth.status_code == 429
            assert fifth.json()["error"]["code"] == "TOO_MANY_SESSIONS"

            health = client.get("/health").json()
            assert health["capabilities"]["max_sessions"] == 4

            for root in roots:
                _wait_until_idle(client, root, timeout=30.0)
    finally:
        _stop(process)


def test_an_indexed_session_is_listed_once_after_resume(tmp_path: Path) -> None:
    """同一个 id 同时在索引与活句柄里时，列表按 id 去重（task 2.1 的去重判据）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _delegating_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture)
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})
            _wait_until_idle(client, root)
            child = next(item for item in _listed(client) if item.get("parent_session_id") == root)
            child_id = str(child["session_id"])

            resumed = client.post(f"/sessions/{child_id}/resume", headers=_headers())
            assert resumed.status_code == 200, resumed.text
            listed = _listed(client)

        matches = [item for item in listed if item["session_id"] == child_id]
        assert len(matches) == 1
        assert matches[0]["status"] == "idle"
    finally:
        _stop(process)


def test_cancelling_the_parent_leaves_no_running_child(tmp_path: Path) -> None:
    """父轮取消：活条目被移除、索引里有 `ended`、子日志尾部是 ABORTED（task 3.2）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path, sleeps=(5,))
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})
            child = _running_child(client, root)
            child_id = str(child["session_id"])

            response = client.post(f"/sessions/{root}/cancel", headers=_headers())
            assert response.status_code == 202, response.text
            _wait_until_idle(client, root)

            listed = _listed(client)
        assert not any(
            item["session_id"] == child_id and item["status"] == "running" for item in listed
        )
        ended = [item for item in listed if item["session_id"] == child_id]
        assert len(ended) == 1
        assert ended[0]["status"] == "ended"
        records = [
            json.loads(line)
            for line in (session_dir / f"{child_id}.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        assert records[-1]["type"] == "session/end"
        assert records[-1]["payload"]["stop_reason"] == "ABORTED"
    finally:
        _stop(process)


def test_the_frozen_surface_holds_while_a_child_runs(tmp_path: Path) -> None:
    """父流只有父记录；`protocol` / `features` / `capabilities` 一个字都不变（task 3.3）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path, sleeps=(2,))
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            with client.stream("GET", f"/sessions/{root}/events", headers=_headers()) as response:
                lines = response.iter_lines()
                first = _next_frame(lines)
                assert first["event"] == "session/start"
                client.post(
                    f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
                )
                frames = [first, *_frames_until(lines, "turn/end")]

            child = next(item for item in _listed(client) if item.get("parent_session_id") == root)
            child_id = str(child["session_id"])
            health = client.get("/health").json()

        datas = [
            (frame["event"], json.loads(frame["data"]))
            for frame in frames
            if frame["event"] != "session/projection"
        ]
        # 父流逐帧都是父会话自己的 durable 记录：子会话的 id 与 session/start 一次都不出现。
        assert all(record["session_id"] == root for _, record in datas)
        streamed = "\n".join(frame["data"] for frame in frames)
        assert child_id not in streamed
        child_starts = [record["payload"] for event, record in datas if event == "session/start"]
        assert [payload["entry"] for payload in child_starts] == ["host"]

        assert health["protocol"] == 1
        assert health["features"] == ["delta", "chunks"]
        assert set(health["capabilities"]) == {
            "allow_danger_full_access",
            "allow_auto_approval",
            "max_sessions",
            "queue_depth",
            "approval_timeout_seconds",
        }
    finally:
        _stop(process)
