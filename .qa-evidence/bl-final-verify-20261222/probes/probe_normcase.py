"""BL 补验二：`path_key` 的 Windows `normcase` 折叠分支——Linux 原生 vs 模拟 Windows。

只读探针：只在探针进程内替换 `fences.os` 的视图，产品代码与测试文件都不改。
基线 exp/agent-team-0.1.5@00d7ae4。
"""

from __future__ import annotations

import asyncio
import ntpath
import os
import posixpath
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "exp00d7" / "tests"))

from mini_harness.session import delegation as delegation_module
from mini_harness.session.delegation import DelegationState, WriteLeaseTable
from mini_harness.provider import FixtureProvider
from mini_harness.provider.contract import ToolCall
from mini_harness.tools import fences
from mini_harness.tools.dispatch import dispatch_tool_call
from mini_harness.tools.fences import UNAVAILABLE_APPROVAL_GATE, path_key
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolRegistry, ToolResult
from tool_harness import build_session_env, dispatch_context


def section(title: str) -> None:
    print(f"\n===== {title} =====", flush=True)


def _windows_view(*, keep_separators: bool) -> SimpleNamespace:
    """`fences.os` 的 Windows 语义替身：realpath 用本机实现，normcase 用 ntpath。

    `keep_separators=True` 时只做小写化，不把 `/` 换成 `\\`——本机 `Path()` 只认 POSIX
    分隔符，派发层的边界判定要在同一种表示上跑。差异只是字符串表示，不是折叠语义。
    """

    def normcase(value: str) -> str:
        lowered = ntpath.normcase(value)
        return value.lower() if keep_separators else lowered

    return SimpleNamespace(name="nt", path=SimpleNamespace(realpath=posixpath.realpath, normcase=normcase))


class TargetArgs(ToolArgs):
    path: str = ""

    def target_path(self) -> str | None:
        return self.path


def _stub_tool(delay: float):
    async def run(args: TargetArgs, context: object) -> ToolResult:
        await asyncio.sleep(delay)
        return ToolResult(outcome="OK", content=f"写了 {args.path}")

    return ToolDefinition(
        name="stub", description="假的会改动工具", args_model=TargetArgs, mutates=True, run=run
    )


def _env(workspace: Path, session_id: str, table: WriteLeaseTable, session_dir: Path):
    _, env = build_session_env(
        workspace, session_id, FixtureProvider(entries=[]), session_dir=session_dir
    )
    return replace(env, delegation=DelegationState(leases=table))


async def _two_members(workspace: Path, first_path: str, second_path: str, session_dir: Path):
    table = WriteLeaseTable()
    first = _env(workspace, "s-first", table, session_dir)
    second = _env(workspace, "s-second", table, session_dir)
    registry = ToolRegistry([_stub_tool(0.3)])
    task = asyncio.create_task(
        dispatch_tool_call(
            ToolCall(id="c1", name="stub", arguments={"path": first_path}),
            registry,
            dispatch_context(workspace, session=first),
            UNAVAILABLE_APPROVAL_GATE,
        )
    )
    await asyncio.sleep(0.05)
    second_outcome = await dispatch_tool_call(
        ToolCall(id="c2", name="stub", arguments={"path": second_path}),
        registry,
        dispatch_context(workspace, session=second),
        UNAVAILABLE_APPROVAL_GATE,
    )
    first_outcome = await task
    return first_outcome.result.outcome, second_outcome.result.outcome


async def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="bl-normcase-"))
    workspace = root / "ws"
    workspace.mkdir()
    session_dir = root / "sessions"
    session_dir.mkdir()
    (workspace / "a.md").write_text("原始内容\n", encoding="utf-8")
    delegation_module.LEASE_WAIT_SECONDS = 0.05

    section("0. 本机事实")
    print("os.name              =", os.name)
    print("os.path.realpath 模块=", posixpath.realpath.__module__)
    print("os.path.normcase('a.md') =", repr(posixpath.normcase("a.md")))
    print("os.path.normcase('A.MD') =", repr(posixpath.normcase("A.MD")))
    print("ntpath.normcase('a.md')  =", repr(ntpath.normcase("a.md")))
    print("ntpath.normcase('A.MD')  =", repr(ntpath.normcase("A.MD")))
    print("ntpath.normcase('/Ws/A.MD') =", repr(ntpath.normcase("/Ws/A.MD")))

    section("1. Linux 原生：只存在 a.md，a.md 与 A.MD 是两个键（A.MD 还不存在）")
    native_lower = path_key(workspace, "a.md")
    native_upper = path_key(workspace, "A.MD")
    print("path_key(a.md) =", native_lower)
    print("path_key(A.MD) =", native_upper)
    print("相等?          =", native_lower == native_upper)
    print("A.MD 存在?     =", (workspace / "A.MD").exists())

    section("2. 模拟 Windows 语义（fences.os.name='nt'，normcase=ntpath.normcase）")
    original_os = fences.os
    fences.os = _windows_view(keep_separators=False)
    try:
        sim_lower = path_key(workspace, "a.md")
        sim_upper = path_key(workspace, "A.MD")
    finally:
        fences.os = original_os
    print("path_key(a.md) =", sim_lower)
    print("path_key(A.MD) =", sim_upper)
    print("相等?          =", sim_lower == sim_upper)

    section("3. 租约表：同一把锁（模拟 Windows 语义，全真 ntpath 键）")
    fences.os = _windows_view(keep_separators=False)
    try:
        table = WriteLeaseTable()
        acquired = await table.acquire(path=sim_lower, owner="s-first", parent=None, tool="write")
        conflict = await table.acquire(path=sim_upper, owner="s-second", parent=None, tool="write")
    finally:
        fences.os = original_os
    print("第一个 acquire =", acquired)
    print("第二个 acquire =", conflict)
    print("两个成员各拿一把锁? =", conflict is None)

    section("4. 派发层：模拟 Windows 语义下 a.md 与 A.MD 互斥（分隔符保持 POSIX）")
    fences.os = _windows_view(keep_separators=True)
    try:
        simulated = await _two_members(workspace, "a.md", "A.MD", session_dir)
    finally:
        fences.os = original_os
    print("模拟 Windows 语义: (first, second) =", simulated)

    section("5. 对照组：Linux 原生下同样是这两个写法")
    native = await _two_members(workspace, "a.md", "A.MD", session_dir)
    print("Linux 原生        : (first, second) =", native)

    section("6. 附加观察：同一目录里 a.md 与 A.MD 两个真文件共存时的 POSIX 折叠")
    (workspace / "A.MD").write_text("另一个文件\n", encoding="utf-8")
    both_lower = path_key(workspace, "a.md")
    both_upper = path_key(workspace, "A.MD")
    print("path_key(a.md) =", both_lower)
    print("path_key(A.MD) =", both_upper)
    print("相等?          =", both_lower == both_upper)
    print("磁盘上两个文件 =", (workspace / "a.md").exists(), (workspace / "A.MD").exists())

    section("7. 结束时间戳")
    print(time.strftime("%Y-%m-%d %H:%M:%S"))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
