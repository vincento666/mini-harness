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

from mini_harness.events import EventLog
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
    _wait_for_log,
    _wait_until_idle,
)
from test_cli_host_history import _all_frames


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


def _slow_child_fixture(tmp_path: Path) -> Path:
    """父派一个子会话，子会话跑一条慢命令：父轮结束前有足够长的可见窗口。"""
    fixture = tmp_path / "slow-child.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "派一个子代理",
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
                {"content": "子会话的答案", "finish_reason": "stop"},
                {"content": "父结束", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def _entries(client: httpx.Client) -> list[dict[str, object]]:
    return list(client.get("/sessions", headers=_headers()).json()["sessions"])


def _log_records(path: Path) -> list[dict[str, object]]:
    """一份日志的全部记录：`C-02` 的判据要钉收尾顺序，不能只看最后一条。"""
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _wait_for_child_log(path: Path, stop_reason: str = "ABORTED", timeout: float = 25.0) -> None:
    """等子日志闭合（取消只发信号，收尾在这一侧稍后才发生）。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        records = _log_records(path)
        if records and records[-1].get("type") == "session/end":
            assert records[-1]["payload"]["stop_reason"] == stop_reason
            return
        time.sleep(0.05)
    pytest.fail(f"子会话日志没有在超时内以 {stop_reason} 闭合")


def _wait_for_child(
    client: httpx.Client, parent: str, status: str = "running", timeout: float = 25.0
) -> dict[str, object]:
    """等父会话名下的子条目出现（这就是「派发成功即可见」的可观察值）。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for item in _entries(client):
            if item.get("parent_session_id") == parent and item.get("status") == status:
                return item
        time.sleep(0.05)
    pytest.fail(f"父会话 {parent} 名下没有出现 {status} 的子会话")


def _frames_until(lines: Iterable[str], event: str) -> list[dict[str, str]]:
    frames: list[dict[str, str]] = []
    while True:
        frame = _next_frame(lines)
        frames.append(frame)
        if frame["event"] == event:
            return frames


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


def test_a_running_child_streams_its_own_durable_records(tmp_path: Path) -> None:
    """运行中子会话的 `/events`：200 的只读 durable 直播，snapshot 说 running 后送它自己的记录。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=15.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            response = client.post(
                f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
            )
            assert response.status_code == 202, response.text
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            # 父轮还没结束：这条子会话只在活登记表里。
            assert _session_state(client, root)["status"] == "running"

            with client.stream(
                "GET", f"/sessions/{child_id}/events?snapshot=1", headers=_headers()
            ) as stream:
                assert stream.status_code == 200
                lines = stream.iter_lines()
                first = _next_frame(lines)
                assert first["event"] == "snapshot"
                snapshot = json.loads(first["data"])
                assert snapshot["session_id"] == child_id
                assert snapshot["status"] == "running"
                assert snapshot["last_seq"] >= 0
                # 随后是子会话自己的 durable 帧，从 snapshot 的 last_seq + 1 续上。
                expected = int(snapshot["last_seq"]) + 1
                for _ in range(3):
                    frame = _next_frame(lines)
                    assert "id" in frame
                    record = json.loads(frame["data"])
                    assert record["session_id"] == child_id
                    assert int(frame["id"]) == record["seq"] == expected
                    expected += 1
    finally:
        _stop(process)


def test_a_running_child_stream_carries_no_delta_frames(tmp_path: Path) -> None:
    """子会话没有 `SessionStream`：运行中直播只有 durable 帧，没有 delta / chunk（1.2）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=15.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            kinds: list[str] = []
            with client.stream("GET", f"/sessions/{child_id}/events", headers=_headers()) as stream:
                assert stream.status_code == 200
                lines = stream.iter_lines()
                for _ in range(6):
                    frame = _next_frame(lines)
                    kinds.append(frame["event"])
                    if "id" in frame:
                        assert int(frame["id"]) == json.loads(frame["data"])["seq"]
            # 六个帧全是 durable 类型：delta / chunk 一个都不许出现。
            assert not (set(kinds) & {"model/delta", "reasoning/delta", "assistant/chunk"})
            log = (session_dir / f"{child_id}.jsonl").read_text(encoding="utf-8")
            assert '"assistant/chunk"' not in log
    finally:
        _stop(process)


def test_a_child_stream_ends_when_the_child_finishes(tmp_path: Path) -> None:
    """子会话收尾：在连流以 `stream/end{session_ended}` 收口，之后 `/events` 回落 404（1.3）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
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
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            with client.stream("GET", f"/sessions/{child_id}/events", headers=_headers()) as stream:
                assert stream.status_code == 200
                frames = _frames_until(stream.iter_lines(), "stream/end")
            end = frames[-1]
            assert end["event"] == "stream/end"
            assert json.loads(end["data"])["reason"] == "session_ended"
            # 收口后：活流回落 404，历史回放能读到整份日志（含 session/end）。
            assert client.get(f"/sessions/{child_id}/events", headers=_headers()).status_code == 404
            log = (session_dir / f"{child_id}.jsonl").read_text(encoding="utf-8").splitlines()
            assert json.loads(log[-1])["type"] == "session/end"
            with client.stream(
                "GET", f"/sessions/{child_id}/history/events?from=0", headers=_headers()
            ) as replay:
                assert replay.status_code == 200
                replayed = _frames_until(replay.iter_lines(), "stream/end")
            assert len(replayed) - 1 == len(log)
            ended = next(item for item in _entries(client) if item["session_id"] == child_id)
            assert ended["status"] == "ended"
    finally:
        _stop(process)


def test_a_child_stream_boundaries(tmp_path: Path) -> None:
    """1.4：未知 id / 非法游标 / 投影 / 坏日志——各自的码与收口帧。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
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
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            unknown = client.get(f"/sessions/{'0' * 32}/events", headers=_headers())
            assert unknown.status_code == 404
            assert unknown.json()["error"]["code"] == "SESSION_NOT_FOUND"
            assert (
                client.get(f"/sessions/{child_id}/events?from=-1", headers=_headers()).status_code
                == 400
            )
            assert (
                client.get(
                    f"/sessions/{child_id}/projections/todos", headers=_headers()
                ).status_code
                == 404
            )
            # 坏日志：新建的连接不猜，直接以 LOG_UNREADABLE 收口。
            with (session_dir / f"{child_id}.jsonl").open("a", encoding="utf-8") as handle:
                handle.write("这一行不是 JSON\n")
            with client.stream("GET", f"/sessions/{child_id}/events", headers=_headers()) as stream:
                assert stream.status_code == 200
                frames = _frames_until(stream.iter_lines(), "stream/end")
            broken = json.loads(frames[-1]["data"])
            assert broken["reason"] == "error"
            assert broken["code"] == "LOG_UNREADABLE"
            # `?snapshot=1` 是同一状态：坏日志不该变成 500，仍以 SSE 终止帧收口（1.2-I1）。
            with client.stream(
                "GET", f"/sessions/{child_id}/events?snapshot=1", headers=_headers()
            ) as stream:
                assert stream.status_code == 200
                snapshot_frames = _frames_until(stream.iter_lines(), "stream/end")
            assert [frame["event"] for frame in snapshot_frames] == ["stream/end"]
            assert json.loads(snapshot_frames[-1]["data"]) == broken
    finally:
        _stop(process)


def test_a_failed_child_with_a_broken_log_is_still_queryable_as_ended(tmp_path: Path) -> None:
    """子日志坏掉导致失败收尾后，仍按 `ended` 可查，history 以 LOG_UNREADABLE 收口（1.2-I2）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=20.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            child_log = session_dir / f"{child_id}.jsonl"
            # 等子会话已经开始跑慢命令，再塞坏行：它下一次读日志就会内核失败。
            _wait_for_log(child_log, "sleep 5")
            with child_log.open("a", encoding="utf-8") as handle:
                handle.write("{ this line is not json\n")

            ended = _wait_for_child(client, root, status="ended", timeout=30.0)
            assert ended["session_id"] == child_id
            assert ended["title"] == "慢任务"
            detail = client.get(f"/sessions/{child_id}", headers=_headers())
            assert detail.status_code == 200, detail.text
            assert detail.json()["status"] == "ended"
            with client.stream(
                "GET", f"/sessions/{child_id}/history/events?from=0", headers=_headers()
            ) as replay:
                assert replay.status_code == 200
                replayed = _frames_until(replay.iter_lines(), "stream/end")
            assert json.loads(replayed[-1]["data"]) == {
                "reason": "error",
                "code": "LOG_UNREADABLE",
            }
    finally:
        _stop(process)


def test_reading_a_child_stream_does_not_write(tmp_path: Path) -> None:
    """1.5：读子会话直播不追加记录、不推高 `last_seq`，`protocol` 仍是 1。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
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
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            # 等子会话进入静默窗口（它正阻塞在 sleep 里），这时才谈得上「读不写」。
            deadline = time.monotonic() + 15.0
            last_seq = -1
            stable_since = time.monotonic()
            while time.monotonic() < deadline:
                current = _session_state(client, child_id)["last_seq"]
                if current != last_seq:
                    last_seq, stable_since = current, time.monotonic()
                elif time.monotonic() - stable_since > 0.4:
                    break
                time.sleep(0.05)
            else:
                pytest.fail("子会话没有进入静默窗口")
            log = session_dir / f"{child_id}.jsonl"
            before = log.read_bytes()
            for _ in range(2):
                with client.stream(
                    "GET", f"/sessions/{child_id}/events", headers=_headers()
                ) as stream:
                    assert stream.status_code == 200
                    _next_frame(stream.iter_lines())
            assert log.read_bytes() == before
            assert _session_state(client, child_id)["last_seq"] == last_seq
            health = client.get("/health").json()
            assert health["protocol"] == 1
            assert health["features"] == ["delta", "chunks", "quote"]
    finally:
        _stop(process)


def test_a_running_childs_turns_follow_its_log(tmp_path: Path) -> None:
    """2.1：运行中子会话的 `turns` 现算（子日志 `turn/start` 条数），不再恒 0。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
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
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            log = session_dir / f"{child_id}.jsonl"
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                text = log.read_text(encoding="utf-8") if log.is_file() else ""
                if '"turn/start"' in text:
                    break
                time.sleep(0.05)
            else:
                pytest.fail("子会话没有写 turn/start")
            running = _session_state(client, child_id)
            assert running["status"] == "running"
            assert running["turns"] == 1
            assert running["last_seq"] >= 1
    finally:
        _stop(process)


def test_a_childs_turns_do_not_reset_when_it_ends(tmp_path: Path) -> None:
    """2.2：收尾口径与运行中相同（同一日志同一算法，不清零）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=15.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            log = session_dir / f"{child_id}.jsonl"
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                if log.is_file() and '"turn/start"' in log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.05)
            running = _session_state(client, child_id)
            _wait_until_idle(client, root)
            ended = next(item for item in _entries(client) if item["session_id"] == child_id)
            assert ended["status"] == "ended"
            assert ended["turns"] == running["turns"] == 1
    finally:
        _stop(process)


