"""Windows 的 OS 写拒绝后端（S4）：AppContainer + 工作区 ACL。

接口与 `write_deny.py` 同形：`probe()` 一次性证明可用，`confine()` 只回答「包成什么 argv」。
区别在 Windows 上**起进程不是一条 argv 能表达的事**——AppContainer 要把
`PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` 塞进 `STARTUPINFOEX`，而 `CommandRunner`
只认 `create_subprocess_exec` 的 argv。所以 `confine()` 返回的是**本模块自己的启动器**：
启动器（普通进程）建 AppContainer profile、给工作区补 ACL 与低完整性标签，再用
`CreateProcessW` 起真正被约束的子进程。

一手依据（Microsoft Learn，2026-12-15 取）：
`/windows/win32/secauthz/implementing-an-appcontainer` 的「Launching the AppContainer」一节给的就是
「`CreateAppContainerProfile` → `UpdateProcThreadAttribute(SECURITY_CAPABILITIES)` →
`CreateProcess(EXTENDED_STARTUPINFO_PRESENT)`」三步，且 `CreateProcess` 自己由属性派生
AppContainer 令牌，调用方不需要 `CreateRestrictedToken`；同页写明 AppContainer 的访问判定是
**双主体**（用户/组 SID 与包 SID 的交集）且 AppContainer 恒为 Low 完整性级别。
"""

from __future__ import annotations

import argparse
import ctypes
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from mini_harness.tools.command_runner import SandboxUnavailable
from mini_harness.tools.write_deny import ConfinedCommand

# AppContainer 的 moniker：包 SID 由它派生。改这个名字等于换一个容器身份（profile 会重建）。
CONTAINER_NAME = "Minihns.WriteDeny"
CONTAINER_DISPLAY_NAME = "minihns write-deny sandbox"
CONTAINER_DESCRIPTION = "OS write-deny sandbox for minihns bash"

LAUNCHER_MODULE = "mini_harness.tools.write_deny_windows"

# 启动器自己的失败码：与「子进程返回非零」区分开（后者是命令的结果，前者是沙箱起不来）。
LAUNCH_FAILURE_EXIT = 125

# AppContainer 从 Windows 8（6.2）起可用，更老的系统一律 fail closed。
MINIMUM_WINDOWS_VERSION = (6, 2)

# Win32 常量（数值取自 Win32 头文件，注释即来源）。
EXTENDED_STARTUPINFO_PRESENT = 0x00080000
STARTF_USESTDHANDLES = 0x00000100
PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES = 0x00020009
STD_INPUT_HANDLE = 0xFFFFFFF6
STD_OUTPUT_HANDLE = 0xFFFFFFF5
STD_ERROR_HANDLE = 0xFFFFFFF4
INFINITE = 0xFFFFFFFF
WAIT_OBJECT_0 = 0
# HRESULT_FROM_WIN32(ERROR_ALREADY_EXISTS=183) = 0x800700B7，按有符号 32 位读是负数。
HRESULT_ALREADY_EXISTS = -2147024713


class _SandboxSetupError(RuntimeError):
    """启动器侧的准备失败；由 `main()` 换算成 `LAUNCH_FAILURE_EXIT`，不让子进程照常跑。"""


def require_appcontainer_platform() -> None:
    """非 Windows 一律 fail closed：没有等价机制的平台不回退到未受限执行。"""
    if sys.platform != "win32":
        raise SandboxUnavailable("AppContainer 写拒绝后端只在 Windows 上可用")


def check_supported_windows(version: tuple[int, int]) -> None:
    """版本不够就 fail closed（AppContainer 需要 Windows 8 及以上）。"""
    if version < MINIMUM_WINDOWS_VERSION:
        raise SandboxUnavailable(
            f"AppContainer 需要 Windows {MINIMUM_WINDOWS_VERSION[0]}.{MINIMUM_WINDOWS_VERSION[1]}"
            f" 及以上，当前 {version[0]}.{version[1]}"
        )


def _windows_version() -> tuple[int, int]:  # pragma: no cover - Windows 专属
    getter = getattr(sys, "getwindowsversion", None)
    if getter is None:
        raise SandboxUnavailable("读不到 Windows 版本号")
    version = getter()
    return (version.major, version.minor)


def container_temp_dir() -> Path:
    """容器的临时目录：只放宽这一个目录，不动用户整个 `%TEMP%`。

    子进程的 `TMP` / `TEMP` 由启动器指到这里，`bash` 里写临时文件因此照常可用。
    """
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path(tempfile.gettempdir())
    return root / "Packages" / CONTAINER_NAME / "AC" / "Temp"


def _system32(executable: str) -> str:
    root = os.environ.get("SYSTEMROOT") or os.environ.get("WINDIR") or r"C:\Windows"
    return os.path.join(root, "System32", executable)


