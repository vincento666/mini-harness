"""进程树收容：活动树登记、退出收尾、SIGTERM → grace → SIGKILL 阶梯与平台强杀原语。

这是「收自己启动的进程」，不是围栏。边界见 ADR-0045 / 0046：POSIX 上宿主被 SIGKILL
之后不保证无残留（macOS 与 DSH 一致），Windows 靠 kill-on-close job 兜住（ADR-0044）。
"""

from __future__ import annotations

import asyncio
import atexit
import contextlib
import os
import signal
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from typing import Any, Protocol, cast

#: SIGTERM 之后等命令自己退出的宽限期（对齐 DSH 的 `graceMs` 默认 3000ms）。
GRACE_SECONDS = 3.0
#: SIGKILL 之后等整组消失的上界；到点只告警，不改工具结果。
KILL_WAIT_SECONDS = 2.0
_POLL_SECONDS = 0.02


class _TreeRegistry:
    """宿主当前拥有的进程树；第一次登记时装上 `atexit` 钩子。"""

    def __init__(self) -> None:
        self._trees: dict[int, str] = {}
        self._armed = False

    def track(self, pid: int, platform: str) -> None:
        if not self._armed:
            atexit.register(self.kill_all)
            self._armed = True
        self._trees[pid] = platform

    def release(self, pid: int) -> None:
        self._trees.pop(pid, None)

    def release_if_tree_gone(self, pid: int, platform: str) -> None:
        """正常结束时只注销已经死透的树；留着后代的组继续登记，退出时兜底收掉。

        Windows 没有组探活（与 DSH 一致），job 已装时后代的归属由 job 负责，直接注销。
        """
        if platform != "win32" and _group_alive(pid):
            return  # pragma: no cover - POSIX 专属
        self.release(pid)

    def kill_all(self) -> None:
        """退出阶段同步强杀全部登记树；任何一棵失败都不影响其余与退出码。"""
        for pid, platform in list(self._trees.items()):
            with contextlib.suppress(Exception):
                kill_now(pid, platform)
        self._trees.clear()


REGISTRY = _TreeRegistry()


# POSIX 专属原语：`--platform win32` 的 typeshed 里没有 `os.killpg` 与 `signal.SIGKILL`。
# 经 getattr 取值，两种平台模式下的 mypy 都不需要一边必需、另一边失效的 `type: ignore`；
# cast 只补类型，POSIX 上取到的仍是原生对象，且只在 POSIX 分支触达，行为不变。
def _posix_killpg(pid: int, sig: int) -> None:
    killpg = cast(Callable[[int, int], None], getattr(os, "killpg", None))
    killpg(pid, sig)


def _posix_sigkill() -> int:
    return cast(int, getattr(signal, "SIGKILL", None))


def kill_now(pid: int, platform: str) -> None:
    """同步强杀一棵树；只用于退出阶段，失败由调用方吞掉。"""
    if pid <= 0:
        return
    if platform == "win32":  # pragma: no cover - Windows 专属，POSIX 门禁机上不可达
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return
    with contextlib.suppress(  # pragma: no cover - POSIX 专属
        ProcessLookupError, PermissionError
    ):
        _posix_killpg(pid, _posix_sigkill())


def _signal_group(pid: int, sig: int) -> None:
    if sys.platform == "win32":  # pragma: no cover - Windows 专属，POSIX 门禁机上不可达
        # win32 没有进程组，`os.killpg` 根本不存在；整棵树仍用同一条 taskkill 收。
        kill_now(pid, "win32")
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        _posix_killpg(pid, sig)


