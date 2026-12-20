"""定时任务的模型：定义、无人值守权限、最近结果，以及记录的解析与新任务构造。

形状只在这里出现一次：存储层读写它、调度运行时改它、宿主端点把它变成视图。`build_task`
是唯一造新任务的地方——先校验表达式与时区，再把首次观察的时刻锚定为 `now`（不是立刻跑一次）。
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime

from mini_harness.schedule.expressions import KINDS, parse_schedule, parse_timezone

# 单宿主最多多少条任务：不做队列与配额管理，只挡住「一屏都放不下」的误用。
MAX_SCHEDULES = 20
# `last_run.result` 的三个值：成功、失败、跳过（跳过不计入连续失败）。
RUN_SUCCESS = "success"
RUN_FAILURE = "failure"
RUN_SKIPPED = "skipped"
RESULTS: tuple[str, ...] = (RUN_SUCCESS, RUN_FAILURE, RUN_SKIPPED)


@dataclass(frozen=True)
class Permissions:
    """无人值守的三项放行：默认全关（ADR-0071）。"""

    danger_full_access: bool = False
    auto_approval: bool = False
    network: bool = False

    def payload(self) -> dict[str, bool]:
        return {
            "danger_full_access": self.danger_full_access,
            "auto_approval": self.auto_approval,
            "network": self.network,
        }


@dataclass
class LastRun:
    """最近一次运行的结果；`session_id` 让界面能点回那次会话。"""

    at: str
    result: str
    reason: str = ""
    session_id: str = ""

    def payload(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class ScheduledTask:
    """一条任务：定义 + 可恢复的运行时状态。"""

    id: str
    name: str
    prompt: str
    kind: str
    expression: str
    timezone: str
    workspace: str
    provider_id: str
    permissions: Permissions = field(default_factory=Permissions)
    enabled: bool = True
    created_at: str = ""
    last_slot: str | None = None
    last_run: LastRun | None = None
    consecutive_failures: int = 0
    paused_reason: str | None = None

    def payload(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "prompt": self.prompt,
            "kind": self.kind,
            "expression": self.expression,
            "timezone": self.timezone,
            "workspace": self.workspace,
            "provider_id": self.provider_id,
            "permissions": self.permissions.payload(),
            "enabled": self.enabled,
            "created_at": self.created_at,
            "last_slot": self.last_slot,
            "last_run": None if self.last_run is None else self.last_run.payload(),
            "consecutive_failures": self.consecutive_failures,
            "paused_reason": self.paused_reason,
        }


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


def task_of(value: object) -> ScheduledTask | None:
    """一条记录 → 任务；缺关键字段或类型不对就整条丢掉（返回 `None`）。"""
    if not isinstance(value, Mapping):
        return None
    task_id = _text(value.get("id"))
    kind = _text(value.get("kind"))
    prompt = _text(value.get("prompt"))
    expression = _text(value.get("expression"))
    timezone = _text(value.get("timezone"))
    workspace = _text(value.get("workspace"))
    if not all((task_id, kind in KINDS, prompt, expression, timezone, workspace)):
        return None
    if not isinstance(value.get("provider_id"), str):
        # 空串是「跟随宿主默认 provider」，是合法值；缺键或非字符串才整条丢掉。
        return None
    return ScheduledTask(
        id=task_id,
        name=_text(value.get("name")) or task_id,
        prompt=prompt,
        kind=kind,
        expression=expression,
        timezone=timezone,
        workspace=workspace,
        provider_id=_text(value.get("provider_id")),
        permissions=_permissions_of(value.get("permissions")),
        enabled=value.get("enabled") is not False,
        created_at=_text(value.get("created_at")),
        last_slot=_text(value.get("last_slot")) or None,
        last_run=_last_run_of(value.get("last_run")),
        consecutive_failures=_count_of(value.get("consecutive_failures")),
        paused_reason=_text(value.get("paused_reason")) or None,
    )


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _permissions_of(value: object) -> Permissions:
    if not isinstance(value, Mapping):
        return Permissions()
    return Permissions(
        danger_full_access=value.get("danger_full_access") is True,
        auto_approval=value.get("auto_approval") is True,
        network=value.get("network") is True,
    )


def _last_run_of(value: object) -> LastRun | None:
    if not isinstance(value, Mapping):
        return None
    at = _text(value.get("at"))
    result = _text(value.get("result"))
    if not at or result not in RESULTS:
        return None
    return LastRun(
        at=at,
        result=result,
        reason=_text(value.get("reason")),
        session_id=_text(value.get("session_id")),
    )


def _count_of(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value


__all__ = [
    "MAX_SCHEDULES",
    "RESULTS",
    "RUN_FAILURE",
    "RUN_SKIPPED",
    "RUN_SUCCESS",
    "LastRun",
    "Permissions",
    "ScheduledTask",
    "build_task",
    "task_of",
]
