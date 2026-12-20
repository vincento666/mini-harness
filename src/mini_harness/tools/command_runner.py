"""外部命令执行缝：平台 adapter + fail-closed 的不可用异常。"""

from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

from mini_harness.credentials import sanitized_environ
from mini_harness.tools.process_containment import (
    REGISTRY,
    install_kill_on_close_job,
    terminate_tree,
)

if TYPE_CHECKING:
    from mini_harness.components import ComponentInfo
    from mini_harness.tools.write_deny import WriteDenyProvider


class SandboxUnavailable(RuntimeError):
    """当前平台没有可用的受限 runner；调用方必须 fail closed，不得回退到未受限执行。"""


@dataclass(frozen=True)
class CommandResult:
    exit_code: int
    output: str


class CommandRunner(Protocol):
    """`bash` 只认这个缝；测试可注入 spy / unavailable runner。"""

    @property
    def info(self) -> ComponentInfo: ...

    platform: str

    async def run(
        self,
        command: str,
        *,
        cwd: Path,
        timeout_seconds: int,
        sandbox: str,
        os_write_deny: bool = False,
        # 这一跑配置的 `api_key_env` 名（自定义 provider / `--api-key-env`）：子进程 env 里要去掉。
        secret_names: Collection[str] = (),
    ) -> CommandResult: ...


class _SubprocessRunner:
    """两个平台 adapter 的共同实现；平台差异只在进程组与收树手段。"""

    platform: str

    def __init__(self, write_deny: WriteDenyProvider | None = None) -> None:
        # `None` 是「没装配写拒绝后端」：开启开关时它必须 fail closed，不能静默透传。
        self._write_deny = write_deny

    @property
    def info(self) -> ComponentInfo:
        # 惰性导入：components.py 在模块级 import 本模块，这里反过来 import 会成环；
        # 属性只在构造清单时读一次，不在执行热路径上。
        from mini_harness.components import COMPONENT_VERSION, ComponentInfo, config_hash

        return ComponentInfo(f"runner/{self.platform}", COMPONENT_VERSION, config_hash({}))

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
        if self.platform == "win32":
            install_kill_on_close_job()
        shell_kwargs: dict[str, Any] = {}
        # 密钥只属于宿主：子进程环境里去掉已知名（预设默认名 + 受管文件键 + 这一跑的自定义名）。
        child_env = sanitized_environ(os.environ, extra_names=secret_names)
        if self.platform != "win32":
            shell_kwargs["start_new_session"] = True
        if os_write_deny and sandbox == "workspace-write":
            provider = self._write_deny
            if provider is None:
                raise SandboxUnavailable("没有装配 OS 写拒绝后端")
            confined = provider.confine(command, cwd)
            process = await asyncio.create_subprocess_exec(
                *confined.argv,
                cwd=str(cwd),
                env=child_env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                **shell_kwargs,
            )
        else:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=str(cwd),
                env=child_env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                **shell_kwargs,
            )
        REGISTRY.track(process.pid, self.platform)
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_seconds)
        except TimeoutError:
            await terminate_tree(process, self.platform)
            raise
        except asyncio.CancelledError:
            await terminate_tree(process, self.platform)
            raise
        finally:
            REGISTRY.release_if_tree_gone(process.pid, self.platform)
        output = stdout.decode("utf-8", errors="replace") + stderr.decode("utf-8", errors="replace")
        return CommandResult(exit_code=process.returncode or 0, output=output)


class Win32CommandRunner(_SubprocessRunner):
    platform = "win32"


class PosixCommandRunner(_SubprocessRunner):
    platform = "posix"


def default_command_runner(write_deny: WriteDenyProvider | None = None) -> CommandRunner:
    """按运行平台选 adapter；不在运行时把 posix adapter 塞给 win32。"""
    if sys.platform == "win32":
        return Win32CommandRunner(write_deny)  # pragma: no cover - Windows 专属
    return PosixCommandRunner(write_deny)
