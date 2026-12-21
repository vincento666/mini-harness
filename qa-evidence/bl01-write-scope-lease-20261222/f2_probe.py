"""F2 探针：已入队等待者能否在租约过期后立即接管。

用法：<tree>/.venv/bin/python f2_probe.py fast|real
  fast —— 复刻开发新判据的手法（把这一条租约的到期时刻拨到过去），两个常量保持默认
  real —— 不碰私有字段：按默认 LEASE_HOLD_SECONDS=60 真等它过期，等待者在 59.9 s 到达
"""

from __future__ import annotations

import asyncio
import sys
import tempfile
import time
from pathlib import Path

from mini_harness.session.delegation import (
    LEASE_HOLD_SECONDS,
    LEASE_WAIT_SECONDS,
    WriteLeaseTable,
)
from mini_harness.tools.fences import path_key


async def main() -> None:
    mode = sys.argv[1]
    key = path_key(Path(tempfile.mkdtemp()), "a.md")
    table = WriteLeaseTable()
    held = await table.acquire(path=key, owner="s-holder", parent=None, tool="write")
    print(
        f"[{mode}] 默认常量 LEASE_WAIT_SECONDS={LEASE_WAIT_SECONDS} "
        f"LEASE_HOLD_SECONDS={LEASE_HOLD_SECONDS}；持有者取租结果={held!r}"
    )

    if mode == "fast":
        waiter = asyncio.create_task(
            table.acquire(path=key, owner="s-next", parent=None, tool="write")
        )
        await asyncio.sleep(0.02)
        table._leases[key].expires_at = time.monotonic() - 1.0
        started = time.monotonic()
        try:
            result = await asyncio.wait_for(waiter, timeout=1.0)
            print(f"[{mode}] 等待者在 {time.monotonic() - started:.3f}s 返回 {result!r}")
        except TimeoutError:
            waiter.cancel()
            print(f"[{mode}] 等待者 1.0s 仍被挡（等满 {LEASE_WAIT_SECONDS}s 才会被拒）")
        return

    # real：真等默认 60 s 到期；等待者在 59.9 s 到达并排队
    await asyncio.sleep(59.9)
    started = time.monotonic()
    result = await table.acquire(path=key, owner="s-next", parent=None, tool="write")
    print(
        f"[{mode}] 租约在 ~60.0s 过期，等待者在 59.9s 到达：结果={result!r} "
        f"等待耗时={time.monotonic() - started:.3f}s"
    )


asyncio.run(main())