def _group_alive(pid: int) -> bool:
    if sys.platform == "win32":  # pragma: no cover - Windows 专属，POSIX 门禁机上不可达
        return _windows_process_alive(pid)
    try:
        _posix_killpg(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _windows_process_alive(pid: int) -> bool:  # pragma: no cover - Windows 专属
    """win32 没有组探活：只判这个 pid（`os.kill(pid, 0)` 在 Windows 上会真的杀进程）。"""
    import ctypes

    # `WinDLL` 只在 win32 的 typeshed 里存在；getattr 让 POSIX 与 Windows 两种 mypy 口径都不报。
    win_dll = cast(Callable[..., Any], getattr(ctypes, "WinDLL", None))
    kernel32 = win_dll("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    process_query_limited_information = 0x1000
    still_active = 259
    handle = kernel32.OpenProcess(process_query_limited_information, False, pid)
    if not handle:
        return False
    try:
        code = ctypes.c_uint32()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == still_active
    finally:
        kernel32.CloseHandle(handle)


@contextlib.contextmanager
def _ignoring_sigint() -> Iterator[None]:  # pragma: no cover - POSIX 专属
    """收尾窗口内忽略 Ctrl-C：半棵树比多等几秒更糟。非主线程装不了处理器，直接放行。"""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


async def _wait_group(  # pragma: no cover - POSIX 专属
    process: asyncio.subprocess.Process, pid: int, timeout: float
) -> bool:
    """等直接子进程被回收且整组消失；`returncode` 非空即已 waitpid 回收。"""
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while True:
        if process.returncode is not None and not _group_alive(pid):
            return True
        if loop.time() >= end:
            return process.returncode is not None and not _group_alive(pid)
        await asyncio.sleep(_POLL_SECONDS)


async def terminate_tree(process: asyncio.subprocess.Process, platform: str) -> None:
    """按 TERM → grace → KILL 收掉整棵树，返回时尽量已静默。"""
    pid = process.pid
    if pid is None:
        return
    if platform == "win32":  # pragma: no cover - Windows 专属，POSIX 门禁机上不可达
        await _taskkill(pid)
        await _wait_root(process, KILL_WAIT_SECONDS)
        return
    with _ignoring_sigint():  # pragma: no cover - POSIX 专属
        _signal_group(pid, signal.SIGTERM)
        if await _wait_group(process, pid, GRACE_SECONDS):
            return
        _signal_group(pid, _posix_sigkill())
        if not await _wait_group(process, pid, KILL_WAIT_SECONDS):
            # 有界地收一下直接子进程的传输层；不能无界等——它可能还活着。
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(process.wait(), 0.1)
            sys.stderr.write(f"进程树 {pid} 在 SIGKILL 后仍可见\n")


async def _taskkill(pid: int) -> None:  # pragma: no cover - Windows 专属
    try:
        killer = await asyncio.create_subprocess_exec(
            "taskkill",
            "/PID",
            str(pid),
            "/T",
            "/F",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except FileNotFoundError:
        return
    await killer.wait()


async def _wait_root(
    process: asyncio.subprocess.Process, timeout: float
) -> None:  # pragma: no cover - Windows 专属
    """Windows 没有组探活，直接子进程退出就是可观察边界（与 DSH 一致）。"""
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(process.wait(), timeout)


class JobApi(Protocol):
    """Windows job object 的最小操作集；测试注入假实现，真实现走 ctypes。"""

    def create_job(self) -> int: ...

    def set_kill_on_close(self, handle: int) -> None: ...

    def assign_current_process(self, handle: int) -> None: ...

    def close(self, handle: int) -> None: ...


_JOB_HANDLE: int | None = None
_JOB_WARNED = False


def install_kill_on_close_job(*, api: JobApi | None = None, platform: str | None = None) -> bool:
    """把宿主自己放进 kill-on-close job；失败只告警一次并返回 False（fail-open）。"""
    global _JOB_HANDLE, _JOB_WARNED
    target = sys.platform if platform is None else platform
    if target != "win32":
        return False
    if _JOB_HANDLE is not None:
        return True
    impl = api if api is not None else _ctypes_job_api()
    handle = 0
    try:
        handle = impl.create_job()
        impl.set_kill_on_close(handle)
        impl.assign_current_process(handle)
    except Exception:
        if handle:
            with contextlib.suppress(Exception):
                impl.close(handle)
        if not _JOB_WARNED:
            _JOB_WARNED = True
            sys.stderr.write("job object 安装失败：宿主被硬杀时子进程可能残留\n")
        return False
    _JOB_HANDLE = handle
    return True


class _CtypesJobApi:  # pragma: no cover - Windows 专属，POSIX 门禁机上不可构造
    """ctypes 封装；只在 win32 上构造。句柄不显式关闭——最后一个句柄关闭即硬杀触发器。"""

    _KILL_ON_JOB_CLOSE = 0x2000
    _EXTENDED_LIMIT_INFORMATION = 9

    def __init__(self) -> None:
        import ctypes

        self._ctypes = ctypes
        # `WinDLL` 与 `get_last_error` 只在 win32 的 typeshed 里存在；getattr 让 POSIX 与
        # `--platform win32` 两种 mypy 口径都不需要平台相关的 `type: ignore`，cast 只补类型。
        self._get_last_error = cast(Callable[[], int], getattr(ctypes, "get_last_error", None))
        win_dll = cast(Callable[..., Any], getattr(ctypes, "WinDLL", None))
        kernel32 = win_dll("kernel32", use_last_error=True)
        self._kernel32 = kernel32

        class _Basic(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.c_uint32),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", ctypes.c_uint32),
                ("SchedulingClass", ctypes.c_uint32),
            ]

        class _IoCounters(ctypes.Structure):
            _fields_ = [
                (name, ctypes.c_uint64)
                for name in (
                    "ReadOperationCount",
                    "WriteOperationCount",
                    "OtherOperationCount",
                    "ReadTransferCount",
                    "WriteTransferCount",
                    "OtherTransferCount",
                )
            ]

        class _Extended(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", _Basic),
                ("IoInfo", _IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        self._extended = _Extended
        kernel32.CreateJobObjectW.restype = ctypes.c_void_p
        kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        kernel32.SetInformationJobObject.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_uint32,
        ]
        kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    def create_job(self) -> int:
        handle = self._kernel32.CreateJobObjectW(None, None)
        if not handle:
            raise OSError(self._get_last_error(), "CreateJobObjectW")
        return int(handle)

    def set_kill_on_close(self, handle: int) -> None:
        info = self._extended()
        info.BasicLimitInformation.LimitFlags = self._KILL_ON_JOB_CLOSE
        ok = self._kernel32.SetInformationJobObject(
            handle,
            self._EXTENDED_LIMIT_INFORMATION,
            self._ctypes.byref(info),
            self._ctypes.sizeof(info),
        )
        if not ok:
            raise OSError(self._get_last_error(), "SetInformationJobObject")

    def assign_current_process(self, handle: int) -> None:
        ok = self._kernel32.AssignProcessToJobObject(handle, self._kernel32.GetCurrentProcess())
        if not ok:
            raise OSError(self._get_last_error(), "AssignProcessToJobObject")

    def close(self, handle: int) -> None:
        self._kernel32.CloseHandle(handle)


def _ctypes_job_api() -> JobApi:  # pragma: no cover - Windows 专属
    return _CtypesJobApi()


@contextlib.contextmanager
def sigterm_cleanup() -> Iterator[None]:
    """run/serve/chat 的 SIGTERM：先收树，再恢复默认处理器并重新自杀（退出码保持 143）。"""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = signal.getsignal(signal.SIGTERM)

    def handle(signum: int, frame: object) -> None:
        REGISTRY.kill_all()
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        os.kill(os.getpid(), signal.SIGTERM)

    signal.signal(signal.SIGTERM, handle)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)
