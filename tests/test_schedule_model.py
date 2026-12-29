"""seam ①（内核纯函数）：任务模型的形状、记录解析与新任务构造。

判据钉「值」：缺省值、坏记录只丢自己、`build_task` 的锚点与校验。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from mini_harness.schedule.expressions import ScheduleError
from mini_harness.schedule.model import (
    LastRun,
    Permissions,
    ScheduledTask,
    build_task,
    task_of,
)

CLOCK = datetime(2026, 12, 18, 8, 0, tzinfo=UTC)


class TestPayload:
    def test_round_trip_keeps_every_field(self) -> None:
        task = ScheduledTask(
            id="abc123",
            name="每日简报",
            prompt="汇总",
            kind="cron",
            expression="0 9 * * *",
            timezone="Asia/Shanghai",
            workspace="/tmp/ws",
            provider_id="p1",
            permissions=Permissions(danger_full_access=True, auto_approval=True, network=True),
            created_at="2026-12-18T00:00:00+00:00",
            last_slot="2026-12-18T01:00:00+00:00",
            last_run=LastRun(at="2026-12-18T01:00:05+00:00", result="success", session_id="s1"),
            consecutive_failures=2,
            paused_reason="连续失败",
        )
        restored = task_of(json.loads(json.dumps(task.payload())))
        assert restored == task

    def test_defaults_for_minimal_record(self) -> None:
        task = task_of(
            {
                "id": "t1",
                "kind": "interval",
                "prompt": "hi",
                "expression": "15m",
                "timezone": "UTC",
                "workspace": "/w",
                "provider_id": "",
            }
        )
        assert task is not None
        assert task.name == "t1"
        assert task.enabled is True
        assert task.permissions == Permissions()
        assert task.last_run is None
        assert task.consecutive_failures == 0

    def test_empty_provider_id_is_kept(self) -> None:
        """空串是「跟随宿主默认 provider」，不能当成坏记录丢掉。"""
        task = task_of(
            {
                "id": "t1",
                "kind": "cron",
                "prompt": "p",
                "expression": "0 9 * * *",
                "timezone": "UTC",
                "workspace": "/w",
                "provider_id": "",
            }
        )
        assert task is not None and task.provider_id == ""

    def test_optional_fields_of_wrong_shape_degrade(self) -> None:
        first = task_of(
            {
                "id": "t1",
                "kind": "cron",
                "prompt": "p",
                "expression": "0 9 * * *",
                "timezone": "UTC",
                "workspace": "/w",
                "provider_id": "",
                "permissions": [],
                "last_run": "nope",
                "consecutive_failures": -1,
            }
        )
        second = task_of(
            {
                "id": "t2",
                "kind": "cron",
                "prompt": "p",
                "expression": "0 9 * * *",
                "timezone": "UTC",
                "workspace": "/w",
                "provider_id": "",
                "last_run": {"at": "2026-12-18T00:00:00+00:00", "result": "boom"},
            }
        )
        assert first is not None and second is not None
        assert first.permissions == Permissions()
        assert first.last_run is None
        assert first.consecutive_failures == 0
        assert second.last_run is None

    @pytest.mark.parametrize(
        "value",
        [
            "not-an-object",
            {},
            {"id": "t1", "kind": "heartbeat"},
            {"id": "t1", "kind": "cron", "prompt": "p", "expression": "", "timezone": "UTC"},
        ],
    )
    def test_broken_records_are_dropped(self, value: object) -> None:
        assert task_of(value) is None


class TestBuildTask:
    def test_anchors_on_now(self) -> None:
        task = build_task(
            name="每日简报",
            prompt="汇总",
            kind="cron",
            expression="0 9 * * *",
            timezone_name="Asia/Shanghai",
            workspace="/w",
            provider_id="",
            permissions=Permissions(),
            now=CLOCK,
        )
        assert task.id != ""
        assert task.created_at == "2026-12-18T08:00:00+00:00"
        assert task.last_slot == "2026-12-18T08:00:00+00:00"
        assert task.enabled is True

    @pytest.mark.parametrize(
        ("kind", "expression", "timezone_name"),
        [
            ("cron", "bad", "UTC"),
            ("interval", "5m", "Mars/Olympus"),
        ],
    )
    def test_rejects_bad_expression_and_timezone(
        self, kind: str, expression: str, timezone_name: str
    ) -> None:
        with pytest.raises(ScheduleError):
            build_task(
                name="x",
                prompt="p",
                kind=kind,
                expression=expression,
                timezone_name=timezone_name,
                workspace="/w",
                provider_id="",
                permissions=Permissions(),
                now=CLOCK,
            )