def test_a_childs_created_at_does_not_move_when_it_ends(tmp_path: Path) -> None:
    """UAT O1：同一子会话的 `created_at` 在 running → ended 之间不变（公开排序键）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir), "--allow-auto-approval"
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=15.0
        ) as client:
            root = _create_session(client, workspace, fixture, approval="auto")
            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            log = session_dir / f"{child_id}.jsonl"
            # 等子日志写出首条记录：那之后 `created_at` 就该与索引登记同源。
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                if log.is_file() and log.read_text(encoding="utf-8").count("\n") >= 1:
                    break
                time.sleep(0.05)
            else:
                pytest.fail("子会话没有写出任何记录")
            first_ts = json.loads(log.read_text(encoding="utf-8").splitlines()[0])["ts"]
            running = _session_state(client, child_id)
            assert running["created_at"] == first_ts
            _wait_until_idle(client, root)
            ended = next(item for item in _entries(client) if item["session_id"] == child_id)
            assert ended["status"] == "ended"
            assert ended["created_at"] == running["created_at"]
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

        streamed = [json.loads(frame["data"]) for frame in frames]
        child_id = str(child["session_id"])
        # 冻结面的原意是「不转发子过程」，按**归属**判、不按子串出现判：
        # 父流里不得有归属子会话的记录，也不得出现子会话产生的过程记录。
        # 父自己的 `tool/result` 里允许带 `meta.subagent.child_session_id`（那是父的工具结果）。
        assert [
            record["session_id"] for record in streamed if record["session_id"] == child_id
        ] == []
        # 也不得把子会话的过程记录改写成父的记录转发（除父自己的 `tool/result` 回执）。
        assert [
            record
            for record in streamed
            if record["type"].startswith(("session/", "model/", "tool/"))
            and record["type"] != "tool/result"
            and child_id in json.dumps(record["payload"], ensure_ascii=False)
        ] == []
        # 子会话自己的 `session/start` 一次都不出现（父流里只有一个 `entry=host` 的 start）。
        starts = [record["payload"] for record in streamed if record["type"] == "session/start"]
        assert [payload["entry"] for payload in starts] == ["host"]
        # 回执只出现在父自己的 `tool/result` 里，且带的是子会话 id。
        receipts = [
            record["payload"]["subagent"]
            for record in streamed
            if record["type"] == "tool/result" and "subagent" in record["payload"]
        ]
        assert [receipt["child_session_id"] for receipt in receipts] == [child_id]
    finally:
        _stop(process)


def test_the_receipt_reaches_the_parent_history(tmp_path: Path) -> None:
    """3.1 S6：真实 host 子进程里回执进 `/history/events`，子会话 id 与列表里那条一致。"""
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
            with client.stream(
                "GET", f"/sessions/{root}/history/events", headers=_headers()
            ) as stream:
                frames = _all_frames(stream)
            listed = client.get("/sessions", headers=_headers()).json()["sessions"]
    finally:
        _stop(process)

    # 耐久帧带 `id`；末帧 `stream/end` 不带。
    records = [json.loads(frame["data"]) for frame in frames if "id" in frame]
    result = next(
        record
        for record in records
        if record["type"] == "tool/result" and "subagent" in record["payload"]
    )
    child = next(item for item in listed if item.get("parent_session_id") == root)
    receipt = result["payload"]["subagent"]
    assert receipt["receipt"] == 1
    assert receipt["status"] == "ok"
    assert receipt["child_session_id"] == child["session_id"]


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
            matches = [item for item in listed if item["session_id"] == child_id]
        assert len(matches) == 1
        child = matches[0]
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


def test_a_running_child_is_listed_before_its_parent_turn_ends(tmp_path: Path) -> None:
    """派发成功即可见：父轮还在跑时就能查到子会话，收尾后同一条变 `ended` 且只出现一次。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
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

            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            assert child["parent_session_id"] == root
            assert child["depth"] == 1
            assert child["title"] == "慢任务"
            # C-03：发起这次委派的父 `tool/call` id 在运行期间就读得到。
            assert child["parent_tool_call_id"] == "c1"
            # 父轮还没结束：这条不是收尾登记的产物。
            assert _session_state(client, root)["status"] == "running"
            # 1.2 起：`/events` 对运行中子会话是只读直播（200），`/history/events` 仍是 404。
            history = client.get(f"/sessions/{child_id}/history/events", headers=_headers())
            assert history.status_code == 404
            assert history.json()["error"]["code"] == "SESSION_NOT_FOUND"
            with client.stream("GET", f"/sessions/{child_id}/events", headers=_headers()) as live:
                assert live.status_code == 200
            # 详情与列表逐项相同（`last_seq` 是活的，单独判）。列表重新取一次：
            # 子日志写出首条记录后 `created_at` 会一次性对齐到该记录的 `ts`（1.2 的 O1 修）。
            live_entry = next(item for item in _entries(client) if item["session_id"] == child_id)
            detail = _session_state(client, child_id)
            assert {key: value for key, value in detail.items() if key != "last_seq"} == {
                key: value for key, value in live_entry.items() if key != "last_seq"
            }

            log = session_dir / f"{child_id}.jsonl"
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                if log.is_file() and '"bash"' in log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.05)
            else:
                pytest.fail("子会话没有跑到慢命令")

            # 查询不写日志：子会话正卡在 sleep 上，40 次 GET 前后日志一字不长。
            before = log.read_bytes()
            for _ in range(20):
                assert client.get("/sessions", headers=_headers()).status_code == 200
                assert client.get(f"/sessions/{child_id}", headers=_headers()).status_code == 200
            assert log.read_bytes() == before
            assert _session_state(client, child_id)["last_seq"] == before.count(b"\n") - 1

            # `last_seq` 跟着子日志长：慢命令结束之后两次采样不同。
            first = detail["last_seq"]
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                latest = _session_state(client, child_id)["last_seq"]
                if latest != first:
                    break
                time.sleep(0.05)
            else:
                pytest.fail("运行中子会话的 last_seq 没有跟着日志增长")
            assert latest > first

            _wait_until_idle(client, root)
            matches = [item for item in _entries(client) if item["session_id"] == child_id]
            assert len(matches) == 1
            assert matches[0]["status"] == "ended"
            assert matches[0]["title"] == "慢任务"
            # 收尾之后这两个字段都还在：标题与 `parent_tool_call_id` 不随收尾丢失。
            assert matches[0]["parent_tool_call_id"] == "c1"
            assert _session_state(client, child_id) == matches[0]

            # 反例：从没被派发过的 id 仍是既有 404。
            missing = client.get(f"/sessions/{'0' * 32}", headers=_headers())
            assert missing.status_code == 404
            assert missing.json()["error"]["code"] == "SESSION_NOT_FOUND"
    finally:
        _stop(process)


