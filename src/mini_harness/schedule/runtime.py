"""调度运行时：到期判定、一次只跑一个、跳过与连续失败暂停。

三个状态都落在任务定义上（同一条 JSON 记录）：`last_slot` 是**已消费的最近计划时刻**，
用来判断「错过了没有」；`last_run` 是最近一次的结果（成功 / 失败 / 跳过）；连续失败达到
阈值就 `enabled=False` 并写 `paused_reason`。

补跑规则：`last_slot` 与 `now` 之间无论隔了几个计划时刻，都只跑**一次**，跑完把
`last_slot` 设成 `now`（`docs/adr/0071-schedule-expressions-are-wall-clock.md`）。

并发规则：同一时刻只允许一个任务在跑。到期时若已有任务在跑，本次记一条 `skipped`
（`previous_run_running` / `another_task_running`），不排队、不并发。

时钟与执行器都从构造参数注入：判据用假时钟推进，不真等；运行时自己不认识会话。
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from mini_harness.schedule.expressions import (
    ScheduleError,
    next_run,
    parse_schedule,
    parse_timezone,
)
from mini_harness.schedule.store import (
    MAX_CONSECUTIVE_FAILURES,
    RUN_FAILURE,
    RUN_SKIPPED,
    RUN_SUCCESS,
    LastRun,
    Permissions,
    ScheduledTask,
    ScheduleStore,
)

# 轮询间隔：20 秒。它不是精度承诺（判定看墙钟），只是「多久看一次表」。
TICK_SECONDS = 20.0
SKIP_SAME_TASK = "previous_run_running"
SKIP_OTHER_TASK = "another_task_running"

Clock = Callable[[], datetime]


@dataclass(frozen=True)
class RunResult:
    """一次运行的结果：成功或失败，`session_id` 指向那次会话。"""

    session_id: str
    result: str
    reason: str = ""

    @staticmethod
    def success(session_id: str) -> RunResult:
        return RunResult(session_id=session_id, result=RUN_SUCCESS)

    @staticmethod
    def failure(reason: str, session_id: str = "") -> RunResult:
        return RunResult(session_id=session_id, result=RUN_FAILURE, reason=reason)


Runner = Callable[[ScheduledTask], Awaitable[RunResult]]


def build_task(
    *,
    name: str,
    prompt: str,
    kind: str,
    expression: str,
    timezone_name: str,
    workspace: str,
    provider_id: str,
    permissions: Permissions,
    now: datetime,
) -> ScheduledTask:
    """校验并造一条新任务；首次观察从 `now` 起算（不是立刻跑一次）。"""
    parse_schedule(kind, expression)
    parse_timezone(timezone_name)
    return ScheduledTask(
        id=uuid.uuid4().hex[:8],
        name=name,
        prompt=prompt,
        kind=kind,
        expression=expression,
        timezone=timezone_name,
        workspace=workspace,
        provider_id=provider_id,
        permissions=permissions,
        created_at=now.astimezone(UTC).isoformat(),
        last_slot=now.astimezone(UTC).isoformat(),
    )


class Scheduler:
    """任务表 + 到期判定 + 单飞执行；`tick` 是唯一的推进入口。"""

    def __init__(
        self,
        *,
        store: ScheduleStore,
        runner: Runner,
        clock: Clock,
        tick_seconds: float = TICK_SECONDS,
        max_consecutive_failures: int = MAX_CONSECUTIVE_FAILURES,
    ) -> None:
        self._store = store
        self._runner = runner
        self._clock = clock
        self._tick_seconds = tick_seconds
        self._max_failures = max_consecutive_failures
        tasks, error = store.load()
        self._tasks: list[ScheduledTask] = list(tasks)
        self.load_error = error
        self._inflight: asyncio.Task[None] | None = None
        self._busy_id: str | None = None
        self._loop: asyncio.Task[None] | None = None

    @property
    def tasks(self) -> tuple[ScheduledTask, ...]:
        return tuple(self._tasks)

    def find(self, task_id: str) -> ScheduledTask | None:
        return next((task for task in self._tasks if task.id == task_id), None)

    def add(self, task: ScheduledTask) -> None:
        self._tasks.append(task)
        self.save()

    def save(self) -> None:
        """把当前任务表（含运行时状态）落盘；端点改动字段后调用。"""
        self._save()

    def remove(self, task_id: str) -> bool:
        found = self.find(task_id)
        if found is None:
            return False
        self._tasks.remove(found)
        self._save()
        return True

    def set_enabled(self, task: ScheduledTask, enabled: bool) -> None:
        """手动启停；重新启用时清掉暂停原因与连续失败（否则一直处于暂停边缘）。"""
        task.enabled = enabled
        if enabled:
            task.paused_reason = None
            task.consecutive_failures = 0
        self._save()

    def next_run_at(self, task: ScheduledTask) -> str | None:
        """界面的「下次运行时间」：UTC ISO；算不出（不该发生）时返回 `None`。"""
        anchor = self._clock() if task.last_slot is None else _parse_time(task.last_slot)
        try:
            spec = parse_schedule(task.kind, task.expression)
            return next_run(spec, anchor, parse_timezone(task.timezone)).isoformat()
        except ScheduleError:
            return None

    async def tick(self, now: datetime | None = None) -> tuple[ScheduledTask, ...]:
        """看一次表：到期的任务各跑一次；已有任务在跑就记跳过。返回本次有动作的任务。"""
        moment = (now or self._clock()).astimezone(UTC)
        touched: list[ScheduledTask] = []
        for task in self._tasks:
            if not task.enabled or not self._is_due(task, moment):
                continue
            # 计划时刻被消费掉：成功、失败、跳过都不再补第二次。
            task.last_slot = moment.isoformat()
            if self._inflight is not None:
                reason = SKIP_SAME_TASK if self._busy_id == task.id else SKIP_OTHER_TASK
                task.last_run = LastRun(at=moment.isoformat(), result=RUN_SKIPPED, reason=reason)
                touched.append(task)
                continue
            self._busy_id = task.id
            self._inflight = asyncio.create_task(self._execute(task))
            touched.append(task)
        if touched:
            self._save()
        return tuple(touched)

    async def wait_idle(self) -> None:
        """等当前在跑的任务收尾（测试与优雅停机用；调度循环仍在跑）。"""
        while self._inflight is not None:
            await asyncio.shield(self._inflight)

    async def start(self) -> None:
        """启动后台循环；已在跑就什么也不做。"""
        if self._loop is not None:
            return
        self._loop = asyncio.create_task(self._poll())

    async def stop(self) -> None:
        """停循环并等在跑的任务收尾：停机不留下半条结果。"""
        loop, self._loop = self._loop, None
        if loop is not None:
            loop.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await loop
        await self.wait_idle()

    async def _poll(self) -> None:
        while True:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                # 一次 tick 的意外不能杀死循环：下一轮照常看表（失败会落到任务的 last_run 上）。
                pass
            await asyncio.sleep(self._tick_seconds)

    def _is_due(self, task: ScheduledTask, moment: datetime) -> bool:
        if task.last_slot is None:
            # 旧记录或手工编辑出来的任务：从这一刻起算，不追溯。
            task.last_slot = moment.isoformat()
            self._save()
            return False
        try:
            spec = parse_schedule(task.kind, task.expression)
            upcoming = next_run(spec, _parse_time(task.last_slot), parse_timezone(task.timezone))
        except ScheduleError as error:
            task.enabled = False
            task.paused_reason = f"表达式或时区不可用：{error}"
            self._save()
            return False
        return upcoming <= moment

    async def _execute(self, task: ScheduledTask) -> None:
        try:
            try:
                outcome = await self._runner(task)
            except asyncio.CancelledError:
                raise
            except Exception as error:  # 执行器的意外也是结果，不能让调度器崩
                outcome = RunResult.failure(f"runner_error: {type(error).__name__}")
            self._record(task, outcome)
        finally:
            self._inflight = None
            self._busy_id = None

    def _record(self, task: ScheduledTask, outcome: RunResult) -> None:
        task.last_run = LastRun(
            at=self._clock().astimezone(UTC).isoformat(),
            result=outcome.result,
            reason=outcome.reason,
            session_id=outcome.session_id,
        )
        if outcome.result == RUN_SUCCESS:
            task.consecutive_failures = 0
            task.paused_reason = None
        else:
            task.consecutive_failures += 1
            if task.consecutive_failures >= self._max_failures:
                task.enabled = False
                task.paused_reason = (
                    f"连续失败 {task.consecutive_failures} 次：{outcome.reason or '未知原因'}"
                )
        self._save()

    def _save(self) -> None:
        self._store.save(self._tasks)


def _parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(UTC)
