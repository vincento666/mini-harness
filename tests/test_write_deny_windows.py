"""seam ②/⑥：Windows 的 OS 写拒绝后端（AppContainer + 工作区 ACL）。

Linux 门禁只跑**规划层**判据（argv 形状、ACL 清单、版本与平台 fail closed）；真正起
AppContainer 的两条 `skipif(not WIN32)`，由 windows-latest 的 CI 跑——本机拿不到 Windows
API，所以那两条的证据等级是「CI 待跑」。
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mini_harness.tools import write_deny_windows as windows_backend
from mini_harness.tools.command_runner import SandboxUnavailable, Win32CommandRunner
from mini_harness.tools.write_deny_windows import (
    CONTAINER_NAME,
    LAUNCH_FAILURE_EXIT,
    LAUNCHER_MODULE,
    MINIMUM_WINDOWS_VERSION,
    WindowsAppContainerWriteDeny,
    acl_grant_argv,
    acl_lists_sid,
    acl_query_argv,
    check_supported_windows,
    container_temp_dir,
    integrity_label_argv,
    launcher_argv,
    main,
    parse_launcher_args,
    require_appcontainer_platform,
)

WIN32 = sys.platform == "win32"


def test_non_windows_probe_fails_closed() -> None:
    """没有 AppContainer 的平台必须报不可用，不能静默放行。"""
    if WIN32:  # pragma: no cover - Windows 上探针会真的跑一次
        pytest.skip("Windows 上探针可用，见 test_probe_runs_a_real_confined_command")
    with pytest.raises(SandboxUnavailable):
        WindowsAppContainerWriteDeny().probe()


def test_platform_gate_rejects_non_windows() -> None:
    if WIN32:  # pragma: no cover - Windows 上这条守卫不触发
        pytest.skip("Windows 上平台守卫不触发")
    with pytest.raises(SandboxUnavailable):
        require_appcontainer_platform()


def test_version_gate_rejects_anything_below_windows_8() -> None:
    with pytest.raises(SandboxUnavailable):
        check_supported_windows((6, 1))
    check_supported_windows(MINIMUM_WINDOWS_VERSION)
    check_supported_windows((10, 0))


def test_confine_plans_the_launcher_and_keeps_the_command_verbatim(tmp_path: Path) -> None:
    """`confine()` 只做规划：不碰 Windows API，命令原样交给启动器。"""
    command = 'echo "a b" && exit /b 0'
    confined = WindowsAppContainerWriteDeny(python="C:/python.exe").confine(command, tmp_path)

    assert confined.argv == [
        "C:/python.exe",
        "-m",
        LAUNCHER_MODULE,
        "--workspace",
        os.path.realpath(tmp_path),
        "--",
        command,
    ]


def test_launcher_argv_defaults_to_the_current_interpreter(tmp_path: Path) -> None:
    assert launcher_argv(tmp_path, "exit /b 0")[0] == sys.executable


def test_launcher_parses_workspace_and_command(tmp_path: Path) -> None:
    workspace, command = parse_launcher_args(
        ["--workspace", str(tmp_path), "--", "echo hello > out.txt"]
    )

    assert workspace == tmp_path
    assert command == "echo hello > out.txt"


def test_launcher_rejects_a_missing_command(tmp_path: Path) -> None:
    with pytest.raises(SandboxUnavailable):
        parse_launcher_args(["--workspace", str(tmp_path), "--"])


def test_acl_grant_names_the_container_sid_with_inheritance(tmp_path: Path) -> None:
    argv = acl_grant_argv(tmp_path, "S-1-15-2-1")

    assert Path(argv[0]).name == "icacls.exe"
    assert argv[1] == str(tmp_path)
    assert argv[2] == "/grant"
    assert argv[3] == "*S-1-15-2-1:(OI)(CI)(M)"
    assert "/T" in argv


def test_integrity_label_drops_the_directory_to_low(tmp_path: Path) -> None:
    argv = integrity_label_argv(tmp_path)

    assert Path(argv[0]).name == "icacls.exe"
    assert argv[2] == "/setintegritylevel"
    assert argv[3] == "(OI)(CI)L"
    assert "/T" in argv


def test_acl_query_only_lists_the_directory(tmp_path: Path) -> None:
    argv = acl_query_argv(tmp_path)

    assert argv[1] == str(tmp_path)
    assert len(argv) == 2


def test_acl_lists_sid_is_case_insensitive() -> None:
    output = "NT AUTHORITY\\SYSTEM:(OI)(CI)(F)\nS-1-15-2-42:(OI)(CI)(M)\n"

    assert acl_lists_sid(output, "S-1-15-2-42")
    assert acl_lists_sid(output, "S-1-15-2-42".lower())
    assert not acl_lists_sid(output, "S-1-15-2-7")


def test_container_name_is_a_stable_moniker() -> None:
    """moniker 由它派生包 SID；改名等于换容器身份，所以要钉住字符集与长度。"""
    assert CONTAINER_NAME == "Minihns.WriteDeny"
    assert len(CONTAINER_NAME) <= 64
    assert set(CONTAINER_NAME) <= set(
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789."
    )


def test_container_temp_lives_under_the_package_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\tester\AppData\Local")

    temp = container_temp_dir()

    assert temp.parts[-4:] == ("Packages", CONTAINER_NAME, "AC", "Temp")


def test_stderr_is_decoded_lossily() -> None:
    """icacls 的输出在非英文控制台上可能不是 UTF-8：按 UTF-8 有损解码，不因解码失败丢原因。"""
    assert windows_backend._decode(b"ok\xff") == "ok\ufffd"


def test_launcher_exits_non_zero_off_windows(tmp_path: Path) -> None:
    """启动器自己 fail closed：`-m` 这条路在非 Windows 上必须给非零退出码。"""
    if WIN32:  # pragma: no cover - Windows 上启动器会真的起 AppContainer
        pytest.skip("Windows 上启动器可用，见 test_workspace_write_succeeds_and_outside_is_denied")
    completed = subprocess.run(
        [sys.executable, "-m", LAUNCHER_MODULE, "--workspace", str(tmp_path), "--", "echo hi"],
        capture_output=True,
        check=False,
    )

    assert completed.returncode == LAUNCH_FAILURE_EXIT
    assert "启动器" in completed.stderr.decode("utf-8", errors="replace")


def test_main_reports_the_launcher_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    if WIN32:  # pragma: no cover - Windows 上 main 会真的跑沙箱
        pytest.skip("Windows 上 main 可用")
    code = main(["--workspace", str(tmp_path), "--", "echo hi"])

    assert code == LAUNCH_FAILURE_EXIT
    assert "OS 写拒绝启动器" in capsys.readouterr().err


@pytest.mark.skipif(not WIN32, reason="AppContainer 只在 Windows 上可用")
def test_probe_runs_a_real_confined_command() -> None:
    WindowsAppContainerWriteDeny().probe()


@pytest.mark.skipif(not WIN32, reason="AppContainer 只在 Windows 上可用")
def test_workspace_write_succeeds_and_outside_is_denied(tmp_path: Path) -> None:
    provider = WindowsAppContainerWriteDeny()
    provider.probe()
    runner = Win32CommandRunner(write_deny=provider)

    inside = asyncio.run(
        runner.run(
            "echo inside > inside.txt",
            cwd=tmp_path,
            timeout_seconds=120,
            sandbox="workspace-write",
            os_write_deny=True,
        )
    )
    assert inside.exit_code == 0
    assert (tmp_path / "inside.txt").read_text(encoding="utf-8").strip() == "inside"

    outside = Path(os.environ["USERPROFILE"]) / f"minihns-s4-{os.getpid()}.txt"
    outside.unlink(missing_ok=True)
    denied = asyncio.run(
        runner.run(
            f"echo nope > {outside}",
            cwd=tmp_path,
            timeout_seconds=120,
            sandbox="workspace-write",
            os_write_deny=True,
        )
    )
    assert not outside.exists()
    assert denied.exit_code != 0
