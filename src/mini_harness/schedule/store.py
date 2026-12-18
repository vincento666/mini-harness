"""定时任务定义的持久化：一个 JSON 文件，原子写、0600（与 provider 记录同一约定）。

形状：`{version, tasks: [...], }`，每个任务的**定义**与**运行时状态**存在同一条记录里。
状态（`last_slot` / `last_run` / 连续失败计数 / 暂停原因）必须落盘：应用重启后要靠它
「错过只补一次」，而不是把停机期间的所有时刻全跑一遍。

坏文件按「没有任务 + 一条错误说明」处理，不抛异常：任务丢了是可观察的（列表变空），
进程崩掉是不可接受的——与 provider_store 同一条口径。
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from mini_harness.attachments import config_dir
from mini_harness.schedule.expressions import KINDS

SCHEDULES_FILE = "schedules.json"
STORE_VERSION = 1
# 单宿主最多多少条任务：不做队列与配额管理，只挡住「一屏都放不下」的误用。
MAX_SCHEDULES = 20
# 连续失败到这个数就自动暂停并留下原因；改任务或手动启停才清零。
MAX_CONSECUTIVE_FAILURES = 3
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


@dataclass(frozen=True)
class ScheduleStore:
    """一个文件的读写；不解释表达式，也不判断到期。"""

    path: Path

    @staticmethod
    def for_environ(environ: Mapping[str, str]) -> ScheduleStore:
        return ScheduleStore(config_dir(environ) / SCHEDULES_FILE)

    def load(self) -> tuple[tuple[ScheduledTask, ...], str | None]:
        """读任务；文件不在是空列表，坏文件是空列表 + 一句原因。"""
        try:
            raw: object = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return (), None
        except (OSError, ValueError):
            return (), f"读不出定时任务文件：{self.path.name}"
        if not isinstance(raw, dict):
            return (), f"定时任务文件不是对象：{self.path.name}"
        items = raw.get("tasks")
        if not isinstance(items, list):
            return (), f"定时任务文件缺少 tasks 数组：{self.path.name}"
        tasks = tuple(task for task in (_task_of(item) for item in items) if task is not None)
        if len(tasks) != len(items):
            return tasks, f"定时任务文件里有 {len(items) - len(tasks)} 条读不出的记录"
        return tasks, None

    def save(self, tasks: Sequence[ScheduledTask]) -> None:
        """原子写：临时文件先 0600，再 `os.replace`；目录 0700。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        _chmod(self.path.parent, 0o700)
        payload = {"version": STORE_VERSION, "tasks": [task.payload() for task in tasks]}
        temporary = self.path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        _chmod(temporary, 0o600)
        os.replace(temporary, self.path)


def _chmod(path: Path, mode: int) -> None:
    try:
        path.chmod(mode)
    except OSError:
        # 平台或文件系统不支持时保持默认权限；判据在测试里按 POSIX 断。
        return


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _task_of(value: object) -> ScheduledTask | None:
    """一条记录 → 任务；缺关键字段或类型不对就整条丢掉（返回 `None`）。"""
    if not isinstance(value, Mapping):
        return None
    task_id = _text(value.get("id"))
    kind = _text(value.get("kind"))
    prompt = _text(value.get("prompt"))
    expression = _text(value.get("expression"))
    timezone = _text(value.get("timezone"))
    workspace = _text(value.get("workspace"))
    provider_id = _text(value.get("provider_id"))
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
        provider_id=provider_id,
        permissions=_permissions_of(value.get("permissions")),
        enabled=value.get("enabled") is not False,
        created_at=_text(value.get("created_at")),
        last_slot=_text(value.get("last_slot")) or None,
        last_run=_last_run_of(value.get("last_run")),
        consecutive_failures=_count_of(value.get("consecutive_failures")),
        paused_reason=_text(value.get("paused_reason")) or None,
    )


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
