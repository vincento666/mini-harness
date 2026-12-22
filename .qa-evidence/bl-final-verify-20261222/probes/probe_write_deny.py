"""BL 补验一：`--os-write-deny` 的机制、可用性与「bash 绕过租约」关系。

只读探针：不 patch 产品代码，只注入 fake 后端记录 argv。
基线 exp/agent-team-0.1.5@00d7ae4。
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "exp00d7" / "tests"))

from mini_harness.session import delegation as delegation_module  # noqa: E402
from mini_harness.session.delegation import DelegationState, WriteLeaseTable  # noqa: E402
from mini_harness.tools.bash_tools import bash_tool_definitions  # noqa: E402
from mini_harness.tools.command_runner import PosixCommandRunner  # noqa: E402
from mini_harness.tools.dispatch import dispatch_tool_call  # noqa: E402
from mini_harness.tools.fences import UNAVAILABLE_APPROVAL_GATE, PriorRead, path_key  # noqa: E402
from mini_harness.tools.registry import ToolRegistry  # noqa: E402
from mini_harness.tools.write_deny import (  # noqa: E402
    ConfinedCommand,
    LinuxBwrapWriteDeny,
    macos_seatbelt_profile,
    write_deny_provider_for,
)
from mini_harness.provider import FixtureProvider  # noqa: E402
from mini_harness.provider.contract import ToolCall  # noqa: E402
from tool_harness import build_session_env, dispatch_context, timed_registry  # noqa: E402


def section(title: str) -> None:
    print(f"\n===== {title} =====", flush=True)


def _env(
    workspace: Path,
    session_id: str,
    table: WriteLeaseTable,
    *,
    os_write_deny: bool,
    session_dir: Path,
):
    _, env = build_session_env(
        workspace,
        session_id,
        FixtureProvider(entries=[]),
        session_dir=session_dir,
        os_write_deny=os_write_deny,
    )
    return replace(env, delegation=DelegationState(leases=table))


async def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="bl-writedeny-"))
    workspace = root / "ws"
    workspace.mkdir()
    session_dir = root / "sessions"
    session_dir.mkdir()
    (workspace / "a.md").write_text("原始内容\n", encoding="utf-8")

    section("0. 环境事实")
    print("sys.platform      =", sys.platform)
    print("shutil.which bwrap=", shutil.which("bwrap"))
    print("workspace         =", workspace)

    section("1. 平台后端选择与真实探针（未装 bwrap）")
    provider = write_deny_provider_for()
    print("provider =", type(provider).__name__)
    try:
        provider.probe()
        print("probe    = PASS")
    except Exception as exc:  # noqa: BLE001 - 探针结论就是要打出来
        print(f"probe    = FAIL {type(exc).__name__}: {exc}")

    section("2. 产品代码会执行的 Linux argv（LinuxBwrapWriteDeny.confine，仅生成不执行）")
    confined = LinuxBwrapWriteDeny(bwrap="/usr/bin/bwrap").confine("echo hi > a.md", workspace)
    print(json.dumps(confined.argv, ensure_ascii=False, indent=2))

    section("3. 产品代码会执行的 macOS Seatbelt profile（纯文本生成，不需 macOS）")
    print(macos_seatbelt_profile(workspace))

    section("4. 真后端缺席时派发 bash（os_write_deny=True，不注入后端）")
    table = WriteLeaseTable()
    deny_env = _env(workspace, "s-deny", table, os_write_deny=True, session_dir=session_dir)
    (workspace / "a.md").write_text("原始内容\n", encoding="utf-8")
    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="bash", arguments={"command": "echo NEW > a.md"}),
        ToolRegistry(bash_tool_definitions()),
        dispatch_context(workspace, os_write_deny=True, session=deny_env),
        UNAVAILABLE_APPROVAL_GATE,
    )
    print("outcome     =", outcome.result.outcome)
    print("fence_code  =", outcome.fence_code)
    print("content     =", outcome.result.content)
    print("a.md        =", (workspace / "a.md").read_text(encoding="utf-8").strip())
    print("leases      =", list(table._leases))

    section("5. 持有者会话真持租 + 另一会话 bash 写同一文件（fake 后端执行）")
    table = WriteLeaseTable()
    holder = _env(workspace, "s-holder", table, os_write_deny=False, session_dir=session_dir)
    writer = _env(workspace, "s-bash", table, os_write_deny=True, session_dir=session_dir)
    (workspace / "a.md").write_text("原始内容\n", encoding="utf-8")
    prior = {
        path_key(workspace, "a.md"): PriorRead(
            raw_path="a.md", offset=1, limit=None, content="原始内容\n"
        )
    }

    holder_task = asyncio.create_task(
        dispatch_tool_call(
            ToolCall(id="h1", name="write", arguments={"file_path": "a.md", "content": "持有者\n"}),
            timed_registry([], {"a.md": 1.0}),
            replace(dispatch_context(workspace, session=holder), reads=prior),
            UNAVAILABLE_APPROVAL_GATE,
        )
    )
    await asyncio.sleep(0.2)
    print("持有者租约键 =", list(table._leases))
    print("a.md(持有者执行前存在?) =", (workspace / "a.md").exists())

    seen: list[tuple[str, str]] = []

    class RecordingProvider:
        """把产品本来会交给 bwrap 的东西记下来，再按「工作区可写」的语义原样执行。"""

        def probe(self) -> None:
            return None

        def confine(self, command: str, ws: Path) -> ConfinedCommand:
            seen.append((str(ws), command))
            return ConfinedCommand(argv=["/bin/sh", "-c", command])

    runner = PosixCommandRunner(RecordingProvider())
    writer = replace(writer, components=replace(writer.components, runner=runner))
    bash_outcome = await dispatch_tool_call(
        ToolCall(id="b1", name="bash", arguments={"command": "echo BASH > a.md"}),
        ToolRegistry(bash_tool_definitions(runner)),
        dispatch_context(workspace, os_write_deny=True, session=writer),
        UNAVAILABLE_APPROVAL_GATE,
    )
    content_at_bash_return = (workspace / "a.md").read_text(encoding="utf-8").strip()
    holder_outcome = await holder_task
    print("confine 入参 =", seen)
    print("a.md(bash 返回瞬间) =", content_at_bash_return)
    print("bash outcome =", bash_outcome.result.outcome)
    print("bash content =", bash_outcome.result.content.strip())
    print("write outcome=", holder_outcome.result.outcome)
    print("a.md(最终)   =", (workspace / "a.md").read_text(encoding="utf-8").strip())
    print("租约表(终)   =", list(table._leases))
    print("持有者执行区间内在飞时长 ≈ 0.2s + bash 全跑完才返回")
    section("6. 替身 OS 层（minibwrap = 同一 argv 的挂载拓扑）下，bash 写被租约持有的文件")
    table = WriteLeaseTable()
    holder = _env(workspace, "s-holder2", table, os_write_deny=False, session_dir=session_dir)
    writer = _env(workspace, "s-bash2", table, os_write_deny=True, session_dir=session_dir)
    (workspace / "a.md").write_text("原始内容\n", encoding="utf-8")
    prior = {
        path_key(workspace, "a.md"): PriorRead(
            raw_path="a.md", offset=1, limit=None, content="原始内容\n"
        )
    }
    holder_task = asyncio.create_task(
        dispatch_tool_call(
            ToolCall(id="h2", name="write", arguments={"file_path": "a.md", "content": "持有者2\n"}),
            timed_registry([], {"a.md": 2.0}),
            replace(dispatch_context(workspace, session=holder), reads=prior),
            UNAVAILABLE_APPROVAL_GATE,
        )
    )
    await asyncio.sleep(0.2)
    print("持有者租约键 =", list(table._leases))
    outside = Path("/workspace") / f"blw-outside-{os.getpid()}.txt"
    outside.unlink(missing_ok=True)
    shim_runner = PosixCommandRunner(LinuxBwrapWriteDeny(bwrap="/tmp/qa-probes/minibwrap.sh"))
    writer = replace(writer, components=replace(writer.components, runner=shim_runner))
    shim_outcome = await dispatch_tool_call(
        ToolCall(
            id="b2",
            name="bash",
            arguments={"command": f"echo SHIM > a.md; echo {os.getpid()} > {outside}"},
        ),
        ToolRegistry(bash_tool_definitions()),
        dispatch_context(workspace, os_write_deny=True, session=writer),
        UNAVAILABLE_APPROVAL_GATE,
    )
    content_at_shim_return = (workspace / "a.md").read_text(encoding="utf-8").strip()
    holder_outcome = await holder_task
    print("shim bash outcome =", shim_outcome.result.outcome)
    print("shim bash content =", shim_outcome.result.content.strip())
    print("a.md(shim 返回瞬间) =", content_at_shim_return)
    print("工作区外文件存在? =", outside.exists())
    print("write outcome =", holder_outcome.result.outcome)
    print("a.md(最终) =", (workspace / "a.md").read_text(encoding="utf-8").strip())

    section("7. 结束时间戳")
    print(time.strftime("%Y-%m-%d %H:%M:%S"))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
