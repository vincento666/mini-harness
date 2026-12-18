"""seam ①（内核纯函数）：调度运行时的四个判据。

假时钟推进，不真等；执行器用可阻塞的假 runner，判据钉「跑了几次、记了什么、谁被跳过」。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from mini_harness.schedule.model import Permissions, ScheduledTask, build_task
from mini_harness.schedule.runtime import (
    RunResult,
    Scheduler,
)
from mini_harness.schedule.store import ScheduleStore

UTC = UTC


class FakeClock:
    def __init__(self, moment: str) -> None:
        self.moment = datetime.fromisoformat(moment)

    def __call__(self) -> datetime:
        return self.moment

    def advance(self, **kwargs: float) -> None:
        self.moment += timedelta(**kwargs)


@dataclass
class FakeRunner:
    """默认成功；`block` 给了 event 就等到它被 set（模拟上一轮还没结束）。"""

    result: RunResult | None = None
    block: asyncio.Event | None = None
    calls: int = 0

    async def __call__(self, task: ScheduledTask) -> RunResult:
        self.calls += 1
        if self.block is not None:
            await self.block.wait()
        return self.result or RunResult.success(f"s{self.calls}")


def task_at(
    clock: FakeClock,
    *,
    kind: str = "cron",
    expression: str = "0 9 * * *",
    timezone_name: str = "UTC",
    last_slot: str | None = "2026-12-17T09:00:00+00:00",
    enabled: bool = True,
) -> ScheduledTask:
    task = build_task(
        name="每日简报",
        prompt="汇总",
        kind=kind,
        expression=expression,
        timezone_name=timezone_name,
        workspace="/w",
        provider_id="p",
        permissions=Permissions(),
        now=clock(),
    )
    task.last_slot = last_slot
    task.enabled = enabled
    return task


def scheduler_with(tmp_path: Path, clock: FakeClock, runner: FakeRunner) -> Scheduler:
    store = ScheduleStore(tmp_path / "schedules.json")
    return Scheduler(store=store, runner=runner, clock=clock)


class TestDueAndCatchUp:
    async def test_first_observation_does_not_run(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T08:00:00+00:00")
        runner = FakeRunner()
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock, last_slot=None)
        scheduler.add(task)
        await scheduler.tick()
        assert runner.calls == 0
        assert task.last_slot == "2026-12-18T08:00:00+00:00"

    async def test_due_runs_once(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        runner = FakeRunner()
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock)
        scheduler.add(task)
        await scheduler.tick()
        assert runner.calls == 1
        assert task.last_run is not None
        assert task.last_run.result == "success"
        assert task.last_run.session_id == "s1"
        assert task.last_slot == "2026-12-18T09:00:10+00:00"

    async def test_missed_days_run_once_only(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T12:00:00+00:00")
        runner = FakeRunner()
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock, last_slot="2026-12-15T09:00:00+00:00")
        scheduler.add(task)
        await scheduler.tick()
        assert runner.calls == 1
        assert scheduler.next_run_at(task) == "2026-12-19T09:00:00+00:00"

    async def test_missed_intervals_run_once_only(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T12:00:00+00:00")
        runner = FakeRunner()
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(
            clock, kind="interval", expression="15m", last_slot="2026-12-18T09:00:00+00:00"
        )
        scheduler.add(task)
        await scheduler.tick()
        assert runner.calls == 1
        assert scheduler.next_run_at(task) == "2026-12-18T12:15:00+00:00"

    async def test_not_due_does_not_run(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T08:59:00+00:00")
        runner = FakeRunner()
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock)
        scheduler.add(task)
        await scheduler.tick()
        assert runner.calls == 0

    async def test_next_run_at_returns_none_for_bad_task(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        scheduler = scheduler_with(tmp_path, clock, FakeRunner())
        task = task_at(clock)
        task.timezone = "Mars/Olympus"
        assert scheduler.next_run_at(task) is None


