"""默认常量下（不 monkeypatch）的两条观察：5 s 等待上限与 60 s 持有上限的实际行为。

跑法：cd <tree> && PYTHONPATH=<tree>/tests:<tree>/src .venv/bin/python /tmp/obs_defaults.py
"""

from __future__ import annotations

import asyncio
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from mini_harness.provider import FixtureProvider
from mini_harness.provider.contract import ToolCall
from mini_harness.session import delegation as delegation_module
from mini_harness.session.delegation import DelegationState, WriteLeaseTable
from mini_harness.tools import ToolRegistry
from mini_harness.tools.dispatch import dispatch_tool_call
from mini_harness.tools.fences import UNAVAILABLE_APPROVAL_GATE, PriorRead, path_key
from mini_harness.tools.file_tools import file_tool_definitions
from tool_harness import build_session_env, dispatch_context, timed_registry


def session(root: Path, session_id: str, table: WriteLeaseTable):
    _, env = build_session_env(root, session_id, FixtureProvider(entries=[]))
    return replace(env, delegation=DelegationState(leases=table))


async def write(env, root: Path, path: str, content: str, registry, call_id: str):
    reads = {
        path_key(root, path): PriorRead(raw_path=path, offset=1, limit=None, content="")
    }
    return await dispatch_tool_call(
        ToolCall(id=call_id, name="write", arguments={"file_path": path, "content": content}),
        ToolRegistry(file_tool_definitions()) if registry is None else registry,
        replace(dispatch_context(root, session=env), reads=reads),
        UNAVAILABLE_APPROVAL_GATE,
    )


async def case(root: Path, hold: float) -> None:
    table = WriteLeaseTable()
    holder_env = session(root, "s-holder", table)
    waiter_env = session(root, "s-waiter", table)
    registry = timed_registry([], {"a.md": hold})

    holder = asyncio.create_task(write(holder_env, root, "a.md", "甲\n", registry, "c1"))
    await asyncio.sleep(0.02)
    started = time.monotonic()
    waiter = await write(waiter_env, root, "a.md", "乙\n", registry, "c2")
    waited = time.monotonic() - started
    first = await holder
    print(
        f"hold={hold}s wait_limit={delegation_module.LEASE_WAIT_SECONDS}s "
        f"hold_limit={delegation_module.LEASE_HOLD_SECONDS}s -> "
        f"holder={first.result.outcome} waiter={waiter.result.outcome} "
        f"waiter_elapsed={waited:.3f}s fence_code={waiter.fence_code}"
    )


async def main() -> None:
    print("默认常量（未 monkeypatch）：")
    for hold in (0.2, 6.5):
        with tempfile.TemporaryDirectory() as tmp:
            await case(Path(tmp), hold)


asyncio.run(main())
