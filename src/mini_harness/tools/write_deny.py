"""执行层的 OS 写拒绝 provider（m15b）。

它只回答一件事：把一条 shell 命令包成什么 argv。进程仍由 `CommandRunner` 起，
收容仍走 M15a；platform 差异集中在这一个可注入的缝里，测试可以注入 fake 而不真起沙箱。

S3 起同一层还负责**敏感路径读隔离**：`--os-write-deny` 开启时，`bash` 子进程读不到
`SENSITIVE_HOME_PATHS` 列出的家目录路径。S2 起同一层还**默认拒绝出站网络**：Linux 用
bwrap 的 `--unshare-net`，macOS 用 Seatbelt 的 `(deny network-outbound)`；需要联网的命令走
provider 的 `allow_network=True` 显式 opt-in。开关名仍是 `--os-write-deny`（改名会动 CLI 与
日志契约），语义扩张记在 ADR-0069 / ADR-0070。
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

# 读隔离清单：家目录下相对路径。`~/.gitconfig` 故意不在清单里——遮蔽它会让 `git`
# 丢掉用户名/邮箱与 `insteadOf`，而它不是凭据（ADR-0069）。
SENSITIVE_HOME_PATHS = (
    ".ssh",
    ".config/minihns",
    ".aws",
    ".kube",
    ".docker",
)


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


def sensitive_read_paths(home: Path | None = None) -> list[str]:
    """读隔离清单的绝对路径：只收**存在的目录**（不存在的不必遮蔽）。

    清单只由家目录与固定相对路径派生，模型入参与客户端参数扩展不了它；`home` 只为测试注入，
    生产路径永远是 `Path.home()`。每个路径先 realpath——Seatbelt 匹配解析后的路径，bwrap 的
    挂载点也必须与子进程看到的同一个解析结果。
    """
    base = Path.home() if home is None else home
    return [os.path.realpath(base / rel) for rel in SENSITIVE_HOME_PATHS if (base / rel).is_dir()]


def _macos_profile(roots: list[str], masked: list[str], allow_network: bool = False) -> str:
    allow = " ".join(f'(subpath "{sbpl_quote(root)}")' for root in roots)
    # SBPL 后写的规则覆盖先写的：deny 必须排在 `(allow default)` 之后。
    # 每个路径单列一条规则，不把多个 filter 塞进同一句（多 filter 的结合语义不直观）。
    deny_reads = "".join(f'(deny file-read* (subpath "{sbpl_quote(path)}"))\n' for path in masked)
    # 网络默认拒绝；opt-in 时在同一条 deny 之后补一条 allow（后写覆盖先写）。
    network = "(deny network-outbound)\n"
    if allow_network:
        network += "(allow network-outbound)\n"
    return (
        "(version 1)\n"
        "(allow default)\n"
        "(deny file-write*)\n"
        f'(allow file-write* {allow} (literal "/dev/null"))\n'
        f"{network}"
        f"{deny_reads}"
    )


class MacSeatbeltWriteDeny:
    """macOS：`sandbox-exec -p <profile> /bin/sh -c <command>`。"""

    def __init__(self, allow_network: bool = False) -> None:
        # 默认拒绝出站网络；要联网必须显式 opt-in（ADR-0070）。
        self._allow_network = allow_network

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
        profile = _macos_profile(
            writable_roots(workspace), sensitive_read_paths(), self._allow_network
        )
        return ConfinedCommand(argv=[executable, "-p", profile, "/bin/sh", "-c", command])


class LinuxBwrapWriteDeny:
    """Linux：只读根 + 工作区可写绑定 + 私有 PID/网络命名空间 + 敏感路径 tmpfs 遮蔽。"""

    def __init__(self, bwrap: str | None = None, allow_network: bool = False) -> None:
        self._bwrap = bwrap
        # 默认 `--unshare-net`；要联网必须显式 opt-in（ADR-0070）。
        self._allow_network = allow_network

    def _required(self) -> str:
        executable = self._bwrap if self._bwrap is not None else shutil.which(LINUX_BWRAP)
        if executable is None:
            raise SandboxUnavailable(
                f"找不到 {LINUX_BWRAP}：Linux 上的 OS 写拒绝需要部署安装 bubblewrap"
            )
        return executable

    def _flags(self) -> list[str]:
        flags = [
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
        if not self._allow_network:
            flags.append("--unshare-net")
        return flags

    def probe(self) -> None:
        executable = self._required()
        completed = subprocess.run(
            [executable, *self._flags(), *self._mask_flags(), "--", "/bin/true"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            check=False,
        )
        if completed.returncode != 0:
            detail = completed.stderr.decode("utf-8", errors="replace").strip()
            raise SandboxUnavailable(f"{LINUX_BWRAP} 探针失败：{detail}")

    def _mask_flags(self) -> list[str]:
        """敏感路径的读隔离：在只读根之上叠一个空 tmpfs，``cat`` 到的是「不存在」。

        遮蔽放在工作区 `--bind` **之后**：即使工作区恰好落在某个敏感路径里，也以遮蔽为准
        （ADR-0069 记了这项取舍）。
        """
        flags: list[str] = []
        for path in sensitive_read_paths():
            flags.extend(["--tmpfs", path])
        return flags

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
                *self._mask_flags(),
                "--",
                "/bin/sh",
                "-c",
                command,
            ]
        )


class UnavailableWriteDeny:
    """没有实现后端的平台：探针与包装都 fail closed。"""

    def probe(self) -> None:
        raise SandboxUnavailable("当前平台没有实现 OS 写拒绝后端")

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        raise SandboxUnavailable("当前平台没有实现 OS 写拒绝后端")


def write_deny_provider_for(
    platform: str | None = None, *, allow_network: bool = False
) -> WriteDenyProvider:
    """按平台选后端；未知平台一律 fail closed，不回退到未受限执行。

    `allow_network` 是显式 opt-in（默认关）：两个平台后端都默认拒绝 `bash` 子进程的出站网络。
    """
    name = sys.platform if platform is None else platform
    if name == "darwin":
        return MacSeatbeltWriteDeny(allow_network=allow_network)
    if name.startswith("linux"):
        return LinuxBwrapWriteDeny(allow_network=allow_network)
    if name == "win32":
        # 函数内 import 不是风格问题：`write_deny_windows` 反过来 import 本模块的
        # `ConfinedCommand`，模块级 import 会成环（本模块此时还没定义它）。
        from mini_harness.tools.write_deny_windows import WindowsAppContainerWriteDeny

        return WindowsAppContainerWriteDeny()
    return UnavailableWriteDeny()
