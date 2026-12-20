"""seam ⑥：会话内模型选择端点（真实 host 子进程）。"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx
import pytest

from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _mock_fixture,
    _slow_fixture,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_for_log,
    _wait_until_idle,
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
            "vision": False,
            "reasoning_effort": "high",
        }
        assert body["degraded"] is None
        assert body["applies"] == "next_turn"
        assert (
            body["cursor"]
            == client.get(f"/sessions/{session_id}", headers=_headers()).json()["last_seq"]
        )
        assert "test-key-not-a-real-secret" not in response.text
    finally:
        client.close()
        _stop(process)


def _requests(log: Path) -> list[dict[str, Any]]:
    return [entry["payload"] for entry in _entries(log) if entry["type"] == "model/request"]


def _entries(log: Path) -> list[dict[str, Any]]:
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if log.is_file():
            text = log.read_text(encoding="utf-8")
            if text.strip():
                return [json.loads(line) for line in text.splitlines() if line.strip()]
        time.sleep(0.05)
    raise AssertionError(f"日志没有出现：{log}")


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"provider": "nope"}, "MODEL_UNAVAILABLE"),
        ({"provider": "openai"}, "MODEL_UNAVAILABLE"),
        (
            {"provider": "deepseek", "api_key_env": "MINIHNS_MODEL_TEST_UNSET_KEY"},
            "MODEL_UNAVAILABLE",
        ),
        ({"provider": "deepseek", "fixture": "/tmp/x.json"}, "INVALID_ARGUMENT"),
        ({"provider": "mock", "window": 0}, "INVALID_ARGUMENT"),
        ({"provider": "mock", "window": 100, "reserve": 200}, "INVALID_ARGUMENT"),
        ({"provider": "mock", "reserve": -1}, "INVALID_ARGUMENT"),
        ({"proxy": "http://127.0.0.1:9"}, "INVALID_ARGUMENT"),
        ({"vision": "yes"}, "INVALID_ARGUMENT"),
        ({"nonsense": 1}, "INVALID_ARGUMENT"),
    ],
)
def test_a_rejected_switch_uses_the_right_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: dict[str, object], code: str
) -> None:
    monkeypatch.delenv("MINIHNS_MODEL_TEST_UNSET_KEY", raising=False)
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        response = client.post(f"/sessions/{session_id}/model", headers=_headers(), json=body)

        assert response.status_code == 400, response.text
        assert response.json()["error"]["code"] == code
    finally:
        client.close()
        _stop(process)


def test_a_failed_switch_keeps_the_old_model(tmp_path: Path) -> None:
    """失败不改状态：下一条消息的 `model/request` 仍是切换前的 mock 与 fixture。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        rejected = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"provider": "unknown-provider"},
        )
        assert rejected.status_code == 400
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
        )
        _wait_until_idle(client, session_id)

        request = _requests(tmp_path / "sessions" / f"{session_id}.jsonl")[0]
        assert request["provider"] == "mock"
        assert request["fixture"] == str(fixture)
    finally:
        client.close()
        _stop(process)


def test_a_missing_or_ended_session_is_404(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        missing = client.post("/sessions/" + "0" * 32 + "/model", headers=_headers(), json={})
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "SESSION_NOT_FOUND"

        session_id = _create_session(client, workspace, fixture)
        closed = client.delete(f"/sessions/{session_id}", headers=_headers())
        assert closed.status_code == 200
        ended = client.post(f"/sessions/{session_id}/model", headers=_headers(), json={})
        assert ended.status_code == 404
        assert ended.json()["error"]["code"] == "SESSION_NOT_FOUND"
    finally:
        client.close()
        _stop(process)


def test_the_next_turn_uses_the_new_selection(tmp_path: Path) -> None:
    """切换在轮边界生效：下一条消息的 `model/request` 用新窗口，切换本身不落记录。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        before = client.get(f"/sessions/{session_id}", headers=_headers()).json()["last_seq"]
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"window": 64000, "reserve": 1000},
        )
        assert switched.status_code == 200, switched.text
        after = client.get(f"/sessions/{session_id}", headers=_headers()).json()["last_seq"]
        assert after == before

        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
        )
        _wait_until_idle(client, session_id)

        request = _requests(tmp_path / "sessions" / f"{session_id}.jsonl")[0]
        assert request["window"] == 64000
        assert request["reserve"] == 1000
        assert request["provider"] == "mock"
    finally:
        client.close()
        _stop(process)


def test_two_switches_in_a_row_take_the_last(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        for window in (64000, 32000):
            response = client.post(
                f"/sessions/{session_id}/model", headers=_headers(), json={"window": window}
            )
            assert response.status_code == 200, response.text

        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
        )
        _wait_until_idle(client, session_id)

        request = _requests(tmp_path / "sessions" / f"{session_id}.jsonl")[0]
        assert request["window"] == 32000
    finally:
        client.close()
        _stop(process)


def test_a_switch_during_a_running_turn_does_not_touch_it(tmp_path: Path) -> None:
    """运行中切换不打断当前轮：该轮全部 `model/request` 仍是旧选择，下一轮才是新值。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    client, process = _start(tmp_path, "--allow-auto-approval")
    try:
        session_id = _create_session(client, workspace, fixture, approval="auto")
        log = tmp_path / "sessions" / f"{session_id}.jsonl"
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一句"}
        )
        _wait_for_log(log, '"tool/call"')

        switched = client.post(
            f"/sessions/{session_id}/model", headers=_headers(), json={"window": 32000}
        )
        assert switched.status_code == 200, switched.text
        _wait_until_idle(client, session_id)

        assert [payload["window"] for payload in _requests(log)] == [128000, 128000]
        assert all(payload["provider"] == "mock" for payload in _requests(log))
        assert any(entry["type"] == "turn/end" for entry in _entries(log))

        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第二句"}
        )
        _wait_until_idle(client, session_id)
        windows = [payload["window"] for payload in _requests(log)]
        assert windows[:2] == [128000, 128000]
        assert all(window == 32000 for window in windows[2:])
    finally:
        client.close()
        _stop(process)


