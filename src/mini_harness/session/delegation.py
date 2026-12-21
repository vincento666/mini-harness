"""委派的会话级账本：活跃子代理数与宿主登记回调（M12 design D3 / D7）。"""

from __future__ import annotations

import asyncio
import time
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

# 写作用域租约（BL-01）：冲突时的有界等待上限与单次持有上限。两者都是模块常量，
# 不开 CLI / 配置开关——不加没被要求过的可配置性（design §3.4）。
LEASE_WAIT_SECONDS = 5.0
LEASE_HOLD_SECONDS = 60.0
# 等待时的轮询分片：每个分片重判一次租约是否已过期，保证排队者不会睡满等待上限
# 才看到「过期可接管」。内部常量，不开 CLI / 配置（design §3.3）。
_LEASE_POLL_SECONDS = 0.05


@dataclass
class WriteLease:
    """一条文件级写租约：持有者身份、记账用的工具名、兜底到期时刻与唤醒等待者的信号。"""

    owner: str
    parent: str | None
    tool: str
    expires_at: float
    released: asyncio.Event


@dataclass(frozen=True)
class LeaseConflict:
    """一次获取被拒：持有者会话、持有者用的工具与用掉的等待上限（拒绝文案只读这三项）。"""

    holder: str
    tool: str
    waited: float


@dataclass
class WriteLeaseTable:
    """进程内的写作用域租约表：单事件循环、无锁、不落盘（ADR-0068）。

    键是 `path_key` 的结果；表在会话树内共享，宿主给所有根会话注入同一张。
    """

    _leases: dict[str, WriteLease] = field(default_factory=dict)

    async def acquire(
        self, *, path: str, owner: str, parent: str | None, tool: str
    ) -> LeaseConflict | None:
        """取租：获准返回 `None`；有界等待后仍冲突返回持有者。

        祖先请求（持有者的 `parent` 是自己）立即抢占；后代请求祖先只等待；兄弟与
        不同树也只有等待。过期租约视为不存在，可被下一个请求者接管。
        """
        deadline = time.monotonic() + LEASE_WAIT_SECONDS
        while True:
            now = time.monotonic()
            lease = self._leases.get(path)
            if lease is None:
                self._leases[path] = _new_lease(owner, parent, tool)
                return None
            if lease.expires_at <= now:
                # 兜底到期：原持有者的那次调用不再被拦，表里换成本次请求者。
                lease.released.set()
                self._leases[path] = _new_lease(owner, parent, tool)
                return None
            if lease.owner == owner:
                lease.expires_at = now + LEASE_HOLD_SECONDS
                return None
            if lease.parent == owner:
                # 祖先抢占：父不必等子；子那次已在执行的写不回滚。
                lease.released.set()
                self._leases[path] = _new_lease(owner, parent, tool)
                return None
            remaining = deadline - now
            if remaining <= 0:
                return LeaseConflict(holder=lease.owner, tool=lease.tool, waited=LEASE_WAIT_SECONDS)
            try:
                await asyncio.wait_for(lease.released.wait(), min(remaining, _LEASE_POLL_SECONDS))
            except TimeoutError:
                # 分片到期只是回到循环重判：持有者可能已经过期，过期即可接管。
                continue

    def release(self, *, path: str, owner: str) -> None:
        """只释放自己持有的那一条；别人的不动（防误放）。"""
        lease = self._leases.get(path)
        if lease is not None and lease.owner == owner:
            del self._leases[path]
            lease.released.set()


def _new_lease(owner: str, parent: str | None, tool: str) -> WriteLease:
    return WriteLease(
        owner=owner,
        parent=parent,
        tool=tool,
        expires_at=time.monotonic() + LEASE_HOLD_SECONDS,
        released=asyncio.Event(),
    )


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
    # 写作用域租约（BL-01）：同树共用一张表；根会话缺省即自建一张（一个进程一个会话）。
    leases: WriteLeaseTable = field(default_factory=WriteLeaseTable)