def acl_query_argv(path: Path) -> list[str]:
    """只读地列一个目录的现有 DACL（用来判断要不要再递归补一遍）。"""
    return [_system32("icacls.exe"), str(path)]


def acl_grant_argv(path: Path, sid: str) -> list[str]:
    """给目录补一条容器 SID 的继承 ACE：容器是双主体判定，光有用户 SID 不放行。"""
    return [
        _system32("icacls.exe"),
        str(path),
        "/grant",
        f"*{sid}:(OI)(CI)(M)",
        "/T",
        "/Q",
    ]


def integrity_label_argv(path: Path) -> list[str]:
    """把目录的强制完整性标签降到 Low：AppContainer 恒为 Low IL，写 Medium 对象会被拒。"""
    return [_system32("icacls.exe"), str(path), "/setintegritylevel", "(OI)(CI)L", "/T", "/Q"]


def acl_lists_sid(output: str, sid: str) -> bool:
    """`icacls` 的输出里是否已经列出这条 SID（省掉每条命令一次的递归补 ACL）。"""
    return sid.casefold() in output.casefold()


def launcher_argv(workspace: Path, command: str, python: str | None = None) -> list[str]:
    """启动器的 argv；`confine()` 与探针共用这一条形状。"""
    executable = python if python is not None else sys.executable
    return [
        executable,
        "-m",
        LAUNCHER_MODULE,
        "--workspace",
        os.path.realpath(workspace),
        "--",
        command,
    ]


def parse_launcher_args(argv: Sequence[str]) -> tuple[Path, str]:
    """启动器入参：`--workspace <dir> -- <command>`；命令整段只当字符串，不再解释。"""
    parser = argparse.ArgumentParser(prog="minihns-windows-sandbox", add_help=False)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    parsed = parser.parse_args(list(argv))
    command = list(parsed.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        raise SandboxUnavailable("启动器缺少要执行的命令")
    return Path(parsed.workspace), " ".join(command)


class WindowsAppContainerWriteDeny:
    """Windows：AppContainer profile + 工作区 ACL，子进程由本模块的启动器起。"""

    def __init__(self, python: str | None = None) -> None:
        self._python = python

    def probe(self) -> None:
        """探针跑一次**真实的**受限包装（不是「装了什么就算可用」）。"""
        require_appcontainer_platform()
        check_supported_windows(_windows_version())  # pragma: no cover - Windows 专属
        self._probe_confined()  # pragma: no cover - Windows 专属

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        """只做规划：约束发生在启动器里，编排进程不直接碰 Windows API。"""
        return ConfinedCommand(argv=launcher_argv(workspace, command, self._python))

    def _probe_confined(self) -> None:  # pragma: no cover - Windows 专属
        with tempfile.TemporaryDirectory(prefix="minihns-s4-probe-") as directory:
            argv = launcher_argv(Path(directory), "exit /b 0", self._python)
            completed = subprocess.run(argv, capture_output=True, check=False)
            if completed.returncode != 0:
                detail = _decode(completed.stderr).strip()
                raise SandboxUnavailable(f"AppContainer 探针失败：{detail}")


def _decode(raw: bytes) -> str:
    return raw.decode("utf-8", errors="replace")


class _StartupInfoW(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_uint32),
        ("lpReserved", ctypes.c_wchar_p),
        ("lpDesktop", ctypes.c_wchar_p),
        ("lpTitle", ctypes.c_wchar_p),
        ("dwX", ctypes.c_uint32),
        ("dwY", ctypes.c_uint32),
        ("dwXSize", ctypes.c_uint32),
        ("dwYSize", ctypes.c_uint32),
        ("dwXCountChars", ctypes.c_uint32),
        ("dwYCountChars", ctypes.c_uint32),
        ("dwFillAttribute", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("wShowWindow", ctypes.c_uint16),
        ("cbReserved2", ctypes.c_uint16),
        ("lpReserved2", ctypes.c_void_p),
        ("hStdInput", ctypes.c_void_p),
        ("hStdOutput", ctypes.c_void_p),
        ("hStdError", ctypes.c_void_p),
    ]


class _StartupInfoExW(ctypes.Structure):
    _fields_ = [
        ("StartupInfo", _StartupInfoW),
        ("lpAttributeList", ctypes.c_void_p),
    ]


class _SecurityCapabilities(ctypes.Structure):
    _fields_ = [
        ("AppContainerSid", ctypes.c_void_p),
        ("Capabilities", ctypes.c_void_p),
        ("CapabilityCount", ctypes.c_uint32),
        ("Reserved", ctypes.c_uint32),
    ]


class _ProcessInformation(ctypes.Structure):
    _fields_ = [
        ("hProcess", ctypes.c_void_p),
        ("hThread", ctypes.c_void_p),
        ("dwProcessId", ctypes.c_uint32),
        ("dwThreadId", ctypes.c_uint32),
    ]


def _load_win32() -> Any:  # pragma: no cover - Windows 专属
    """按需加载 Win32 函数；缺符号（老系统）交给调用方 fail closed。"""
    win_dll = getattr(ctypes, "WinDLL", None)
    if win_dll is None:
        raise _SandboxSetupError("当前 Python 没有 WinDLL")
    kernel32 = win_dll("kernel32", use_last_error=True)
    userenv = win_dll("userenv", use_last_error=True)
    advapi32 = win_dll("advapi32", use_last_error=True)

    kernel32.CreateProcessW.restype = ctypes.c_int
    kernel32.CreateProcessW.argtypes = [
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.POINTER(_StartupInfoExW),
        ctypes.POINTER(_ProcessInformation),
    ]
    kernel32.InitializeProcThreadAttributeList.restype = ctypes.c_int
    kernel32.InitializeProcThreadAttributeList.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    kernel32.DeleteProcThreadAttributeList.restype = None
    kernel32.DeleteProcThreadAttributeList.argtypes = [ctypes.c_void_p]
    kernel32.UpdateProcThreadAttribute.restype = ctypes.c_int
    kernel32.GetStdHandle.restype = ctypes.c_void_p
    kernel32.GetStdHandle.argtypes = [ctypes.c_uint32]
    kernel32.WaitForSingleObject.restype = ctypes.c_uint32
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel32.GetExitCodeProcess.restype = ctypes.c_int
    kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    kernel32.CloseHandle.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]

    userenv.CreateAppContainerProfile.restype = ctypes.c_long
    userenv.CreateAppContainerProfile.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    userenv.DeriveAppContainerSidFromAppContainerName.restype = ctypes.c_long
    userenv.DeriveAppContainerSidFromAppContainerName.argtypes = [
        ctypes.c_wchar_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    advapi32.ConvertSidToStringSidW.restype = ctypes.c_int
    advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]

    return {
        "kernel32": kernel32,
        "userenv": userenv,
        "advapi32": advapi32,
    }


