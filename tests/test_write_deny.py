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
    PosixCommandRunner,
    SandboxUnavailable,
)
from mini_harness.tools.write_deny import (
    ConfinedCommand,
    LinuxBwrapWriteDeny,
    MacSeatbeltWriteDeny,
    UnavailableWriteDeny,
    sbpl_quote,
    write_deny_provider_for,
)
from tool_harness import dispatch_call, run_fixture_session

MACOS = sys.platform == "darwin"
LINUX = sys.platform.startswith("linux")
BWRAP = shutil.which("bwrap")
# 可写根包含系统临时目录，所以「工作区之外」必须选一个不在临时区的位置。
OUTSIDE_BASE = Path("/private/var/tmp") if MACOS else Path("/var/tmp")
# 读隔离清单按「钉值」写死，不引用实现里的常量：实现少遮一项时这一份必须红。
MASKED_HOME_PATHS = (".ssh", ".config/minihns", ".aws", ".kube", ".docker")


def _fake_home(workspace: Path) -> Path:
    """伪造家目录：五个敏感目录各放一份哨兵，另放 `.gitconfig` 与工作区可见文件。

    家目录故意放在工作区里面——遮蔽必须压过工作区绑定，否则「工作区恰好覆盖敏感路径」就成了绕过口。
    """
    home = workspace / "home"
    for rel in MASKED_HOME_PATHS:
        target = home / rel
        target.mkdir(parents=True)
        (target / "secret").write_text(f"SECRET-{rel}\n", encoding="utf-8")
    (home / ".gitconfig").write_text("[user]\n\tname = sentinel-identity\n", encoding="utf-8")
    (workspace / "visible.txt").write_text("workspace-visible\n", encoding="utf-8")
    return home


def _realpath_home(home: Path, rel: str) -> str:
    return os.path.realpath(home / rel)


@dataclass
class _SpyProvider:
    """记录 confine 的调用；返回的 argv 仍是能真跑的那条 shell。"""

    calls: list[tuple[str, Path]] | None = None

    def __post_init__(self) -> None:
        self.calls = []

    def probe(self) -> None:
        return None

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        assert self.calls is not None
        self.calls.append((command, workspace))
        return ConfinedCommand(argv=["/bin/sh", "-c", command])


class _RaisingProvider:
    def probe(self) -> None:
        raise SandboxUnavailable("provider 不可用")

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        raise SandboxUnavailable("provider 不可用")