def test_a_running_child_view_carries_the_entry_shape(tmp_path: Path) -> None:
    """C-03 的读面十键：新增 `parent_tool_call_id`，既有九键与值一字不改（旧壳照常渲染）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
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
            child = _wait_for_child(client, root)
            # 等子会话开轮（之后它阻塞在 sleep 里），两次采样才在同一稳态窗口内。
            child_log = session_dir / f"{child['session_id']}.jsonl"
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                if child_log.is_file() and '"turn/start"' in child_log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.05)
            child = next(
                item for item in _entries(client) if item["session_id"] == child["session_id"]
            )
            detail = _session_state(client, str(child["session_id"]))
            root_entry = _session_state(client, root)
        # 旧壳只读这九个键；新增键是加字段，既有九个键一个不少、值也不改（②）。
        old_nine = {
            "session_id",
            "title",
            "status",
            "workspace",
            "created_at",
            "last_seq",
            "turns",
            "parent_session_id",
            "depth",
        }
        ten = old_nine | {"parent_tool_call_id"}
        assert set(child) == ten
        assert set(detail) == ten
        assert child["parent_tool_call_id"] == "c1"
        assert detail["parent_tool_call_id"] == "c1"
        # 旧壳真正消费的那几个值逐点不变：拿掉新键之后仍是 1.1 的形状。
        assert {
            "title": child["title"],
            "status": child["status"],
            "workspace": child["workspace"],
            "parent_session_id": child["parent_session_id"],
            "depth": child["depth"],
        } == {
            "title": "慢任务",
            "status": "running",
            "workspace": str(workspace.resolve()),
            "parent_session_id": root,
            "depth": 1,
        }
        # 根会话同形：`parent_tool_call_id` 是 `null`，与 `parent_session_id` 同口径。
        assert set(root_entry) == ten
        assert root_entry["parent_tool_call_id"] is None
        # 1.2 起 `turns` 现算：这里只钉「两处同值、且是 0 或 1 的合法轮数」，
        # 精确映射（有 `turn/start` 就是 1）由 2.1 的判据负责——日志比两次采样晚一刻，
        # 在这条用例里读日志会与采样竞态。
        assert child["turns"] == detail["turns"]
        assert child["turns"] in (0, 1)
    finally:
        _stop(process)


def test_a_restarted_list_keeps_the_parent_tool_call_id(tmp_path: Path) -> None:
    """重启后子会话条目的 `parent_tool_call_id` 从子日志 `session/start` 重建，不随进程丢。"""
    session_dir = tmp_path / "sessions"
    child = EventLog.create(session_dir=session_dir, session_id="s-child")
    child.append(
        "session/start",
        {
            "workspace": str(tmp_path),
            "prompt": "子任务",
            "provider": "mock",
            "entry": "subagent",
            "parent_session_id": "s-parent",
            "depth": 1,
            "parent_tool_call_id": "c1",
        },
    )
    child.append("turn/start", {"turn_id": "t1"})
    child.append("turn/end", {"turn_id": "t1", "stop_reason": "MODEL_COMPLETED", "steps": 0})
    child.append("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 0})

    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            items = _entries(client)
        entry = next(item for item in items if item["session_id"] == "s-child")
        assert entry["status"] == "ended"
        assert entry["parent_session_id"] == "s-parent"
        assert entry["depth"] == 1
        assert entry["parent_tool_call_id"] == "c1"
        assert entry["title"] == "子任务"
    finally:
        _stop(process)


def test_a_child_whose_log_becomes_unreadable_leaves_an_ended_entry(tmp_path: Path) -> None:
    """读不出日志时活条目必须摘掉并按 `ended` 登记：不得 `running` 残留或消失（1.2-I2）。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_child_fixture(tmp_path)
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
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            # 人为写坏一行：收尾登记会读不出这份日志，活条目仍必须消失且落成 ended。
            with (session_dir / f"{child_id}.jsonl").open("a", encoding="utf-8") as handle:
                handle.write("这一行不是 JSON\n")

            _wait_until_idle(client, root)
            listed = [item for item in _entries(client) if item["session_id"] == child_id]
        assert len(listed) == 1
        assert listed[0]["status"] == "ended"
        assert listed[0]["title"] == "慢任务"
    finally:
        _stop(process)