def _ensure_container_sid(api: Any) -> ctypes.c_void_p:  # pragma: no cover - Windows 专属
    """建 profile 或复用既有 profile，拿回包 SID。"""
    userenv = api["userenv"]
    sid = ctypes.c_void_p()
    hresult = userenv.CreateAppContainerProfile(
        CONTAINER_NAME,
        CONTAINER_DISPLAY_NAME,
        CONTAINER_DESCRIPTION,
        None,
        0,
        ctypes.byref(sid),
    )
    if hresult < 0:
        if hresult != HRESULT_ALREADY_EXISTS:
            code = hresult & 0xFFFFFFFF
            raise _SandboxSetupError(f"CreateAppContainerProfile 失败：0x{code:08X}")
        hresult = userenv.DeriveAppContainerSidFromAppContainerName(
            CONTAINER_NAME, ctypes.byref(sid)
        )
        if hresult < 0:
            raise _SandboxSetupError(
                f"DeriveAppContainerSidFromAppContainerName 失败：0x{hresult & 0xFFFFFFFF:08X}"
            )
    if not sid.value:
        raise _SandboxSetupError("AppContainer profile 没有给出包 SID")
    return sid


def _sid_to_string(api: Any, sid: ctypes.c_void_p) -> str:  # pragma: no cover - Windows 专属
    buffer = ctypes.c_void_p()
    advapi32 = api["advapi32"]
    if not advapi32.ConvertSidToStringSidW(sid, ctypes.byref(buffer)):
        raise _SandboxSetupError("ConvertSidToStringSidW 失败")
    try:
        return str(ctypes.wstring_at(buffer))
    finally:
        api["kernel32"].LocalFree(buffer)


def _apply_acl(path: Path, sid: str) -> None:  # pragma: no cover - Windows 专属
    """先看 SID 在不在；不在才做一次递归（每条命令都递归会拖垮大仓库）。"""
    query = subprocess.run(acl_query_argv(path), capture_output=True, check=False)
    if query.returncode == 0 and acl_lists_sid(_decode(query.stdout), sid):
        return
    for argv in (acl_grant_argv(path, sid), integrity_label_argv(path)):
        completed = subprocess.run(argv, capture_output=True, check=False)
        if completed.returncode != 0:
            detail = _decode(completed.stderr).strip()
            raise _SandboxSetupError(f"补 ACL 失败（{Path(argv[0]).name} {path}）：{detail}")


