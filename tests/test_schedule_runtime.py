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
    SKIP_OTHER_TASK,
    SKIP_SAME_TASK,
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
        await scheduler.wait_idle()
        assert runner.calls == 0
        assert task.last_slot == "2026-12-18T08:00:00+00:00"

    async def test_due_runs_once(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        runner = FakeRunner()
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock)
        scheduler.add(task)
        await scheduler.tick()
        await scheduler.wait_idle()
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
        await scheduler.wait_idle()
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
        await scheduler.wait_idle()
        assert runner.calls == 1
        assert scheduler.next_run_at(task) == "2026-12-18T12:15:00+00:00"

    async def test_not_due_does_not_run(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T08:59:00+00:00")
        runner = FakeRunner()
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock)
        scheduler.add(task)
        await scheduler.tick()
        await scheduler.wait_idle()
        assert runner.calls == 0

    async def test_next_run_at_returns_none_for_bad_task(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        scheduler = scheduler_with(tmp_path, clock, FakeRunner())
        task = task_at(clock)
        task.timezone = "Mars/Olympus"
        assert scheduler.next_run_at(task) is None


class TestBusy:
    async def test_same_task_skips_while_running(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        blocker = asyncio.Event()
        runner = FakeRunner(block=blocker)
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock, kind="interval", expression="1h")
        scheduler.add(task)
        await scheduler.tick()
        await asyncio.sleep(0)
        clock.advance(hours=1)
        await scheduler.tick()
        assert task.last_run is not None
        assert task.last_run.result == "skipped"
        assert task.last_run.reason == SKIP_SAME_TASK
        assert runner.calls == 1
        blocker.set()
        await scheduler.wait_idle()
        assert task.last_run.result == "success"
        assert task.consecutive_failures == 0

    async def test_other_task_skips_while_running(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        blocker = asyncio.Event()
        runner = FakeRunner(block=blocker)
        scheduler = scheduler_with(tmp_path, clock, runner)
        first = task_at(clock)
        second = task_at(clock)
        second.id = "second"
        scheduler.add(first)
        scheduler.add(second)
        await scheduler.tick()
        await asyncio.sleep(0)
        assert second.last_run is not None
        assert second.last_run.reason == SKIP_OTHER_TASK
        assert second.last_run.result == "skipped"
        assert runner.calls == 1
        blocker.set()
        await scheduler.wait_idle()

    async def test_skip_does_not_count_as_failure(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        blocker = asyncio.Event()
        runner = FakeRunner(block=blocker)
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock, kind="interval", expression="1h")
        scheduler.add(task)
        await scheduler.tick()
        await asyncio.sleep(0)
        clock.advance(hours=1)
        await scheduler.tick()
        assert task.consecutive_failures == 0
        assert task.enabled is True
        blocker.set()
        await scheduler.wait_idle()


class TestFailures:
    async def test_three_failures_pause_the_task(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        runner = FakeRunner(result=RunResult.failure("PROVIDER_ERROR", session_id="s1"))
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock)
        scheduler.add(task)
        for _ in range(3):
            await scheduler.tick()
            await scheduler.wait_idle()
            clock.advance(days=1)
        assert runner.calls == 3
        assert task.consecutive_failures == 3
        assert task.enabled is False
        assert task.paused_reason is not None and "连续失败 3 次" in task.paused_reason
        assert task.paused_reason.endswith("PROVIDER_ERROR")
        await scheduler.tick()
        await scheduler.wait_idle()
        assert runner.calls == 3

    async def test_success_resets_the_counter(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        runner = FakeRunner(result=RunResult.failure("NETWORK_ERROR"))
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock)
        scheduler.add(task)
        await scheduler.tick()
        await scheduler.wait_idle()
        clock.advance(days=1)
        await scheduler.tick()
        await scheduler.wait_idle()
        assert task.consecutive_failures == 2
        runner.result = None  # 下一次成功
        clock.advance(days=1)
        await scheduler.tick()
        await scheduler.wait_idle()
        assert task.consecutive_failures == 0
        assert task.paused_reason is None
        assert task.enabled is True

    async def test_runner_exception_is_a_failure(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")

        async def broken(task: ScheduledTask) -> RunResult:
            raise RuntimeError("boom")

        scheduler = Scheduler(
            store=ScheduleStore(tmp_path / "schedules.json"), runner=broken, clock=clock
        )
        task = task_at(clock)
        scheduler.add(task)
        await scheduler.tick()
        await scheduler.wait_idle()
        assert task.last_run is not None
        assert task.last_run.result == "failure"
        assert task.last_run.reason == "runner_error: RuntimeError"

    async def test_bad_timezone_pauses(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        runner = FakeRunner()
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock)
        task.timezone = "Mars/Olympus"
        scheduler.add(task)
        await scheduler.tick()
        assert task.enabled is False
        assert task.paused_reason is not None and "Mars/Olympus" in task.paused_reason
        assert runner.calls == 0

    async def test_enable_resets_pause(self, tmp_path: Path) -> None:
        clock = FakeClock("2026-12-18T09:00:10+00:00")
        runner = FakeRunner(result=RunResult.failure("X"))
        scheduler = scheduler_with(tmp_path, clock, runner)
        task = task_at(clock)
        scheduler.add(task)
        for _ in range(3):
            await scheduler.tick()
            await scheduler.wait_idle()
            clock.advance(days=1)
        scheduler.set_enabled(task, True)
        assert task.enabled is True
        assert task.consecutive_failures == 0
        assert task.paused_reason is None


