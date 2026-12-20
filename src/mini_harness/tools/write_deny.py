"""执行层的 OS 写拒绝 provider（m15b）。

它只回答一件事：把一条 shell 命令包成什么 argv。进程仍由 `CommandRunner` 起，
收容仍走 M15a；platform 差异集中在这一个可注入的缝里，测试可以注入 fake 而不真起沙箱。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from mini_harness.tools.command_runner import SandboxUnavailable

# 探针跑一次真实受限包装（不是「文件存在即认为可用」）。
MACOS_SANDBOX_EXEC = "sandbox-exec"
LINUX_BWRAP = "bwrap"

# Seatbelt 的最小 profile：探针只证明 sandbox-exec 能起进程；实跑用 workspace 的可写根。
_MACOS_PROBE_PROFILE = "(version 1)(allow default)(deny file-write*)"


class WriteDenyProvider(Protocol):
    """平台后端：一次性探针 + 把命令包成受限 argv。"""

    def probe(self) -> None: ...

    def confine(self, command: str, workspace: Path) -> ConfinedCommand: ...


@dataclass(frozen=True)
class ConfinedCommand:
    """包装后的 argv：直接交给 `create_subprocess_exec`。"""

    argv: list[str]


def sbpl_quote(value: str) -> str:
    """SBPL 字符串转义：反斜杠与引号，插进 profile 前必须过一遍。"""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def writable_roots(workspace: Path) -> list[str]:
    """可写根清单：工作区根、系统临时目录、`/tmp` 的真实路径（去重后保序）。

    Seatbelt 匹配解析后的路径，所以每个根都先 realpath；清单只由会话事实派生，
    模型入参与客户端参数扩展不了它。
    """
    roots = [os.path.realpath(workspace)]
    for candidate in (tempfile.gettempdir(), "/tmp"):
        resolved = os.path.realpath(candidate)
        if resolved not in roots:
            roots.append(resolved)
    return roots


def macos_seatbelt_profile(workspace: Path) -> str:
    """只由工作区派生 profile 文本；不查 `sandbox-exec`、不起进程（文本可跨平台断言）。"""
    allow = " ".join(f'(subpath "{sbpl_quote(root)}")' for root in writable_roots(workspace))
    return (
        "(version 1)\n"
        "(allow default)\n"
        "(deny file-write*)\n"
        f'(allow file-write* {allow} (literal "/dev/null"))\n'
    )


class MacSeatbeltWriteDeny:
    """macOS：`sandbox-exec -p <profile> /bin/sh -c <command>`。"""

    def probe(self) -> None:
        executable = shutil.which(MACOS_SANDBOX_EXEC)
        if executable is None:
            raise SandboxUnavailable(f"找不到 {MACOS_SANDBOX_EXEC}：OS 写拒绝不可用")
        completed = subprocess.run(
            [executable, "-p", _MACOS_PROBE_PROFILE, "/bin/sh", "-c", "true"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            check=False,
        )
        if completed.returncode != 0:
            detail = completed.stderr.decode("utf-8", errors="replace").strip()
            raise SandboxUnavailable(f"{MACOS_SANDBOX_EXEC} 探针失败：{detail}")

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        executable = shutil.which(MACOS_SANDBOX_EXEC)
        if executable is None:
            raise SandboxUnavailable(f"找不到 {MACOS_SANDBOX_EXEC}：OS 写拒绝不可用")
        return ConfinedCommand(
            argv=[executable, "-p", macos_seatbelt_profile(workspace), "/bin/sh", "-c", command]
        )


class LinuxBwrapWriteDeny:
    """Linux：只读根 + 工作区可写绑定 + 私有 PID 命名空间。"""

    def __init__(self, bwrap: str | None = None) -> None:
        self._bwrap = bwrap

    def _required(self) -> str:
        executable = self._bwrap if self._bwrap is not None else shutil.which(LINUX_BWRAP)
        if executable is None:
            raise SandboxUnavailable(
                f"找不到 {LINUX_BWRAP}：Linux 上的 OS 写拒绝需要部署安装 bubblewrap"
            )
        return executable

    def _flags(self) -> list[str]:
        return [
            "--ro-bind",
            "/",
            "/",
            "--dev",
            "/dev",
            "--proc",
            "/proc",
            "--unshare-pid",
            "--die-with-parent",
            "--tmpfs",
            "/tmp",
            "--setenv",
            "TMPDIR",
            "/tmp",
        ]

    def probe(self) -> None:
        executable = self._required()
        completed = subprocess.run(
            [executable, *self._flags(), "--", "/bin/true"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            check=False,
        )
        if completed.returncode != 0:
            detail = completed.stderr.decode("utf-8", errors="replace").strip()
            raise SandboxUnavailable(f"{LINUX_BWRAP} 探针失败：{detail}")

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        executable = self._required()
        root = os.path.realpath(workspace)
        return ConfinedCommand(
            argv=[
                executable,
                *self._flags(),
                "--bind",
                root,
                root,
                "--",
                "/bin/sh",
                "-c",
                command,
            ]
        )


class UnavailableWriteDeny:
    """没有实现后端的平台（Windows）：探针与包装都 fail closed。"""

    def probe(self) -> None:
        raise SandboxUnavailable("当前平台没有实现 OS 写拒绝后端")

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        raise SandboxUnavailable("当前平台没有实现 OS 写拒绝后端")


def write_deny_provider_for(platform: str | None = None) -> WriteDenyProvider:
    """按平台选后端；未知平台一律 fail closed，不回退到未受限执行。"""
    name = sys.platform if platform is None else platform
    if name == "darwin":
        return MacSeatbeltWriteDeny()
    if name.startswith("linux"):
        return LinuxBwrapWriteDeny()
    return UnavailableWriteDeny()
