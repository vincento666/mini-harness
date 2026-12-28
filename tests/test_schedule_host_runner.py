"""seam ②：定时任务的宿主侧执行器与任务校验。

判据钉「值」：任务定义 → 会话（工作区 / provider / trigger），以及校验失败时一条都不落。
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

import mini_harness.cli.schedules as schedules_module
from mini_harness.cli.schedules import (
    patch_task,
    permissions_of,
    run_task,
    task_from_body,
    task_view,
)
from mini_harness.events import read_events
from mini_harness.schedule.model import Permissions, ScheduledTask
from mini_harness.schedule.runtime import RunResult, Scheduler
from mini_harness.schedule.store import ScheduleStore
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


class TestTaskFromBody:
    def test_happy_path(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = task_from_body(state, ENVIRON, body_at(tmp_path))
        assert not isinstance(task, Failure)
        assert task.kind == "cron" and task.expression == "0 9 * * *"
        assert task.permissions == Permissions()
        assert task.enabled is True
        assert task.last_slot is not None
        assert task.id != ""

    def test_not_enabled_at_creation(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = task_from_body(state, ENVIRON, body_at(tmp_path, enabled=False))
        assert not isinstance(task, Failure)
        assert task.enabled is False

    @pytest.mark.parametrize(
        ("overrides", "needle"),
        [
            ({"name": "  "}, "name 不能为空"),
            ({"expression": "bad"}, "cron 要五个字段"),
            ({"timezone": "Mars/Olympus"}, "不认识的时区"),
            ({"workspace": "relative"}, "绝对路径"),
            ({"workspace": os.path.abspath("/definitely/not/here")}, "不存在"),
            ({"kind": "heartbeat"}, "不认识的表达式类型"),
        ],
    )
    def test_rejects_bad_values(
        self, tmp_path: Path, overrides: dict[str, object], needle: str
    ) -> None:
        state = state_at(tmp_path)
        result = task_from_body(state, ENVIRON, body_at(tmp_path, **overrides))
        assert isinstance(result, Failure)
        assert needle in result.detail

    def test_rejects_unknown_field(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = task_from_body(state, ENVIRON, body_at(tmp_path, cwd="/tmp"))
        assert isinstance(result, Failure)
        assert "cwd" in result.detail

    def test_danger_needs_host_flag(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = task_from_body(
            state, ENVIRON, body_at(tmp_path, permissions={"danger_full_access": True})
        )
        assert isinstance(result, Failure)
        assert "--allow-danger-full-access" in result.detail

    def test_auto_approval_needs_host_flag(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = task_from_body(
            state, ENVIRON, body_at(tmp_path, permissions={"auto_approval": True})
        )
        assert isinstance(result, Failure)
        assert "--allow-auto-approval" in result.detail

    def test_network_is_explicit(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = task_from_body(state, ENVIRON, body_at(tmp_path, permissions={"network": True}))
        assert not isinstance(task, Failure)
        assert task.permissions.network is True


class TestTaskValidationEdges:
    def test_missing_field(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        body = body_at(tmp_path)
        body.pop("prompt")
        result = task_from_body(state, ENVIRON, body)
        assert isinstance(result, Failure)
        assert "缺少字段：prompt" in result.detail

    def test_non_string_field(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = task_from_body(state, ENVIRON, body_at(tmp_path, name=5))
        assert isinstance(result, Failure)
        assert "name 必须是字符串" in result.detail

    def test_non_bool_enabled(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = task_from_body(state, ENVIRON, body_at(tmp_path, enabled="yes"))
        assert isinstance(result, Failure)
        assert "enabled 必须是布尔值" in result.detail

    def test_fixed_workspace_must_match(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        state.fixed_workspace = tmp_path / "fixed"
        result = task_from_body(state, ENVIRON, body_at(tmp_path))
        assert isinstance(result, Failure)
        assert "启动期固定" in result.detail

    def test_provider_without_model_is_rejected(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        environ = providers_at(tmp_path, model="")
        result = task_from_body(state, environ, body_at(tmp_path, provider_id="p1"))
        assert isinstance(result, Failure)
        assert "还没有默认模型" in result.detail

    def test_permissions_shape(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        for value, needle in (
            ([], "permissions 必须是对象"),
            ({"read_only": True}, "不认识的键"),
            ({"network": "yes"}, "必须是布尔值"),
        ):
            result = permissions_of(value, state)
            assert isinstance(result, Failure)
            assert needle in result.detail


class TestPatch:
    def test_toggle_and_reset_after_pause(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = stored_task(tmp_path)
        task.enabled = False
        task.paused_reason = "连续失败 3 次：PROVIDER_ERROR"
        task.consecutive_failures = 3
        failure = patch_task(state, ENVIRON, task, {"enabled": True})
        assert failure is None
        assert task.enabled is True
        assert task.paused_reason is None
        assert task.consecutive_failures == 0

    def test_reschedule_reanchors_last_slot(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = stored_task(tmp_path)
        task.last_slot = "2026-01-01T00:00:00+00:00"
        failure = patch_task(state, ENVIRON, task, {"expression": "*/30 * * * *"})
        assert failure is None
        assert task.expression == "*/30 * * * *"
        assert task.last_slot != "2026-01-01T00:00:00+00:00"
        assert datetime.fromisoformat(str(task.last_slot)) > datetime(2026, 1, 2, tzinfo=UTC)

    def test_bad_patch_changes_nothing(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = stored_task(tmp_path)
        failure = patch_task(state, ENVIRON, task, {"expression": "bad", "name": "改名"})
        assert isinstance(failure, Failure)
        assert task.expression == "0 9 * * *"
        assert task.name == "每日简报"

    def test_empty_patch_is_rejected(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = stored_task(tmp_path)
        assert isinstance(patch_task(state, ENVIRON, task, {}), Failure)


class TestPatchEdges:
    def test_permissions_and_workspace_are_updated(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        task = stored_task(tmp_path)
        other = tmp_path / "ws2"
        other.mkdir()
        failure = patch_task(
            state, ENVIRON, task, {"permissions": {"network": True}, "workspace": str(other)}
        )
        assert failure is None
        assert task.permissions.network is True
        assert task.workspace == str(other)

    def test_unknown_field(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        assert isinstance(patch_task(state, ENVIRON, stored_task(tmp_path), {"cwd": "/t"}), Failure)

    def test_non_string_field(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = patch_task(state, ENVIRON, stored_task(tmp_path), {"name": 7})
        assert isinstance(result, Failure) and "必须是字符串" in result.detail

    def test_empty_name(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = patch_task(state, ENVIRON, stored_task(tmp_path), {"name": " "})
        assert isinstance(result, Failure) and "name 不能为空" in result.detail

    def test_non_bool_enabled(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = patch_task(state, ENVIRON, stored_task(tmp_path), {"enabled": 1})
        assert isinstance(result, Failure) and "enabled 必须是布尔值" in result.detail

    def test_bad_permissions(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = patch_task(
            state, ENVIRON, stored_task(tmp_path), {"permissions": {"auto_approval": True}}
        )
        assert isinstance(result, Failure) and "--allow-auto-approval" in result.detail

    def test_bad_workspace(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = patch_task(state, ENVIRON, stored_task(tmp_path), {"workspace": "relative"})
        assert isinstance(result, Failure) and "绝对路径" in result.detail

    def test_bad_provider(self, tmp_path: Path) -> None:
        state = state_at(tmp_path)
        result = patch_task(state, ENVIRON, stored_task(tmp_path), {"provider_id": "nope"})
        assert isinstance(result, Failure) and "没有 provider nope" in result.detail


class TestPatchClearsPause:
    def test_name_only_patch_clears_failures_and_reason(self, tmp_path: Path) -> None:
        """host-api spec：成功 PATCH 一律清零，不要求同时改表达式或重新启用。"""
        state = state_at(tmp_path)
        task = stored_task(tmp_path)
        task.enabled = False
        task.consecutive_failures = 3
        task.paused_reason = "连续失败 3 次：PROVIDER_ERROR"
        failure = patch_task(state, ENVIRON, task, {"name": "换个名字"})
        assert failure is None
        assert task.name == "换个名字"
        assert task.consecutive_failures == 0
        assert task.paused_reason is None
        # 只改名字不自动重启：启停是独立动作。
        assert task.enabled is False


class TestView:
    def test_view_carries_next_run_and_last_result(self, tmp_path: Path) -> None:

        async def runner(task: ScheduledTask) -> RunResult:
            return RunResult.success("s")

        scheduler = Scheduler(
            store=ScheduleStore(tmp_path / "schedules.json"),
            runner=runner,
            clock=lambda: datetime(2026, 12, 18, 0, 0, tzinfo=UTC),
        )
        task = stored_task(tmp_path)
        view = task_view(scheduler, task)
        assert view["id"] == "t1"
        assert view["permissions"] == {
            "danger_full_access": False,
            "auto_approval": False,
            "network": False,
        }
        assert view["last_run"] is None
        assert view["next_run_at"] == "2026-12-18T01:00:00+00:00"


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
