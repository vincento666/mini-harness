"""定时任务定义的持久化：一个 JSON 文件，原子写、0600（与 provider 记录同一约定）。

任务形状与字段语义在 `model.py`；这一层只负责读写。定义与运行时状态存在同一条记录里：
`last_slot` / `last_run` / 连续失败计数必须落盘，应用重启后要靠它「错过只补一次」，
而不是把停机期间的所有时刻全跑一遍。

坏文件按「没有任务 + 一条错误说明」处理，不抛异常：任务丢了是可观察的（列表变空），
进程崩掉是不可接受的——与 provider_store 同一条口径。
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from mini_harness.attachments import config_dir
from mini_harness.schedule.model import ScheduledTask, task_of

SCHEDULES_FILE = "schedules.json"
STORE_VERSION = 1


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
        tasks = tuple(task for task in (task_of(item) for item in items) if task is not None)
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