def _answers(log: Path) -> list[str]:
    return [
        str(entry["payload"]["content"])
        for entry in _entries(log)
        if entry["type"] == "model/response"
    ]


def test_switching_the_mock_fixture_changes_who_answers(tmp_path: Path) -> None:
    """mock 切换是重建 provider：下一条消息的回答来自新 fixture，不只是改了字段。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture_a = _mock_fixture(tmp_path, "a.json")
    fixture_b = tmp_path / "b.json"
    fixture_b.write_text(
        json.dumps([{"content": "B 的回答", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture_a)
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
        )
        _wait_until_idle(client, session_id)

        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"provider": "mock", "fixture": str(fixture_b)},
        )
        assert switched.status_code == 200, switched.text
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "再来"}
        )
        _wait_until_idle(client, session_id)

        log = tmp_path / "sessions" / f"{session_id}.jsonl"
        assert _answers(log) == ["好", "B 的回答"]
        assert [payload["fixture"] for payload in _requests(log)] == [
            str(fixture_a),
            str(fixture_b),
        ]
    finally:
        client.close()
        _stop(process)


def test_resume_after_a_restart_keeps_the_last_selection(tmp_path: Path) -> None:
    """跨重启恢复取最后一条带 `provider` 的请求，而不是 `session/start` 的创建值。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture_a = _mock_fixture(tmp_path, "a.json")
    fixture_b = tmp_path / "b.json"
    fixture_b.write_text(
        json.dumps([{"content": "B 的回答", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    session_id: str
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture_a)
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"provider": "mock", "fixture": str(fixture_b)},
        )
        assert switched.status_code == 200, switched.text
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
        )
        _wait_until_idle(client, session_id)
    finally:
        client.close()
        _stop(process)

    client, process = _start(tmp_path)
    try:
        resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
        assert resumed.status_code == 200, resumed.text
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "重启后"}
        )
        _wait_until_idle(client, session_id)

        log = tmp_path / "sessions" / f"{session_id}.jsonl"
        assert _answers(log)[-1] == "B 的回答"
        assert _requests(log)[-1]["fixture"] == str(fixture_b)
    finally:
        client.close()
        _stop(process)


def test_the_new_window_drives_the_compaction_line(tmp_path: Path) -> None:
    """窗口随选择：切到 2000 后下一轮的触发线按新值算，于是真的压一次（ADR-0066）。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "a.md").write_text("内容", encoding="utf-8")
    fixture = tmp_path / "big.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": letter * 4000,
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": f"c{index}", "name": "read", "arguments": {"file_path": "a.md"}}
                    ],
                }
                for index, letter in enumerate("abc", start=1)
            ]
            + [
                {"content": "摘要", "finish_reason": "stop"},
                {"content": "收尾", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"window": 4000, "reserve": 100},
        )
        assert switched.status_code == 200, switched.text
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"}
        )
        _wait_until_idle(client, session_id)

        log = tmp_path / "sessions" / f"{session_id}.jsonl"
        types = [entry["type"] for entry in _entries(log)]
        assert "compaction/summary" in types
        assert "error/context" not in types
        assert {payload["window"] for payload in _requests(log)} == {4000}
    finally:
        client.close()
        _stop(process)


def test_a_window_that_cannot_fit_ends_the_step_with_context_overflow(tmp_path: Path) -> None:
    """小窗口装不下时按新预算报溢出：`error/context` 三个数是新值，该步不调模型。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"window": 2000, "reserve": 100},
        )
        assert switched.status_code == 200, switched.text
        client.post(
            f"/sessions/{session_id}/messages",
            headers=_headers(),
            json={"content": "y" * 20000},
        )
        _wait_until_idle(client, session_id)

        log = tmp_path / "sessions" / f"{session_id}.jsonl"
        entries = [
            entry
            for entry in _entries(log)
            # 内置技能在会话开头注入一条 `skill-catalog` 消息，不是这一步的事件。
            if not (
                entry["type"] == "user/message"
                and entry["payload"].get("source") == "skill-catalog"
            )
        ]
        # 溢出只停这一步：轮正常收尾，会话仍可用（ADR-0019），所以没有 `session/end`。
        assert [entry["type"] for entry in entries][-4:] == [
            "step/start",
            "error/context",
            "step/end",
            "turn/end",
        ]
        detail = next(
            entry["payload"]["detail"] for entry in entries if entry["type"] == "error/context"
        )
        assert "压力预算 1900" in detail
        # 触发线取 `min(W*0.8, W-O-65536)`：窗口小于头部预留时是 0（每次都尝试压缩）。
        assert "触发线 0" in detail
        assert _requests(log) == []
        assert not any(entry["type"] == "model/response" for entry in entries)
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


