"""seam ②：定时任务的宿主侧执行器与任务校验。

判据钉「值」：任务定义 → 会话（工作区 / provider / trigger），以及校验失败时一条都不落。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import mini_harness.cli.schedules as schedules_module
from mini_harness.cli.schedules import (
    run_task,
)
from mini_harness.events import read_events
from mini_harness.schedule.model import ScheduledTask
from mini_harness.schedule.runtime import RunResult
from mini_harness.session.assembly import AssemblyRequest, Failure
from mini_harness.session.host import SESSION_ENDED, HostState, create_session

ENVIRON = {"MINIHNS_CONFIG_DIR": "/nonexistent"}


def state_at(tmp_path: Path) -> HostState:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    return HostState(
        defaults=AssemblyRequest(
            provider="mock",
            fixture=str(fixture),
            session_dir=str(tmp_path / "sessions"),
        )
    )


def body_at(tmp_path: Path, **overrides: object) -> dict[str, object]:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    return {
        "name": "每日简报",
        "prompt": "汇总今天的变更",
        "kind": "cron",
        "expression": "0 9 * * *",
        "timezone": "Asia/Shanghai",
        "workspace": str(workspace),
        "provider_id": "",
        **overrides,
    }


def stored_task(tmp_path: Path) -> ScheduledTask:
    return ScheduledTask(
        id="t1",
        name="每日简报",
        prompt="汇总今天的变更",
        kind="cron",
        expression="0 9 * * *",
        timezone="Asia/Shanghai",
        workspace=str(tmp_path / "ws"),
        provider_id="",
    )


class TestRunTask:
    async def test_runs_a_fresh_session_with_trigger(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = stored_task(tmp_path)
        (tmp_path / "ws").mkdir()
        result = await run_task(state, ENVIRON, task)
        assert isinstance(result, RunResult)
        assert result.result == "success"
        assert result.session_id != ""
        handle = state.sessions[result.session_id]
        assert handle.status == SESSION_ENDED
        events = read_events(handle.log.path)
        assert not hasattr(events, "reason")
        user = [
            event
            for event in events
            if event.type == "user/message" and event.payload.get("content") == task.prompt
        ]
        assert user[0].payload["trigger"] == {"kind": "schedule", "id": "t1"}
        assert [event.type for event in events].count("session/end") == 1

    async def test_missing_provider_is_a_failure(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = stored_task(tmp_path)
        task.provider_id = "nope"
        result = await run_task(state, ENVIRON, task)
        assert result.result == "failure"
        assert result.reason == "INVALID_ARGUMENT"
        assert state.sessions == {}

    async def test_fixed_workspace_blocks_other_workspaces(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        state.fixed_workspace = tmp_path / "other"
        task = stored_task(tmp_path)
        result = await run_task(state, ENVIRON, task)
        assert result.result == "failure"
        assert result.reason == "INVALID_ARGUMENT"


class TestRunTaskProvider:
    async def test_provider_comes_from_the_task(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        (tmp_path / "ws").mkdir()
        task = stored_task(tmp_path)
        task.provider_id = "p1"
        result = await run_task(state, providers_at(tmp_path), task)
        assert result.result == "success"
        assert result.session_id != ""

    async def test_session_quota_is_a_failure(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        (tmp_path / "ws").mkdir()
        for _ in range(4):
            assert not isinstance(create_session(state, state.defaults, {}), Failure)
        result = await run_task(state, ENVIRON, stored_task(tmp_path))
        assert result.result == "failure"
        assert result.reason == "TOO_MANY_SESSIONS"

    async def test_non_ok_stop_reason_is_a_failure(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        state = state_at(tmp_path)
        (tmp_path / "ws").mkdir()
        task = stored_task(tmp_path)
        monkeypatch.setattr(
            schedules_module, "_stop_reason", lambda handle: "CONTEXT_WINDOW_EXCEEDED"
        )
        result = await run_task(state, ENVIRON, task)
        assert result.result == "failure"
        assert result.reason == "CONTEXT_WINDOW_EXCEEDED"


def providers_at(
    tmp_path: Path,
    *,
    provider: str = "mock",
    base_url: str = "http://127.0.0.1:9/v1",
    model: str = "m",
) -> dict[str, str]:
    """写一份 providers.json 并把配置目录指过去（与宿主同一种文件形状）。"""
    conf = tmp_path / "conf"
    conf.mkdir(exist_ok=True)
    (conf / "providers.json").write_text(
        json.dumps(
            {
                "version": 1,
                "default_id": "p1",
                "providers": [
                    {
                        "id": "p1",
                        "mode": "custom",
                        "preset": "",
                        "provider": provider,
                        "base_url": base_url,
                        "model": model,
                        "proxy": "",
                        "token": "tk",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return {"MINIHNS_CONFIG_DIR": str(conf)}
