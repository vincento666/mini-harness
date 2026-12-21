"""补充观察：无会话派发不取租、bash 不取租的具体结果词、记忆存储不取租。"""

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
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.dispatch import dispatch_tool_call
from mini_harness.tools.fences import UNAVAILABLE_APPROVAL_GATE, PriorRead, path_key
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.memory import memory_tool_definitions
from tool_harness import build_session_env, dispatch_context, timed_registry


def session(root: Path, session_id: str, table: WriteLeaseTable):
    _, env = build_session_env(root, session_id, FixtureProvider(entries=[]))
    return replace(env, delegation=DelegationState(leases=table))


async def call(env, root: Path, name: str, arguments: dict, registry, call_id: str):
    context = dispatch_context(root, session=env)
    context = replace(
        context,
        reads={
            path_key(root, arguments["file_path"]): PriorRead(
                raw_path=str(arguments["file_path"]), offset=1, limit=None, content=""
            )
        }
        if "file_path" in arguments
        else {},
    )
    return await dispatch_tool_call(
        ToolCall(id=call_id, name=name, arguments=arguments), registry, context,
        UNAVAILABLE_APPROVAL_GATE,
    )


async def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # 1) 无会话派发：不取租
        registry = timed_registry([], {"a.md": 0.2, "b.md": 0.2})
        one, two = await asyncio.gather(
            call(
                None, root, "write", {"file_path": "a.md", "content": "甲\n"},
                registry, "c1",
            ),
            call(
                None, root, "write", {"file_path": "a.md", "content": "乙\n"},
                registry, "c2",
            ),
        )
        print(f"[无会话] 同路径两次并发写 -> {one.result.outcome} / {two.result.outcome}")

        # 2) bash：被他人持有的同路径租约不影响它
        table = WriteLeaseTable()
        env = session(root, "s-bash", table)
        await table.acquire(
            path=path_key(root, "a.md"), owner="s-holder-zzzz", parent=None, tool="write"
        )
        started = time.monotonic()
        bash = await call(
            env, root, "bash", {"command": "echo hi > a.md"},
            ToolRegistry(bash_tool_definitions()), "c3",
        )
        print(
            f"[bash] outcome={bash.result.outcome} fence_code={bash.fence_code} "
            f"elapsed={time.monotonic() - started:.3f}s content={bash.result.content[:60]!r}"
        )

        # 3) 记忆存储：不取租
        memory = await call(
            env, root, "memory_write_topic",
            {"scope": "project", "topic": "t", "title": "t", "summary": "s", "content": "c"},
            ToolRegistry(memory_tool_definitions()), "c4",
        )
        print(f"[memory] outcome={memory.result.outcome} fence_code={memory.fence_code}")
        print(
            f"[常量] LEASE_WAIT_SECONDS={delegation_module.LEASE_WAIT_SECONDS} "
            f"LEASE_HOLD_SECONDS={delegation_module.LEASE_HOLD_SECONDS}"
        )

        # 4) 不同工作区互不牵连：同一张表、同一相对路径、不同 workspace
        other_root = root / "ws2"
        other_root.mkdir()
        held_ws1 = await table.acquire(
            path=path_key(root, "a.md"), owner="s-ws1", parent=None, tool="write"
        )
        other_env = session(other_root, "s-ws2", table)
        started = time.monotonic()
        crossed = await call(
            other_env, other_root, "write", {"file_path": "a.md", "content": "另一区\n"},
            ToolRegistry(file_tool_definitions()), "c5",
        )
        print(
            f"[不同工作区] 同一张表 ws1 持租时 ws2 同相对路径 -> {crossed.result.outcome} "
            f"elapsed={time.monotonic() - started:.3f}s held={held_ws1}"
        )


asyncio.run(main())