def _cancellable_child_fixture(tmp_path: Path) -> Path:
    """父派一个子会话、子会话跑一条慢命令：取消有足够长的窗口；父之后还能再跑一轮。"""
    fixture = tmp_path / "cancellable-child.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "派一个子代理",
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
                {"content": "父再来一轮", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return fixture


def _wait_for_turn_ends(
    path: Path, count: int = 2, timeout: float = 25.0
) -> list[dict[str, object]]:
    """等父日志攒够 `count` 条 `turn/end`：父轮是否照常跑完只看这一侧。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        ends = [record for record in _log_records(path) if record["type"] == "turn/end"]
        if len(ends) >= count:
            return ends
        time.sleep(0.05)
    pytest.fail(f"父日志没有攒够 {count} 条 turn/end")


def test_cancelling_a_running_child_aborts_only_that_child(tmp_path: Path) -> None:
    """C-02 2.1/2.2/2.3：宿主取消活子会话 → 202，子日志 ABORTED 闭合，父轮照常跑完还能再来一轮。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _cancellable_child_fixture(tmp_path)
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
            posted = client.post(
                f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
            )
            assert posted.status_code == 202, posted.text
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            child_log = session_dir / f"{child_id}.jsonl"

            first = client.post(f"/sessions/{child_id}/cancel", headers=_headers())
            assert first.status_code == 202, first.text
            assert first.json() == {"cancelled": True}
            # 接受即返回：202 到手时子会话还卡在慢命令上，日志尚未闭合（不等静止）。
            assert _log_records(child_log)[-1]["type"] != "session/end"
            # 第二次取消与子会话的收尾赛跑：仍命中活条目就是 202，已经收尾则按三态口径给
            # 200 —— 两种都合法（design §4「幂等」只在条目还活着时成立），都不许多写记录。
            second = client.post(f"/sessions/{child_id}/cancel", headers=_headers())
            assert second.status_code in (200, 202), second.text
            assert second.json() == (
                {"cancelled": True} if second.status_code == 202 else {"cancelled": False}
            )

            _wait_for_child_log(child_log)
            _wait_until_idle(client, root)
            listed = [item for item in _entries(client) if item["session_id"] == child_id]

            again = client.post(
                f"/sessions/{root}/messages", headers=_headers(), json={"content": "再来"}
            )
            assert again.status_code == 202, again.text
            turn_ends = _wait_for_turn_ends(session_dir / f"{root}.jsonl")

        # 2.2 收尾收敛：列表里只有一条、已收尾、父子关系不变。
        assert len(listed) == 1
        assert listed[0]["status"] == "ended"
        assert listed[0]["parent_session_id"] == root
        assert listed[0]["depth"] == 1

        # 子日志按既有取消收尾路径闭合，且重复取消没有多写记录。
        child_records = _log_records(child_log)
        kinds = [record["type"] for record in child_records]
        assert kinds[-4:] == ["error/abort", "step/end", "turn/end", "session/end"]
        assert kinds.count("error/abort") == 1
        assert kinds.count("session/end") == 1

        # 2.3 父轮不取消：两轮都是 MODEL_COMPLETED，父日志没有 error/abort。
        assert [record["payload"]["stop_reason"] for record in turn_ends] == [
            "MODEL_COMPLETED",
            "MODEL_COMPLETED",
        ]
        parent_records = _log_records(session_dir / f"{root}.jsonl")
        assert "error/abort" not in [record["type"] for record in parent_records]
        results = [
            record["payload"] for record in parent_records if record["type"] == "tool/result"
        ]
        assert len(results) == 1
        # BL-08：取消落失败侧（同一张表），但回执仍然不产出、父轮照常跑完。
        assert results[0]["outcome"] == "TOOL_IO_FAILED"
        assert "subagent" not in results[0]
        assert f"子会话 {child_id} 失败（ABORTED）" in str(results[0]["content"])
    finally:
        _stop(process)


def test_cancel_answers_three_states(tmp_path: Path) -> None:
    """C-02 2.4：活子 202、已收尾子 200 false、空闲根 200 false、未知 id 404。"""
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _cancellable_child_fixture(tmp_path)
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
            # 空闲根：现状口径，200 且不写记录。
            idle_root = client.post(f"/sessions/{root}/cancel", headers=_headers())
            assert idle_root.status_code == 200
            assert idle_root.json() == {"cancelled": False}
            # 未知 id：仍是既有 404。
            unknown = client.post(f"/sessions/{'0' * 32}/cancel", headers=_headers())
            assert unknown.status_code == 404
            assert unknown.json()["error"]["code"] == "SESSION_NOT_FOUND"

            client.post(f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"})
            child = _wait_for_child(client, root)
            child_id = str(child["session_id"])
            running = client.post(f"/sessions/{child_id}/cancel", headers=_headers())
            assert running.status_code == 202
            assert running.json() == {"cancelled": True}

            child_log = session_dir / f"{child_id}.jsonl"
            _wait_for_child_log(child_log)
            _wait_until_idle(client, root)
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                matches = [item for item in _entries(client) if item["session_id"] == child_id]
                if matches and matches[0]["status"] == "ended":
                    break
                time.sleep(0.05)
            else:
                pytest.fail("已收尾的子会话没有出现在列表里")
            before = child_log.read_bytes()
            # 已收尾子会话：读面认得它（200），取消面就不说「不存在」，也不写任何记录。
            ended = client.post(f"/sessions/{child_id}/cancel", headers=_headers())
            assert ended.status_code == 200
            assert ended.json() == {"cancelled": False}
            assert child_log.read_bytes() == before
    finally:
        _stop(process)
