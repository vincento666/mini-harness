"""`bash` 的执行契约：经平台 shell 跑一条命令，工作目录固定为工作区根（ADR-0009）。"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

from pydantic import Field

from mini_harness.tools.command_runner import (
    CommandRunner,
    default_command_runner,
)
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.log_policy import PASSTHROUGH
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolResult

DEFAULT_TIMEOUT_SECONDS = 30
MAX_TIMEOUT_SECONDS = 600
OUTPUT_LIMIT_BYTES = 16 * 1024
TRUNCATION_MARK = "[output truncated; full output: "

SHELL_FORM_POSIX = "/bin/sh -c"


def shell_form() -> str:
    """`bash` 实际用来执行命令的 shell 形态（ADR-0009）。

    不写死：Windows 上 `create_subprocess_shell` 用的是 `COMSPEC`，所以这里也读它——被改写时
    记录值才跟实际执行的那条一致；POSIX 一边 `create_subprocess_shell` 固定落 `/bin/sh`。
    """
    if sys.platform == "win32":
        return f"{os.path.basename(os.environ.get('COMSPEC', 'cmd.exe'))} /c"  # pragma: no cover
    return SHELL_FORM_POSIX


def platform_facts() -> dict[str, str]:
    """进 `session/start` 的平台事实：`os` 与 `shell`（ADR-0029）。

    shell 这份事实住在知道它的这一层——`run_bash` 就是按它起进程的；CLI 只负责把它写下去，
    不再自己判一次平台（两处判断同一件事早晚分叉）。
    """
    return {"os": os.name, "shell": shell_form()}


def bound_bash_content(content: str, workspace: Path) -> str:
    """进日志的结果有界：超限保留尾部，完整内容落工作区 spill，结果只留 marker + 相对路径。"""
    encoded = content.encode("utf-8")
    if len(encoded) <= OUTPUT_LIMIT_BYTES:
        return content
    tail = encoded[-OUTPUT_LIMIT_BYTES:].decode("utf-8", errors="ignore")
    digest = hashlib.sha256(encoded).hexdigest()[:16]
    root = workspace.resolve()
    spill = (workspace / ".mini-harness" / "spill" / f"bash-{digest}.txt").resolve()
    if not spill.is_relative_to(root):
        raise OSError(f"spill 路径越出工作区：{spill}")
    try:
        spill.parent.mkdir(parents=True, exist_ok=True)
        spill.write_text(content, encoding="utf-8", newline="\n")
        relative = spill.relative_to(root).as_posix()
        return f"{tail}\n{TRUNCATION_MARK}{relative}]"
    except OSError as exc:
        raise OSError(f"spill 写不进去：{exc}") from exc


class BashArgs(ToolArgs):
    command: str = Field(min_length=1)
    timeout_seconds: int = Field(default=DEFAULT_TIMEOUT_SECONDS, ge=1, le=MAX_TIMEOUT_SECONDS)

    def approval_detail(self) -> str:
        return self.command


def _resolve_runner(context: DispatchContext, injected: CommandRunner | None) -> CommandRunner:
    """有会话只认组件；无会话（仅测试辅助的直接派发）才用注入或平台默认。"""
    session = context.session
    if session is not None:
        return session.components.runner
    return injected or default_command_runner()


def _secret_names(context: DispatchContext) -> tuple[str, ...]:
    """这一跑配置的 `api_key_env` 名（O4）：`--api-key-env` / 配置文件 / 宿主记录都落在
    `settings.endpoint.api_key_env`，bash 子进程按这个名字去掉，不看它是不是预设名。"""
    session = context.session
    endpoint = None if session is None else session.settings.endpoint
    return () if endpoint is None else (endpoint.api_key_env,)


async def run_bash(
    args: BashArgs, context: DispatchContext, runner: CommandRunner | None = None
) -> ToolResult:
    """跑一条命令：真实会话经组件取执行器，cwd 是工作区根。"""
    try:
        result = await _resolve_runner(context, runner).run(
            args.command,
            cwd=context.workspace,
            timeout_seconds=args.timeout_seconds,
            sandbox=context.sandbox,
            os_write_deny=context.os_write_deny,
            secret_names=_secret_names(context),
        )
    except TimeoutError:
        return ToolResult(
            outcome="TOOL_TIMEOUT",
            content=f"命令超过 {args.timeout_seconds} 秒没有结束：{args.command}",
        )
    return ToolResult(
        outcome="OK",
        content=f"退出码 {result.exit_code}\n{result.output}",
    )


def bash_tool_definitions(runner: CommandRunner | None = None) -> list[ToolDefinition]:
    """`bash` 的工具定义：会改动，所以档位轴与问人都照常约束它。"""

    async def run(args: BashArgs, context: DispatchContext) -> ToolResult:
        return await run_bash(args, context, runner)

    return [
        ToolDefinition(
            name="bash",
            description=(
                "在工作区根跑一条真命令（构建、测试、版本控制、进程）并返回它的输出。"
                "命令自己的退出码非 0 不是 harness 失败，它出现在结果内容里。"
                "列文件用 glob、搜内容用 grep、读文件用 read：不要用 ls / grep / cat 这类等价命令，"
                "也不要临时写脚本。"
            ),
            args_model=BashArgs,
            mutates=True,
            concurrency="exclusive",
            run=run,
            # 内置写工具：入参与结果都原样落日志（不是外部模块，不适用 fail-closed 缺省）。
            log_policy=PASSTHROUGH,
        )
    ]
