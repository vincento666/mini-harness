"""seam ②/⑥：`--os-write-deny` 的包装点、可写根清单与探针 fail closed。

判据钉「值」：哪些档位会走包装、argv 里有什么、探针失败是不是 `SandboxUnavailable`。
真正写文件的那几条只在 macOS（Seatbelt）与装了 `bwrap` 的 Linux 上跑。
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest

from mini_harness.session.assembly import AssemblyRequest, Failure, assemble
from mini_harness.tools import ToolRegistry
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.command_runner import (
    CommandResult,
    CommandRunner,
    PosixCommandRunner,
    SandboxUnavailable,
    default_command_runner,
)
from mini_harness.tools.write_deny import (
    ConfinedCommand,
    LinuxBwrapWriteDeny,
    MacSeatbeltWriteDeny,
    UnavailableWriteDeny,
    macos_seatbelt_profile,
    sbpl_quote,
    writable_roots,
    write_deny_provider_for,
)
from tool_harness import dispatch_call, run_fixture_session

MACOS = sys.platform == "darwin"
LINUX = sys.platform.startswith("linux")
BWRAP = shutil.which("bwrap")
# 可写根包含系统临时目录，所以「工作区之外」必须选一个不在临时区的位置。
OUTSIDE_BASE = Path("/private/var/tmp") if MACOS else Path("/var/tmp")


@dataclass
class _SpyProvider:
    """记录 confine 的调用；返回的 argv 是能真跑的那条解释器命令。

    argv 必须平台中性：Windows 上没有 `/bin/sh`，所以用当前解释器执行同一段 Python 片段
    （`test_workspace_write_with_the_switch_wraps_the_command` 传的就是片段而不是 shell 命令）。
    """

    calls: list[tuple[str, Path]] | None = None

    def __post_init__(self) -> None:
        self.calls = []

    def probe(self) -> None:
        return None

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        assert self.calls is not None
        self.calls.append((command, workspace))
        return ConfinedCommand(argv=[sys.executable, "-c", command])


class _RaisingProvider:
    def probe(self) -> None:
        raise SandboxUnavailable("provider 不可用")

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        raise SandboxUnavailable("provider 不可用")


def _run(
    runner: CommandRunner,
    command: str,
    workspace: Path,
    *,
    sandbox: str,
    os_write_deny: bool,
) -> CommandResult:
    return asyncio.run(
        runner.run(
            command,
            cwd=workspace,
            timeout_seconds=10,
            sandbox=sandbox,
            os_write_deny=os_write_deny,
        )
    )


# spy 的 argv 固定是 POSIX 的 `/bin/sh -c`；Windows 上没有这个可执行文件（WinError 2）。
# 这条判的是 `PosixCommandRunner` 走不走包装，平台专属跳过；win32 的 runner 另有自己的判据。
@pytest.mark.skipif(sys.platform == "win32", reason="PosixCommandRunner 起的是 /bin/sh")
def test_workspace_write_with_the_switch_wraps_the_command(tmp_path: Path) -> None:
    spy = _SpyProvider()
    command = "print('hi')"
    # 真跑命令的用例用本平台的适配器：Windows 的进程树没有 POSIX 进程组，塞 `PosixCommandRunner`
    # 会跑到 `os.killpg` 上去（那是收尾时按 `runner.platform` 分的支）。
    result = _run(
        default_command_runner(write_deny=spy),
        command,
        tmp_path,
        sandbox="workspace-write",
        os_write_deny=True,
    )

    assert spy.calls == [(command, tmp_path)]
    assert result.exit_code == 0
    assert "hi" in result.output


def test_danger_full_access_bypasses_the_layer(tmp_path: Path) -> None:
    spy = _SpyProvider()
    result = _run(
        default_command_runner(write_deny=spy),
        "echo hi",
        tmp_path,
        sandbox="danger-full-access",
        os_write_deny=True,
    )

    assert spy.calls == []
    assert result.exit_code == 0


def test_the_switch_off_never_wraps(tmp_path: Path) -> None:
    spy = _SpyProvider()
    _run(
        default_command_runner(write_deny=spy),
        "echo hi",
        tmp_path,
        sandbox="workspace-write",
        os_write_deny=False,
    )

    assert spy.calls == []


def test_the_switch_on_without_a_provider_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(SandboxUnavailable):
        _run(
            PosixCommandRunner(),
            "echo hi",
            tmp_path,
            sandbox="workspace-write",
            os_write_deny=True,
        )


async def test_a_failing_confine_is_denied_by_fence(tmp_path: Path) -> None:
    """运行期 provider 在执行前报不可用：复用 M10 的 `SANDBOX_UNAVAILABLE` 映射。"""
    outcome = await dispatch_call(
        tmp_path,
        "bash",
        {"command": "echo hi"},
        os_write_deny=True,
        registry=ToolRegistry(
            bash_tool_definitions(runner=PosixCommandRunner(write_deny=_RaisingProvider()))
        ),
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_UNAVAILABLE"


async def test_session_start_records_the_switch_value(tmp_path: Path) -> None:
    from mini_harness.events import read_events

    for value in (False, True):
        log, _ = await run_fixture_session(
            tmp_path,
            f"s-{value}",
            [{"content": "好", "finish_reason": "stop"}],
            session_dir=tmp_path / f"sessions-{value}",
            os_write_deny=value,
            registry=ToolRegistry(bash_tool_definitions()),
        )
        start = next(rec for rec in read_events(log.path) if rec.type == "session/start")
        assert start.payload["os_write_deny"] is value


def test_a_failed_probe_rejects_startup_before_the_log(tmp_path: Path) -> None:
    fixture = tmp_path / "turns.json"
    fixture.write_text(json.dumps([{"content": "好", "finish_reason": "stop"}]), encoding="utf-8")
    session_dir = tmp_path / "sessions"

    prepared = assemble(
        AssemblyRequest(
            workspace=str(tmp_path),
            provider="mock",
            fixture=str(fixture),
            session_dir=str(session_dir),
            os_write_deny=True,
        ),
        {"MINIHNS_HOME": str(tmp_path / "home")},
        write_deny_provider=_RaisingProvider(),
    )

    assert isinstance(prepared, Failure)
    assert prepared.code == "SANDBOX_UNAVAILABLE"
    assert prepared.exit_code == 2
    assert not session_dir.exists() or list(session_dir.glob("*.jsonl")) == []


def test_platform_selection_fails_closed_outside_macos_and_linux() -> None:
    assert isinstance(write_deny_provider_for("darwin"), MacSeatbeltWriteDeny)
    assert isinstance(write_deny_provider_for("linux"), LinuxBwrapWriteDeny)
    assert isinstance(write_deny_provider_for("win32"), UnavailableWriteDeny)
    with pytest.raises(SandboxUnavailable):
        UnavailableWriteDeny().probe()


def test_host_probes_before_binding(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """host 的探针在 bind 之前：失败就不占端口、不建日志。"""
    import argparse

    from mini_harness.cli import host as host_module

    args = argparse.Namespace(
        workspace=None,
        config=None,
        session_dir=str(tmp_path / "sessions"),
        provider="mock",
        fixture=None,
        base_url=None,
        model=None,
        api_key_env=None,
        proxy=None,
        max_steps=None,
        window=None,
        reserve=None,
        append_system_prompt=None,
        sandbox=None,
        approval=None,
        resume=None,
        yes=False,
        os_write_deny=True,
        port=19410,
        host="127.0.0.1",
        allow_danger_full_access=False,
        allow_auto_approval=False,
        approval_timeout=300,
    )
    monkeypatch.setattr(host_module, "write_deny_provider_for", lambda: _RaisingProvider())

    code = host_module.host_main(args, {"MINIHNS_HOST_TOKEN": "x" * 32})

    assert code == 2
    assert (
        not (tmp_path / "sessions").exists() or list((tmp_path / "sessions").glob("*.jsonl")) == []
    )


def test_sbpl_quote_escapes_backslash_and_quote() -> None:
    assert sbpl_quote('a"b\\c') == 'a\\"b\\\\c'


def test_seatbelt_profile_lists_exactly_the_writable_roots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 钉住 TMPDIR：默认 /tmp 会让「系统临时目录」与「/tmp 根」重合，删掉 /tmp 候选的变异退化成
    # dud；换成 tmp_path 下的独立目录后三个根互不相同，这条判据在默认门禁环境里也有牙。
    pinned_tmpdir = tmp_path / "pinned-tmpdir"
    pinned_tmpdir.mkdir()
    monkeypatch.setenv("TMPDIR", str(pinned_tmpdir))
    monkeypatch.setattr(tempfile, "tempdir", None)
    # profile 文本由纯函数生成，不查 `sandbox-exec`、不起进程：文本判据在任何平台都能跑。
    profile = macos_seatbelt_profile(tmp_path)
    # argv 组装面把 `which` 钉成固定路径；真正调 `sandbox-exec` 由下面两条 macOS 实跑用例覆盖。
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/sandbox-exec")
    confined = MacSeatbeltWriteDeny().confine("true", tmp_path)

    assert confined.argv[:2] == ["/usr/bin/sandbox-exec", "-p"]
    assert confined.argv[2] == profile
    # 三个根全部钉住：工作区、系统临时目录、`/tmp` 的真实路径（macOS 上是 /private/tmp）。
    # 期望值按「每个候选先 realpath、再按出现顺序去重」独立重算，不直接把 writable_roots 抄一遍：
    # 只钉前两个根时，「漏了 /tmp」这种改法仍然绿，而那时 shell 写 /tmp 会被 deny。
    expected: list[str] = []
    for candidate in (tmp_path, Path(tempfile.gettempdir()), Path("/tmp")):
        resolved = os.path.realpath(candidate)
        if resolved not in expected:
            expected.append(resolved)
    assert writable_roots(tmp_path) == expected
    for root in expected:
        assert f'(subpath "{sbpl_quote(root)}")' in profile
    # 边界：`OUTSIDE_BASE`（macOS 上是 /private/var/tmp）不是、也不能被当成可写根——
    # 它一旦进 profile，「工作区之外被拒」的那几条用例就变成假绿。
    outside = os.path.realpath(OUTSIDE_BASE)
    assert outside not in expected
    assert f'(subpath "{sbpl_quote(outside)}")' not in profile
    assert '(literal "/dev/null")' in profile
    assert "(deny file-write*)" in profile
    assert confined.argv[-3:] == ["/bin/sh", "-c", "true"]


def test_seatbelt_confine_fails_closed_without_sandbox_exec(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 真跑用例在 macOS 之外 skip，这条保证「没装 sandbox-exec」时仍然 fail closed 而不是裸跑。
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(SandboxUnavailable):
        MacSeatbeltWriteDeny().confine("true", Path("."))


def test_bwrap_argv_has_private_pid_and_writable_workspace(tmp_path: Path) -> None:
    provider = LinuxBwrapWriteDeny(bwrap="/usr/bin/bwrap")
    confined = provider.confine("true", tmp_path)
    workspace = os.path.realpath(tmp_path)

    assert confined.argv[0] == "/usr/bin/bwrap"
    assert "--unshare-pid" in confined.argv
    assert "--die-with-parent" in confined.argv
    assert "--tmpfs" in confined.argv and "--setenv" in confined.argv
    for flag in ("--bind",):
        index = confined.argv.index(flag)
        assert confined.argv[index + 1 : index + 3] == [workspace, workspace]
    assert confined.argv[-3:] == ["/bin/sh", "-c", "true"]


def test_missing_bwrap_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = LinuxBwrapWriteDeny(bwrap=None)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(SandboxUnavailable):
        provider.probe()
    with pytest.raises(SandboxUnavailable):
        provider.confine("true", Path("."))


@pytest.mark.skipif(not MACOS, reason="Seatbelt 只在 macOS 上可用")
def test_seatbelt_allows_workspace_and_temp_writes_and_denies_outside(
    tmp_path: Path,
) -> None:
    provider = MacSeatbeltWriteDeny()
    provider.probe()
    runner = PosixCommandRunner(write_deny=provider)

    inside = _run(
        runner, "echo inside > inside.txt", tmp_path, sandbox="workspace-write", os_write_deny=True
    )
    assert inside.exit_code == 0
    assert (tmp_path / "inside.txt").read_text(encoding="utf-8") == "inside\n"

    dev_null = _run(
        runner, "echo drop > /dev/null", tmp_path, sandbox="workspace-write", os_write_deny=True
    )
    assert dev_null.exit_code == 0

    temp_target = Path(tempfile.gettempdir()) / f"m15b-{os.getpid()}.txt"
    temp = _run(
        runner,
        f"echo temp > {temp_target}",
        tmp_path,
        sandbox="workspace-write",
        os_write_deny=True,
    )
    assert temp.exit_code == 0
    assert temp_target.read_text(encoding="utf-8") == "temp\n"
    temp_target.unlink(missing_ok=True)

    outside = OUTSIDE_BASE / f"m15b-{os.getpid()}-{tmp_path.name}.txt"
    outside.unlink(missing_ok=True)
    denied = _run(
        runner,
        f"echo nope > {outside}",
        tmp_path,
        sandbox="workspace-write",
        os_write_deny=True,
    )
    assert denied.exit_code != 0
    assert not outside.exists()


@pytest.mark.skipif(not MACOS, reason="Seatbelt 只在 macOS 上可用")
def test_seatbelt_does_not_follow_a_symlink_out_of_the_workspace(tmp_path: Path) -> None:
    outside_dir = OUTSIDE_BASE / f"m15b-link-{os.getpid()}-{tmp_path.name}"
    outside_dir.mkdir()
    (tmp_path / "link").symlink_to(outside_dir)
    provider = MacSeatbeltWriteDeny()
    runner = PosixCommandRunner(write_deny=provider)

    result = _run(
        runner,
        "echo nope > link/escaped.txt",
        tmp_path,
        sandbox="workspace-write",
        os_write_deny=True,
    )

    assert result.exit_code != 0
    assert not (outside_dir / "escaped.txt").exists()


@pytest.mark.skipif(not (LINUX and BWRAP), reason="需要 Linux 上的 bwrap")
def test_bwrap_confines_writes_on_linux(tmp_path: Path) -> None:
    provider = LinuxBwrapWriteDeny()
    provider.probe()
    runner = PosixCommandRunner(write_deny=provider)

    inside = _run(
        runner, "echo inside > inside.txt", tmp_path, sandbox="workspace-write", os_write_deny=True
    )
    assert inside.exit_code == 0
    assert (tmp_path / "inside.txt").read_text(encoding="utf-8") == "inside\n"

    dev_null = _run(
        runner, "echo drop > /dev/null", tmp_path, sandbox="workspace-write", os_write_deny=True
    )
    assert dev_null.exit_code == 0

    outside = OUTSIDE_BASE / f"m15b-{os.getpid()}-{tmp_path.name}.txt"
    outside.unlink(missing_ok=True)
    denied = _run(
        runner,
        f"echo nope > {outside}",
        tmp_path,
        sandbox="workspace-write",
        os_write_deny=True,
    )
    assert denied.exit_code != 0
    assert not outside.exists()


def test_default_provider_on_this_platform_is_probe_safe() -> None:
    provider = write_deny_provider_for()
    if MACOS:
        assert isinstance(provider, MacSeatbeltWriteDeny)
    elif LINUX:
        assert isinstance(provider, LinuxBwrapWriteDeny)
    else:  # pragma: no cover - Windows 专属
        assert isinstance(provider, UnavailableWriteDeny)
