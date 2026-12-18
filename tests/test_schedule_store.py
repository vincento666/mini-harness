"""seam ①（内核纯函数）：定时任务定义的落盘与恢复。

判据钉「值」：读回的字段、坏文件的降级、权限位、缺省值。
"""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

import pytest

from mini_harness.schedule.store import (
    LastRun,
    Permissions,
    ScheduledTask,
    ScheduleStore,
)

TASK = ScheduledTask(
    id="abc123",
    name="每日简报",
    prompt="汇总今天的变更",
    kind="cron",
    expression="0 9 * * *",
    timezone="Asia/Shanghai",
    workspace="/tmp/ws",
    provider_id="p1",
    permissions=Permissions(danger_full_access=True, auto_approval=True, network=True),
    created_at="2026-12-18T00:00:00+00:00",
    last_slot="2026-12-18T01:00:00+00:00",
    last_run=LastRun(at="2026-12-18T01:00:05+00:00", result="success", reason="", session_id="s1"),
    consecutive_failures=2,
    paused_reason="连续失败",
)


def store_at(tmp_path: Path) -> ScheduleStore:
    return ScheduleStore(tmp_path / "schedules.json")


class TestRoundTrip:
    def test_all_fields_survive(self, tmp_path: Path) -> None:
        store = store_at(tmp_path)
        store.save([TASK])
        tasks, error = store.load()
        assert error is None
        assert tasks == (TASK,)

    def test_defaults_for_minimal_record(self, tmp_path: Path) -> None:
        path = tmp_path / "schedules.json"
        path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "tasks": [
                        {
                            "id": "t1",
                            "kind": "interval",
                            "prompt": "hi",
                            "expression": "15m",
                            "timezone": "UTC",
                            "workspace": "/w",
                            "provider_id": "p",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        tasks, error = ScheduleStore(path).load()
        assert error is None
        assert tasks[0].name == "t1"
        assert tasks[0].enabled is True
        assert tasks[0].permissions == Permissions()
        assert tasks[0].last_run is None
        assert tasks[0].consecutive_failures == 0

    def test_missing_file_is_empty(self, tmp_path: Path) -> None:
        assert store_at(tmp_path).load() == ((), None)

    def test_empty_provider_id_is_kept(self, tmp_path: Path) -> None:
        """空串是「跟随宿主默认 provider」，不能当成坏记录丢掉。"""
        store = store_at(tmp_path)
        task = ScheduledTask(
            id="t1",
            name="n",
            prompt="p",
            kind="cron",
            expression="0 9 * * *",
            timezone="UTC",
            workspace="/w",
            provider_id="",
        )
        store.save([task])
        tasks, error = store.load()
        assert error is None
        assert [item.provider_id for item in tasks] == [""]

    def test_for_environ_honours_config_dir(self, tmp_path: Path) -> None:
        store = ScheduleStore.for_environ({"MINIHNS_CONFIG_DIR": str(tmp_path)})
        assert store.path == tmp_path / "schedules.json"


class TestBadFile:
    def test_corrupt_json_degrades_with_reason(self, tmp_path: Path) -> None:
        store = store_at(tmp_path)
        store.path.write_text("{not json", encoding="utf-8")
        tasks, error = store.load()
        assert tasks == ()
        assert error is not None and "schedules.json" in error

    def test_non_object_degrades(self, tmp_path: Path) -> None:
        store = store_at(tmp_path)
        store.path.write_text("[]", encoding="utf-8")
        assert store.load()[0] == ()

    def test_missing_tasks_array_degrades(self, tmp_path: Path) -> None:
        store = store_at(tmp_path)
        store.path.write_text('{"version": 1}', encoding="utf-8")
        tasks, error = store.load()
        assert tasks == () and error is not None

    def test_one_bad_record_drops_only_itself(self, tmp_path: Path) -> None:
        store = store_at(tmp_path)
        store.save([TASK])
        raw = json.loads(store.path.read_text(encoding="utf-8"))
        raw["tasks"].append({"id": "broken", "kind": "heartbeat"})
        store.path.write_text(json.dumps(raw), encoding="utf-8")
        tasks, error = store.load()
        assert [task.id for task in tasks] == ["abc123"]
        assert error == "定时任务文件里有 1 条读不出的记录"

    def test_optional_fields_of_wrong_shape_degrade(self, tmp_path: Path) -> None:
        path = tmp_path / "schedules.json"
        base = {
            "id": "t1",
            "kind": "cron",
            "prompt": "p",
            "expression": "0 9 * * *",
            "timezone": "UTC",
            "workspace": "/w",
            "provider_id": "",
        }
        path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "tasks": [
                        {
                            **base,
                            "permissions": [],
                            "last_run": "nope",
                            "consecutive_failures": -1,
                        },
                        {
                            **base,
                            "id": "t2",
                            "last_run": {"at": "2026-12-18T00:00:00+00:00", "result": "boom"},
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )
        tasks, error = ScheduleStore(path).load()
        assert error is None
        assert [item.id for item in tasks] == ["t1", "t2"]
        assert tasks[0].permissions == Permissions()
        assert tasks[0].last_run is None
        assert tasks[0].consecutive_failures == 0
        assert tasks[1].last_run is None

    def test_chmod_failure_is_tolerated(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def boom(self: Path, mode: int) -> None:
            raise OSError("no chmod here")

        monkeypatch.setattr(Path, "chmod", boom)
        store = store_at(tmp_path)
        store.save([TASK])
        assert store.load()[0] == (TASK,)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 不按 POSIX 权限位判")
class TestPermissions:
    def test_file_is_0600_and_dir_is_0700(self, tmp_path: Path) -> None:
        root = tmp_path / "conf"
        store = ScheduleStore(root / "schedules.json")
        store.save([TASK])
        assert stat.S_IMODE(store.path.stat().st_mode) == 0o600
        assert stat.S_IMODE(root.stat().st_mode) == 0o700
