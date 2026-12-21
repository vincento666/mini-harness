"""委派的会话级账本：活跃子代理数与宿主登记回调（M12 design D3 / D7）。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # 只给类型检查看：运行时导入会绕成 loop → tools.dispatch → fences → 本模块的环。
    from mini_harness.loop.turn_loop import SessionEnv

# DSH 的 `maxDepth` 默认 1：根会话（depth 0）能派子代理，子代理不能再派。
MAX_DEPTH = 1
# DSH 的 `maxActiveSubagents` 默认 8：每个父会话同时活着的子代理上限。
MAX_ACTIVE_SUBAGENTS = 8
# Team 的成员上限（C-06）：就是委派这一份额度——引用而不是另抄一份，也不加独立计数器
# （用户 2026-12-20 裁定不突破 ADR-0036 的默认值）。
MAX_MEMBERS = MAX_ACTIVE_SUBAGENTS


@dataclass
class DelegationState:
    """一个会话的委派额度，外加「子会话起跑 / 收尾」的一对宿主回调（根会话没有回调）。"""

    active: int = 0
    on_child_finished: Callable[[SessionEnv], None] | None = None
    # 起跑回调的第二参是父会话里那次 `tool/call` 的 id；第三参是委派任务正文——登记发生在
    # 子会话写出 `session/start` 之前，标题只能由它派生（ADR-0071：两者只是通知）。
    # 第四参是子会话自己的取消事件：登记与句柄在同一次调用里交出去，宿主因此不存在
    # 「列表可见、取消却 404」的窗口（C-02 design §3）。
    # 返回值是登记结果（C-10）：`False` 表示同一 roster 重名、条目没有登记，调用方必须
    # 取消并回滚这条子会话，不能留下「在跑但不在 roster」的半登记。
    on_child_started: Callable[[SessionEnv, str | None, str, asyncio.Event], bool] | None = None
    # 成员的后台任务（C-10）：`team_spawn` 建完成员立刻返回，任务要活过这次工具调用；
    # 句柄放在父会话的账本里，根会话收尾时按它取消并等收尾（不另起定时器）。
    member_tasks: dict[str, asyncio.Task[None]] = field(default_factory=dict)