# --- composer-attachments-vision：会话内切换 vision 与 resume 恢复 ---


def _two_turn_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "two-turns.json"
    fixture.write_text(
        json.dumps(
            [{"content": "一", "finish_reason": "stop"}, {"content": "二", "finish_reason": "stop"}]
        ),
        encoding="utf-8",
    )
    return fixture


def test_the_switched_vision_reaches_the_next_request(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _two_turn_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一句"}
        )
        _wait_until_idle(client, session_id)

        switched = client.post(
            f"/sessions/{session_id}/model", headers=_headers(), json={"vision": True}
        )
        assert switched.status_code == 200, switched.text
        assert switched.json()["selection"]["vision"] is True

        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第二句"}
        )
        _wait_until_idle(client, session_id)

        requests = _requests(tmp_path / "sessions" / f"{session_id}.jsonl")
        assert [payload["vision"] for payload in requests] == [False, True]
    finally:
        client.close()
        _stop(process)


def test_resume_restores_vision_from_the_last_request(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _two_turn_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture, vision=True)
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一句"}
        )
        _wait_until_idle(client, session_id)
        closed = client.delete(f"/sessions/{session_id}", headers=_headers())
        assert closed.status_code == 200

        resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
        assert resumed.status_code == 200, resumed.text
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第二句"}
        )
        _wait_until_idle(client, session_id)

        requests = _requests(tmp_path / "sessions" / f"{session_id}.jsonl")
        assert [payload["vision"] for payload in requests] == [True, True]
    finally:
        client.close()
        _stop(process)


# --- model-reasoning-effort：会话内切换强度、显式降级与跨重启保留 ---


def test_the_switched_effort_reaches_the_next_request(tmp_path: Path) -> None:
    """强度与模型同一口径：写在每一条 `model/request` 上，切换本身不落记录。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _two_turn_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一句"}
        )
        _wait_until_idle(client, session_id)

        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"reasoning_effort": "low"},
        )
        assert switched.status_code == 200, switched.text
        assert switched.json()["selection"]["reasoning_effort"] == "low"
        assert switched.json()["degraded"] is None

        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第二句"}
        )
        _wait_until_idle(client, session_id)

        requests = _requests(tmp_path / "sessions" / f"{session_id}.jsonl")
        assert [payload["reasoning_effort"] for payload in requests] == ["high", "low"]
    finally:
        client.close()
        _stop(process)


def test_an_unsupported_level_is_degraded_and_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """模型不支持这一档：不 400，落到它的默认档，并在响应里显式说明降级。"""
    monkeypatch.setenv("MINIHNS_MODEL_EFFORT_KEY", "test-key-not-a-real-secret")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        # openai 的逐模型可用性端点不返回：保守只承诺 low / high，`max` 必须降级。
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={
                "provider": "openai",
                "model": "gpt-5",
                "api_key_env": "MINIHNS_MODEL_EFFORT_KEY",
                "reasoning_effort": "max",
            },
        )

        assert switched.status_code == 200, switched.text
        body = switched.json()
        assert body["selection"]["reasoning_effort"] == "high"
        assert body["degraded"] == {"requested": "max", "applied": "high"}
    finally:
        client.close()
        _stop(process)


def test_a_level_outside_the_vocabulary_is_an_argument_error(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        rejected = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"reasoning_effort": "ultra"},
        )
        assert rejected.status_code == 400
        assert rejected.json()["error"]["code"] == "INVALID_ARGUMENT"
    finally:
        client.close()
        _stop(process)


def test_a_restart_keeps_the_effort_from_the_last_request(tmp_path: Path) -> None:
    """跨重启：强度取最后一条 `model/request`，不回落到 `session/start` 的创建值。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _two_turn_fixture(tmp_path)
    session_id: str
    client, process = _start(tmp_path)
    try:
        session_id = _create_session(client, workspace, fixture)
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"reasoning_effort": "max"},
        )
        assert switched.status_code == 200, switched.text
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一句"}
        )
        _wait_until_idle(client, session_id)
    finally:
        client.close()
        _stop(process)

    client, process = _start(tmp_path)
    try:
        resumed = client.post(f"/sessions/{session_id}/resume", headers=_headers())
        assert resumed.status_code == 200, resumed.text
        client.post(
            f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "重启后"}
        )
        _wait_until_idle(client, session_id)

        requests = _requests(tmp_path / "sessions" / f"{session_id}.jsonl")
        assert [payload["reasoning_effort"] for payload in requests] == ["max", "max"]
    finally:
        client.close()
        _stop(process)
