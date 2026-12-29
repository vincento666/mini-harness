"""seam ①（内核纯函数）：定时任务的落盘与恢复。

判据钉「值」：读回的字段、坏文件的降级、权限位。
"""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

import pytest

from mini_harness.schedule.model import LastRun, Permissions, ScheduledTask
from mini_harness.schedule.store import ScheduleStore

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
    last_run=LastRun(at="2026-12-18T01:00:05+00:00", result="success", session_id="s1"),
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

    def test_missing_file_is_empty(self, tmp_path: Path) -> None:
        assert store_at(tmp_path).load() == ((), None)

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


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 不按 POSIX 权限位判")
class TestPermissions:
    def test_file_is_0600_and_dir_is_0700(self, tmp_path: Path) -> None:
        root = tmp_path / "conf"
        store = ScheduleStore(root / "schedules.json")
        store.save([TASK])
        assert stat.S_IMODE(store.path.stat().st_mode) == 0o600
        assert stat.S_IMODE(root.stat().st_mode) == 0o700

    def test_chmod_failure_is_tolerated(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def boom(self: Path, mode: int) -> None:
            raise OSError("no chmod here")

        monkeypatch.setattr(Path, "chmod", boom)
        store = store_at(tmp_path)
        store.save([TASK])
        assert store.load()[0] == (TASK,)