def _create_appcontainer_process(  # pragma: no cover - Windows 专属
    api: Any, sid: ctypes.c_void_p, workspace: Path, command: str
) -> int:
    kernel32 = api["kernel32"]
    size = ctypes.c_size_t(0)
    kernel32.InitializeProcThreadAttributeList(None, 1, 0, ctypes.byref(size))
    if not size.value:
        raise _SandboxSetupError("InitializeProcThreadAttributeList 没有给出缓冲区大小")
    buffer = ctypes.create_string_buffer(size.value)
    attribute_list = ctypes.cast(buffer, ctypes.c_void_p)
    if not kernel32.InitializeProcThreadAttributeList(attribute_list, 1, 0, ctypes.byref(size)):
        raise _SandboxSetupError(f"InitializeProcThreadAttributeList 失败：{_last_error()}")
    try:
        capabilities = _SecurityCapabilities(
            AppContainerSid=sid.value,
            Capabilities=None,
            CapabilityCount=0,
            Reserved=0,
        )
        if not kernel32.UpdateProcThreadAttribute(
            attribute_list,
            0,
            PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES,
            ctypes.byref(capabilities),
            ctypes.sizeof(capabilities),
            None,
            None,
        ):
            raise _SandboxSetupError(f"UpdateProcThreadAttribute 失败：{_last_error()}")

        startup = _StartupInfoExW()
        startup.StartupInfo.cb = ctypes.sizeof(_StartupInfoExW)
        startup.StartupInfo.dwFlags = STARTF_USESTDHANDLES
        startup.StartupInfo.hStdInput = kernel32.GetStdHandle(STD_INPUT_HANDLE)
        startup.StartupInfo.hStdOutput = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
        startup.StartupInfo.hStdError = kernel32.GetStdHandle(STD_ERROR_HANDLE)
        startup.lpAttributeList = attribute_list

        comspec = os.environ.get("COMSPEC") or _system32("cmd.exe")
        command_line = ctypes.create_unicode_buffer(f'"{comspec}" /c {command}')
        process = _ProcessInformation()
        started = kernel32.CreateProcessW(
            None,
            command_line,
            None,
            None,
            1,
            EXTENDED_STARTUPINFO_PRESENT,
            None,
            str(workspace),
            ctypes.byref(startup),
            ctypes.byref(process),
        )
        if not started:
            raise _SandboxSetupError(f"CreateProcessW 失败：{_last_error()}")
        try:
            waited = kernel32.WaitForSingleObject(process.hProcess, INFINITE)
            if waited != WAIT_OBJECT_0:
                raise _SandboxSetupError(f"WaitForSingleObject 失败：{_last_error()}")
            exit_code = ctypes.c_uint32(0)
            if not kernel32.GetExitCodeProcess(process.hProcess, ctypes.byref(exit_code)):
                raise _SandboxSetupError(f"GetExitCodeProcess 失败：{_last_error()}")
            return int(exit_code.value)
        finally:
            if process.hThread:
                kernel32.CloseHandle(process.hThread)
            if process.hProcess:
                kernel32.CloseHandle(process.hProcess)
    finally:
        kernel32.DeleteProcThreadAttributeList(attribute_list)


def _last_error() -> int:  # pragma: no cover - Windows 专属
    getter = getattr(ctypes, "get_last_error", None)
    return int(getter()) if getter is not None else 0


def _run_confined(workspace: Path, command: str) -> int:  # pragma: no cover - Windows 专属
    """启动器主体：建 profile → 补 ACL → 起 AppContainer 子进程 → 透传退出码。"""
    api = _load_win32()
    sid = _ensure_container_sid(api)
    sid_text = _sid_to_string(api, sid)
    temp = container_temp_dir()
    temp.mkdir(parents=True, exist_ok=True)
    for target in (workspace, temp):
        _apply_acl(target, sid_text)
    os.environ["TMP"] = str(temp)
    os.environ["TEMP"] = str(temp)
    return _create_appcontainer_process(api, sid, workspace, command)


def main(argv: Sequence[str] | None = None) -> int:
    """`python -m mini_harness.tools.write_deny_windows` 的入口；失败一律非零。"""
    args = sys.argv[1:] if argv is None else argv
    try:
        workspace, command = parse_launcher_args(args)
        require_appcontainer_platform()
    except SandboxUnavailable as exc:
        print(f"OS 写拒绝启动器：{exc}", file=sys.stderr)
        return LAUNCH_FAILURE_EXIT
    return _launch(workspace, command)  # pragma: no cover - Windows 专属


def _launch(workspace: Path, command: str) -> int:  # pragma: no cover - Windows 专属
    try:
        return _run_confined(workspace, command)
    except _SandboxSetupError as exc:
        print(f"OS 写拒绝启动器：{exc}", file=sys.stderr)
        return LAUNCH_FAILURE_EXIT


if __name__ == "__main__":  # pragma: no cover - 只有 `-m` 启动这条路径走它
    raise SystemExit(main())
