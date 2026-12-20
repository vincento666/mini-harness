"""seam ③：`bash` 的执行契约——档位拒绝、cwd 固定工作区根、超时入参的数值边界。"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Collection
from pathlib import Path

from mini_harness.events import read_events
from mini_harness.tools import ToolRegistry
from mini_harness.tools.bash_tools import (
    DEFAULT_TIMEOUT_SECONDS,
    MAX_TIMEOUT_SECONDS,
    OUTPUT_LIMIT_BYTES,
    TRUNCATION_MARK,
    BashArgs,
    bash_tool_definitions,
    shell_form,
)
from mini_harness.tools.command_runner import (
    CommandResult,
    PosixCommandRunner,
    SandboxUnavailable,
    Win32CommandRunner,
    default_command_runner,
)
from mini_harness.tools.fences import ApprovalDecision
from mini_harness.tools.file_tools import file_tool_definitions
from tool_harness import DONE, dispatch_call, result_outcomes, run_fixture_session, tool_call_entry

_MARKER = "open('made.md', 'w').close()\n"

_TICKER = (
    "import time\n\n"
    "with open('ticking.txt', 'a', encoding='utf-8') as handle:\n"
    "    for _ in range(200):\n"
    "        handle.write('tick\\n')\n"
    "        handle.flush()\n"
    "        time.sleep(0.2)\n"
)

_SPAWNS_CHILD = (
    "import subprocess\nimport sys\nimport time\n\n"
    "subprocess.Popen(\n"
    "    [sys.executable, 'child.py'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL\n"
    ")\n"
    "time.sleep(30)\n"
)


class _RecordingGate:
    """记下提问里展示了什么：`bash` 的关键参数是命令本身。"""

    def __init__(self) -> None:
        self.details: list[str] = []

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        self.details.append(detail)
        return "DENIED"


def _registry() -> ToolRegistry:
    """六个工具的注册表：`bash` 与五个文件工具同批。"""
    return ToolRegistry([*file_tool_definitions(), *bash_tool_definitions()])


def _script(workspace: Path, name: str, body: str) -> str:
    """把一段 Python 落成工作区里的脚本，返回给模型的命令。

    两端的判据只依赖 `python <文件>`：`-c` 的引号在 `cmd.exe` 与 `/bin/sh` 里语义不同，
    用它判到的就不是工具契约而是 shell 方言。
    """
    (workspace / name).write_text(body, encoding="utf-8")
    return f"python {name}"


async def test_bash_names_the_shell_it_actually_runs_through(tmp_path: Path) -> None:
    """报出来的 shell 形态与它实际起进程用的那条一致：判据拿命令的输出对，不听自述。"""
    probe = "echo %COMSPEC%" if sys.platform == "win32" else "echo $0"
    outcome = await dispatch_call(tmp_path, "bash", {"command": probe}, registry=_registry())
    assert outcome.result.outcome == "OK"
    if sys.platform == "win32":
        # `%VAR%` 只有 `cmd.exe` 会展开，POSIX shell 把它原样打出来。
        assert "cmd.exe" in outcome.result.content.lower()
        assert "cmd.exe" in shell_form()
    else:
        # `$0` 只有 POSIX shell 会展开。
        assert "sh" in outcome.result.content
        assert "%COMSPEC%" not in outcome.result.content
        assert shell_form() == "/bin/sh -c"


def test_the_shell_is_not_a_tool_argument() -> None:
    """`shell` 形态不是入参：模型不能挑 shell，它由平台决定（ADR-0029）。"""
    spec = next(spec for spec in _registry().specs() if spec.name == "bash")
    assert set(spec.parameters["properties"]) == {"command", "timeout_seconds"}


async def test_read_only_denies_bash_and_the_command_never_runs(tmp_path: Path) -> None:
    command = _script(tmp_path, "make_marker.py", _MARKER)
    outcome = await dispatch_call(
        tmp_path, "bash", {"command": command}, sandbox="read-only", registry=_registry()
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_DENIES_WRITE"
    assert outcome.path is None
    assert outcome.raw_path is None
    assert not (tmp_path / "made.md").exists()


async def test_read_only_bash_ends_the_run_with_a_fence_record(tmp_path: Path) -> None:
    command = _script(tmp_path, "make_marker.py", _MARKER)
    log, outcome = await run_fixture_session(
        tmp_path,
        "s-bash-read-only",
        [tool_call_entry("bash", "c1", command=command), DONE],
        sandbox="read-only",
        registry=_registry(),
    )

    fence = next(record for record in read_events(log.path) if record.type == "error/fence")
    assert fence.payload["code"] == "SANDBOX_DENIES_WRITE"
    assert fence.payload["path"] is None
    assert fence.payload["raw_path"] is None
    assert outcome.stop_reason == "FENCE_DENIED"
    assert not (tmp_path / "made.md").exists()


async def test_the_command_runs_in_the_workspace_root(tmp_path: Path) -> None:
    command = _script(tmp_path, "make_marker.py", _MARKER)
    outcome = await dispatch_call(tmp_path, "bash", {"command": command}, registry=_registry())

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "made.md").exists()

    read_back = await dispatch_call(
        tmp_path, "read", {"file_path": "made.md"}, registry=_registry()
    )
    assert read_back.result.outcome == "OK"


async def test_the_two_sandbox_levels_treat_the_same_command_the_same_way(
    tmp_path: Path,
) -> None:
    """规格那两条：「边界轴对 bash 恒真」的后半边，与「两个档位对 bash 没有可观察差别」。

    同一条命令在 `workspace-write` 与 `danger-full-access` 下各跑一次：结果、内容、收尾都相同，
    日志里没有 `error/fence`——围栏不看命令实际写到哪儿（ADR-0008）。
    """
    command = _script(tmp_path, "marker.py", _MARKER)
    runs = [
        await run_fixture_session(
            tmp_path,
            f"s-bash-{level}",
            [tool_call_entry("bash", "c1", command=command), DONE],
            session_dir=tmp_path / level,
            sandbox=level,
            registry=_registry(),
        )
        for level in ("workspace-write", "danger-full-access")
    ]

    for log, outcome in runs:
        records = read_events(log.path)
        assert result_outcomes(records) == [("c1", "OK")]
        assert [record for record in records if record.type == "error/fence"] == []
        assert outcome.stop_reason == "MODEL_COMPLETED"
    contents = [
        [
            str(record.payload["content"])
            for record in read_events(log.path)
            if record.type == "tool/result"
        ]
        for log, _ in runs
    ]
    assert contents[0] == contents[1]
    assert (tmp_path / "made.md").exists()


async def test_the_command_runs_through_a_shell(tmp_path: Path) -> None:
    """seam ③：命令经平台 shell——`cmd.exe /c` 与 `/bin/sh -c` 各跑各的，判据只用两端同形的写法。

    `&&` 是 shell 的运算符而不是某个平台的方言：直接 exec 一条命令做不到「前一条成了才跑后一条」。
    """
    first = _script(tmp_path, "first.py", "open('first.md', 'w').close()\n")
    second = _script(tmp_path, "second.py", "open('second.md', 'w').close()\n")

    outcome = await dispatch_call(
        tmp_path, "bash", {"command": f"{first} && {second}"}, registry=_registry()
    )

    assert outcome.result.outcome == "OK"
    assert outcome.result.content.startswith("退出码 0")
    assert (tmp_path / "first.md").exists()
    assert (tmp_path / "second.md").exists()


async def test_a_failing_first_command_short_circuits_the_chain(tmp_path: Path) -> None:
    """`&&` 是短路，不是把两段拼起来一起跑：前一条退出码非 0，后一条不该执行。"""
    first = _script(tmp_path, "first.py", "import sys\n\nsys.exit(4)\n")
    second = _script(tmp_path, "second.py", "open('second.md', 'w').close()\n")

    outcome = await dispatch_call(
        tmp_path, "bash", {"command": f"{first} && {second}"}, registry=_registry()
    )

    assert outcome.result.outcome == "OK"
    assert outcome.result.content.startswith("退出码 4")
    assert not (tmp_path / "second.md").exists()


async def test_timeout_seconds_above_the_cap_is_an_invalid_args_result(tmp_path: Path) -> None:
    command = _script(tmp_path, "make_marker.py", _MARKER)
    outcome = await dispatch_call(
        tmp_path,
        "bash",
        {"command": command, "timeout_seconds": 601},
        registry=_registry(),
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert not (tmp_path / "made.md").exists()


async def test_timeout_seconds_must_be_positive(tmp_path: Path) -> None:
    command = _script(tmp_path, "make_marker.py", _MARKER)
    outcome = await dispatch_call(
        tmp_path, "bash", {"command": command, "timeout_seconds": 0}, registry=_registry()
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert not (tmp_path / "made.md").exists()


async def test_the_approval_question_for_bash_shows_the_command(tmp_path: Path) -> None:
    command = _script(tmp_path, "make_marker.py", _MARKER)
    gate = _RecordingGate()
    outcome = await dispatch_call(
        tmp_path,
        "bash",
        {"command": command},
        approval="ask",
        registry=_registry(),
        approval_gate=gate,
    )

    assert outcome.result.outcome == "DENIED_BY_APPROVAL"
    assert gate.details == [command]
    assert not (tmp_path / "made.md").exists()


async def test_a_failing_command_is_ok_with_its_exit_code_in_the_content(tmp_path: Path) -> None:
    command = _script(
        tmp_path,
        "fail.py",
        "import sys\n\nprint('boom on stderr', file=sys.stderr)\nsys.exit(1)\n",
    )
    outcome = await dispatch_call(tmp_path, "bash", {"command": command}, registry=_registry())

    assert outcome.result.outcome == "OK"
    assert outcome.result.content.startswith("退出码 1")
    assert "boom on stderr" in outcome.result.content


async def test_oversized_output_is_truncated_and_marked(tmp_path: Path) -> None:
    chatter = "for index in range(4000):\n    print('x' * 40, index)\n"
    command = _script(tmp_path, "chatter.py", chatter)
    outcome = await dispatch_call(tmp_path, "bash", {"command": command}, registry=_registry())

    assert outcome.result.outcome == "OK"
    assert TRUNCATION_MARK in outcome.result.content
    assert OUTPUT_LIMIT_BYTES == 16 * 1024
    spill = next((tmp_path / ".mini-harness" / "spill").glob("bash-*.txt"))
    assert spill.is_file()
    assert spill.resolve().is_relative_to(tmp_path.resolve())
    assert "x" * 40 in spill.read_text(encoding="utf-8")
    assert spill.relative_to(tmp_path).as_posix() in outcome.result.content


async def test_the_output_limit_is_a_boundary_not_a_threshold(tmp_path: Path) -> None:
    """上限判的是边界：正好等于上限的内容原样进日志，多一个字节才截。

    先跑一条什么都不写的命令，量出「退出码 …」那行前缀占多少字节，再让脚本正好写那么多字节。
    只断言「超限会被截」的判据抓不到把 `<=` 写成 `<` 这种改法——等于上限的那条也被截了。
    """
    quiet = _script(tmp_path, "quiet.py", "pass\n")
    prefix_result = await dispatch_call(tmp_path, "bash", {"command": quiet}, registry=_registry())
    assert prefix_result.result.outcome == "OK"
    prefix = len(prefix_result.result.content.encode("utf-8"))

    def echo(name: str, count: int) -> str:
        return _script(tmp_path, name, f"import sys\n\nsys.stdout.write('x' * {count})\n")

    at_limit = await dispatch_call(
        tmp_path,
        "bash",
        {"command": echo("at_limit.py", OUTPUT_LIMIT_BYTES - prefix)},
        registry=_registry(),
    )
    one_over = await dispatch_call(
        tmp_path,
        "bash",
        {"command": echo("one_over.py", OUTPUT_LIMIT_BYTES - prefix + 1)},
        registry=_registry(),
    )

    assert len(at_limit.result.content.encode("utf-8")) == OUTPUT_LIMIT_BYTES
    assert TRUNCATION_MARK not in at_limit.result.content
    assert TRUNCATION_MARK in one_over.result.content


async def test_non_utf8_output_collapses_into_replacement_characters(tmp_path: Path) -> None:
    """解码不猜平台编码，也不把解码失败变成失败结果词。

    脚本写的是非法 UTF-8 字节（`\\xff\\xfe` 与一个孤立的 `\\xc3`）夹一段合法中文。照 DSH：
    子进程输出是 lossy UTF-8，只有文件读取是严格的。判据只看后果——那些位置是替换字符、
    `outcome` 仍是 `OK`（`tool/result` 记的就是这个 outcome，日志里因此没有解码失败的记录）。
    """
    body = (
        "import sys\n\nsys.stdout.buffer.write(b'\\xff\\xfe' + '中文'.encode('utf-8') + b'\\xc3')\n"
    )
    command = _script(tmp_path, "mojibake.py", body)
    outcome = await dispatch_call(tmp_path, "bash", {"command": command}, registry=_registry())

    assert outcome.result.outcome == "OK"
    assert "\ufffd\ufffd中文\ufffd" in outcome.result.content
    assert TRUNCATION_MARK not in outcome.result.content


async def test_a_timed_out_command_leaves_no_descendant_still_writing(tmp_path: Path) -> None:
    """判据只看后果：超时之后那个后代进程不再往工作区写。终止手段是实现细节。"""
    _script(tmp_path, "child.py", _TICKER)
    command = _script(tmp_path, "parent.py", _SPAWNS_CHILD)

    outcome = await dispatch_call(
        tmp_path, "bash", {"command": command, "timeout_seconds": 2}, registry=_registry()
    )

    assert outcome.result.outcome == "TOOL_TIMEOUT"
    ticking = tmp_path / "ticking.txt"
    first = ticking.read_text(encoding="utf-8")
    await asyncio.sleep(1.5)
    assert ticking.read_text(encoding="utf-8") == first


def test_the_timeout_numbers_are_the_ones_the_spec_names() -> None:
    """默认 30 秒与上限 600 秒是规格里的数值，不是实现可自由改的常数。

    上限那半边早就被 `timeout_seconds: 601` 那条判据钉住了；默认值没人钉——变异把它改成 45，
    全量测试一条都不红。省略 `timeout_seconds` 的调用实际拿到什么，也判一次。
    """
    assert DEFAULT_TIMEOUT_SECONDS == 30
    assert MAX_TIMEOUT_SECONDS == 600
    assert BashArgs(command="true").timeout_seconds == 30


class _SpyRunner:
    platform = "test"

    def __init__(self) -> None:
        self.calls: list[tuple[str, Path, int]] = []

    async def run(
        self,
        command: str,
        *,
        cwd: Path,
        timeout_seconds: int,
        sandbox: str,
        os_write_deny: bool = False,
        secret_names: Collection[str] = (),
    ) -> CommandResult:
        self.calls.append((command, cwd, timeout_seconds))
        return CommandResult(exit_code=7, output="spy output")


class _UnavailableRunner:
    platform = "test"

    async def run(
        self,
        command: str,
        *,
        cwd: Path,
        timeout_seconds: int,
        sandbox: str,
        os_write_deny: bool = False,
        secret_names: Collection[str] = (),
    ) -> CommandResult:
        raise SandboxUnavailable("no confined runner")


async def test_bash_uses_the_injected_command_runner(tmp_path: Path) -> None:
    spy = _SpyRunner()
    outcome = await dispatch_call(
        tmp_path,
        "bash",
        {"command": "ignored"},
        registry=ToolRegistry(bash_tool_definitions(runner=spy)),
    )

    assert outcome.result.outcome == "OK"
    assert spy.calls == [("ignored", tmp_path, DEFAULT_TIMEOUT_SECONDS)]
    assert "7" in outcome.result.content
    assert "spy output" in outcome.result.content


async def test_an_unavailable_runner_is_sandbox_unavailable(tmp_path: Path) -> None:
    outcome = await dispatch_call(
        tmp_path,
        "bash",
        {"command": "ignored"},
        registry=ToolRegistry(bash_tool_definitions(runner=_UnavailableRunner())),
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_UNAVAILABLE"


def test_win32_and_posix_adapters_are_selected() -> None:
    runner = default_command_runner()

    if sys.platform == "win32":
        assert isinstance(runner, Win32CommandRunner)
    else:
        assert isinstance(runner, PosixCommandRunner)