def _run(
    runner: PosixCommandRunner,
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


def test_workspace_write_with_the_switch_wraps_the_command(tmp_path: Path) -> None:
    spy = _SpyProvider()
    result = _run(
        PosixCommandRunner(write_deny=spy),
        "echo hi",
        tmp_path,
        sandbox="workspace-write",
        os_write_deny=True,
    )

    assert spy.calls == [("echo hi", tmp_path)]
    assert result.exit_code == 0
    assert "hi" in result.output


def test_danger_full_access_bypasses_the_layer(tmp_path: Path) -> None:
    spy = _SpyProvider()
    result = _run(
        PosixCommandRunner(write_deny=spy),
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
        PosixCommandRunner(write_deny=spy),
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


@pytest.mark.skipif(not MACOS, reason="Seatbelt 只在 macOS 上可用")
def test_seatbelt_profile_lists_exactly_the_writable_roots(tmp_path: Path) -> None:
    provider = MacSeatbeltWriteDeny()
    confined = provider.confine("true", tmp_path)

    assert Path(confined.argv[0]).name == "sandbox-exec"
    assert confined.argv[1] == "-p"
    profile = confined.argv[2]
    roots = [os.path.realpath(tmp_path), os.path.realpath(tempfile.gettempdir())]
    for root in roots:
        assert f'(subpath "{sbpl_quote(root)}")' in profile
    assert '(literal "/dev/null")' in profile
    assert "(deny file-write*)" in profile
    assert confined.argv[-3:] == ["/bin/sh", "-c", "true"]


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


def test_seatbelt_profile_denies_reads_of_the_masked_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _fake_home(tmp_path)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/sandbox-exec")

    profile = MacSeatbeltWriteDeny().confine("true", tmp_path).argv[2]

    for rel in MASKED_HOME_PATHS:
        assert f'(deny file-read* (subpath "{sbpl_quote(_realpath_home(home, rel))}"))' in profile
    assert "(allow default)" in profile
    # 读拒绝必须排在 `(allow default)` 之后，否则后写的 allow 会把它盖掉。
    assert profile.index("(allow default)") < profile.index("(deny file-read*")
    assert ".gitconfig" not in profile


def test_bwrap_masks_the_sensitive_home_paths_with_tmpfs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _fake_home(tmp_path)
    monkeypatch.setenv("HOME", str(home))

    argv = LinuxBwrapWriteDeny(bwrap="/usr/bin/bwrap").confine("true", tmp_path).argv

    masked = [argv[index + 1] for index, token in enumerate(argv) if token == "--tmpfs"]
    assert masked[0] == "/tmp"
    assert masked[1:] == [_realpath_home(home, rel) for rel in MASKED_HOME_PATHS]
    assert str(home / ".gitconfig") not in argv
    # 遮蔽压过工作区绑定：工作区恰好覆盖敏感路径时也不能把它放出来。
    last_bind = max(index for index, token in enumerate(argv) if token == "--bind")
    first_mask = argv.index(_realpath_home(home, MASKED_HOME_PATHS[0])) - 1
    assert argv[first_mask] == "--tmpfs"
    assert last_bind < first_mask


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


# 读隔离的真实行为脚本：每条都把退出码打进 stdout，判据只读这串文本。
_READ_ISOLATION_SCRIPT = (
    'cat home/.ssh/secret 2>/dev/null; echo "ssh_rc=$?";'
    ' echo "ssh_listing=$(ls -A home/.ssh | wc -l)";'
    ' cat home/.aws/secret 2>/dev/null; echo "aws_rc=$?";'
    ' cat home/.gitconfig; echo "git_rc=$?";'
    ' cat visible.txt; echo "visible_rc=$?"'
)


def _assert_read_isolation(result: CommandResult) -> None:
    assert result.exit_code == 0
    output = result.output
    # 敏感路径：读不到，目录看起来是空的。
    assert "SECRET-.ssh" not in output
    assert "ssh_rc=1" in output
    assert "ssh_listing=0" in output
    assert "SECRET-.aws" not in output
    assert "aws_rc=1" in output
    # 不在清单里的 `.gitconfig` 与工作区文件读得到。
    assert "sentinel-identity" in output
    assert "git_rc=0" in output
    assert "workspace-visible" in output
    assert "visible_rc=0" in output


@pytest.mark.skipif(not (LINUX and BWRAP), reason="需要 Linux 上的 bwrap")
def test_bwrap_hides_sensitive_paths_and_keeps_the_workspace_readable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _fake_home(tmp_path)
    monkeypatch.setenv("HOME", str(home))
    provider = LinuxBwrapWriteDeny()
    provider.probe()
    runner = PosixCommandRunner(write_deny=provider)

    result = _run(
        runner, _READ_ISOLATION_SCRIPT, tmp_path, sandbox="workspace-write", os_write_deny=True
    )

    _assert_read_isolation(result)


@pytest.mark.skipif(not MACOS, reason="Seatbelt 只在 macOS 上可用")
def test_seatbelt_hides_sensitive_paths_and_keeps_the_workspace_readable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _fake_home(tmp_path)
    monkeypatch.setenv("HOME", str(home))
    provider = MacSeatbeltWriteDeny()
    provider.probe()
    runner = PosixCommandRunner(write_deny=provider)

    result = _run(
        runner, _READ_ISOLATION_SCRIPT, tmp_path, sandbox="workspace-write", os_write_deny=True
    )

    _assert_read_isolation(result)


def test_default_provider_on_this_platform_is_probe_safe() -> None:
    provider = write_deny_provider_for()
    if MACOS:
        assert isinstance(provider, MacSeatbeltWriteDeny)
    elif LINUX:
        assert isinstance(provider, LinuxBwrapWriteDeny)
    else:  # pragma: no cover - Windows 专属
        assert isinstance(provider, UnavailableWriteDeny)
