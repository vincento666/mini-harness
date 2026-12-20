"""seam ⑥：进程收容——收尾阶梯、登记表退出兜底、SIGTERM 与 Windows job（假 API）。"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from cli_blackbox import _cli_process
from mini_harness.tools import process_containment as pc
from mini_harness.tools.command_runner import PosixCommandRunner
from mini_harness.tools.process_containment import (
    GRACE_SECONDS,
    install_kill_on_close_job,
)

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="POSIX 收尾判据")


def _gone(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


async def _wait_gone(pid: int, timeout: float = 3.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if _gone(pid):
            return True
        await asyncio.sleep(0.05)
    return False


def _wait_gone_sync(pid: int, timeout: float = 3.0) -> bool:
    """同步版：宿主已经退出，但被杀的后代要等它的新父进程回收，`os.kill(pid, 0)` 在僵尸态
    仍会成功——判据是「有界窗口内不再存活」，不是「退出那一刻就已经消失」。"""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if _gone(pid):
            return True
        time.sleep(0.05)
    return False


@posix_only
async def test_a_term_friendly_command_gets_a_cleanup_window(tmp_path: Path) -> None:
    """收到 TERM 的命令能在宽限期内自己收尾，不走到 SIGKILL。"""
    marker = tmp_path / "cleaned.txt"
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        await PosixCommandRunner().run(
            f"trap 'echo cleaned > {marker}; exit 0' TERM; while :; do sleep 0.05; done",
            cwd=tmp_path,
            timeout_seconds=1,
            sandbox="workspace-write",
        )
    elapsed = time.monotonic() - started
    assert marker.read_text(encoding="utf-8").strip() == "cleaned"
    assert elapsed < GRACE_SECONDS + 1.0, f"不该走到 SIGKILL：{elapsed:.2f}s"


@posix_only
async def test_an_ignoring_command_is_killed_after_the_grace(tmp_path: Path) -> None:
    """忽略 TERM 的命令等满宽限期后被强杀，返回时组里已无进程。"""
    pidfile = tmp_path / "child.pid"
    sigint_before = signal.getsignal(signal.SIGINT)
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        await PosixCommandRunner().run(
            f"trap '' TERM; sleep 30 & echo $! > {pidfile}; wait",
            cwd=tmp_path,
            timeout_seconds=1,
            sandbox="workspace-write",
        )
    elapsed = time.monotonic() - started
    pid = int(pidfile.read_text(encoding="utf-8"))
    assert elapsed >= GRACE_SECONDS, f"没等满宽限期：{elapsed:.2f}s"
    assert await _wait_gone(pid), "返回时后代仍在运行"
    assert signal.getsignal(signal.SIGINT) is sigint_before, "收尾后 SIGINT 处理器没还回去"


@posix_only
async def test_a_leftover_tree_stays_registered_and_can_be_killed(tmp_path: Path) -> None:
    """命令正常退出但留下后台后代时，树继续登记，收尾能把它杀掉。"""
    pidfile = tmp_path / "leftover.pid"
    result = await PosixCommandRunner().run(
        f"sleep 30 >/dev/null 2>&1 & echo $! > {pidfile}",
        cwd=tmp_path,
        timeout_seconds=5,
        sandbox="workspace-write",
    )
    assert result.exit_code == 0
    pid = int(pidfile.read_text(encoding="utf-8"))
    assert not _gone(pid)
    pc.REGISTRY.kill_all()
    assert await _wait_gone(pid), "kill_all 之后后代仍在运行"


@posix_only
def test_atexit_kills_a_leftover_when_the_host_exits(tmp_path: Path) -> None:
    """宿主进程退出（Python 可观察路径）时，登记表里的树被收掉。"""
    pidfile = tmp_path / "atexit.pid"
    command = f"sleep 30 >/dev/null 2>&1 & echo $! > {pidfile}"
    run_line = (
        f"    await PosixCommandRunner().run({command!r}, "
        f"cwd=pathlib.Path({str(tmp_path)!r}), timeout_seconds=5, "
        "sandbox='workspace-write')\n"
    )
    script = (
        "import asyncio, pathlib\n"
        "from mini_harness.tools.command_runner import PosixCommandRunner\n"
        "async def main():\n"
        f"{run_line}"
        "asyncio.run(main())\n"
    )
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    subprocess.run([sys.executable, "-c", script], cwd=tmp_path, env=env, check=True, timeout=30)
    pid = int(pidfile.read_text(encoding="utf-8"))
    assert _wait_gone_sync(pid), "宿主退出后后台后代仍在运行"


@posix_only
def test_run_exits_143_and_reaps_the_tree_on_sigterm(tmp_path: Path) -> None:
    """`run` 收到 SIGTERM：先收树、再以 143 的语义自杀。"""
    workspace = tmp_path / "ws"
    workspace.mkdir()
    pidfile = tmp_path / "sigterm.pid"
    fixture = tmp_path / "fixture.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "跑一条长命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "name": "bash",
                            "arguments": {
                                "command": f"sleep 30 & echo $! > {pidfile}; wait",
                                "timeout_seconds": 600,
                            },
                        }
                    ],
                },
                {"content": "收到", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    proc = _cli_process(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        "--yes",
        cwd=tmp_path,
        workspace=workspace,
    )
    try:
        end = time.monotonic() + 30
        while not pidfile.exists() and time.monotonic() < end:
            time.sleep(0.05)
        assert pidfile.exists(), "命令没有起来"
        pid = int(pidfile.read_text(encoding="utf-8"))
        proc.send_signal(signal.SIGTERM)
        proc.communicate(timeout=20)
    finally:
        if proc.poll() is None:
            proc.kill()
    assert proc.returncode in (-signal.SIGTERM, 128 + signal.SIGTERM)
    assert _wait_gone_sync(pid), "宿主被 SIGTERM 之后后代仍在运行"


@posix_only
async def test_a_surviving_descendant_forces_the_kill_even_if_the_root_dies(
    tmp_path: Path,
) -> None:
    """根进程被 TERM 打死、后代忽略 TERM 时，仍要等满宽限期再 SIGKILL 整组。"""
    pidfile = tmp_path / "survivor.pid"
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        await PosixCommandRunner().run(
            f"(trap '' TERM; exec sleep 30) & echo $! > {pidfile}; sleep 30",
            cwd=tmp_path,
            timeout_seconds=1,
            sandbox="workspace-write",
        )
    elapsed = time.monotonic() - started
    pid = int(pidfile.read_text(encoding="utf-8"))
    assert elapsed >= GRACE_SECONDS, f"根进程一死就返回了：{elapsed:.2f}s"
    assert await _wait_gone(pid), "忽略 TERM 的后代仍在运行"


@posix_only
def test_sigint_during_cleanup_does_not_interrupt_it(tmp_path: Path) -> None:
    """收尾窗口内的 Ctrl-C 被忽略，清理继续跑完。

    用子进程跑：若 SIGINT 打断收尾，子进程会以 KeyboardInterrupt 退出（非零），
    断言失败；在主进程里注入信号则会把整个 pytest 会话打断，那不是判据在说话。
    """
    pidfile = tmp_path / "sigint.pid"
    command = f"trap '' TERM; sleep 30 & echo $! > {pidfile}; wait"
    script = (
        "import asyncio, os, pathlib, signal, sys\n"
        "from mini_harness.tools.command_runner import PosixCommandRunner\n"
        "async def main():\n"
        "    loop = asyncio.get_running_loop()\n"
        "    loop.call_later(1.5, os.kill, os.getpid(), signal.SIGINT)\n"
        "    try:\n"
        f"        await PosixCommandRunner().run({command!r}, "
        f"cwd=pathlib.Path({str(tmp_path)!r}), timeout_seconds=1, "
        "sandbox='workspace-write')\n"
        "    except TimeoutError:\n"
        "        return\n"
        "    sys.exit(3)\n"
        "asyncio.run(main())\n"
    )
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=tmp_path,
        env=env,
        timeout=30,
        capture_output=True,
        text=True,
    )
    pid = int(pidfile.read_text(encoding="utf-8"))
    try:
        assert proc.returncode == 0, (
            f"收尾被 SIGINT 打断：rc={proc.returncode}\n{proc.stderr[-400:]}"
        )
        assert _wait_gone_sync(pid), "收尾被 SIGINT 打断，后代仍在运行"
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(pid, signal.SIGKILL)


class _FakeJobApi:
    def __init__(self, fail_at: str | None = None) -> None:
        self.calls: list[str] = []
        self.fail_at = fail_at

    def create_job(self) -> int:
        self.calls.append("create")
        if self.fail_at == "create":
            raise OSError("boom")
        return 42

    def set_kill_on_close(self, handle: int) -> None:
        self.calls.append(f"set:{handle}")

    def assign_current_process(self, handle: int) -> None:
        self.calls.append(f"assign:{handle}")
        if self.fail_at == "assign":
            raise OSError("boom")

    def close(self, handle: int) -> None:
        self.calls.append(f"close:{handle}")


def test_install_job_wires_kill_on_close_before_assign(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pc, "_JOB_HANDLE", None)
    monkeypatch.setattr(pc, "_JOB_WARNED", False)
    api = _FakeJobApi()
    assert install_kill_on_close_job(api=api, platform="win32") is True
    assert api.calls == ["create", "set:42", "assign:42"]
    assert pc._CtypesJobApi._KILL_ON_JOB_CLOSE == 0x2000


def test_a_failed_job_install_warns_once_and_keeps_bash_usable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(pc, "_JOB_HANDLE", None)
    monkeypatch.setattr(pc, "_JOB_WARNED", False)
    api = _FakeJobApi(fail_at="create")
    assert install_kill_on_close_job(api=api, platform="win32") is False
    assert "job object 安装失败" in capsys.readouterr().err
    assert install_kill_on_close_job(api=_FakeJobApi(fail_at="create"), platform="win32") is False
    assert capsys.readouterr().err == ""


def test_job_install_is_a_noop_off_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pc, "_JOB_HANDLE", None)
    api = _FakeJobApi()
    assert install_kill_on_close_job(api=api, platform="darwin") is False
    assert api.calls == []
