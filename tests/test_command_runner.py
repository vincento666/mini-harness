"""seam ②/⑤：命令执行器作为组件时的清单身份。

判据钉「值」：`info` 的三键、id 随平台、同平台稳定、不含路径；adapter 选择仍按平台。
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Collection
from dataclasses import replace
from pathlib import Path

from mini_harness.components import COMPONENT_VERSION, ComponentInfo, config_hash
from mini_harness.events import read_events
from mini_harness.tools import ToolRegistry
from mini_harness.tools.bash_tools import DEFAULT_TIMEOUT_SECONDS, bash_tool_definitions
from mini_harness.tools.command_runner import (
    CommandResult,
    PosixCommandRunner,
    Win32CommandRunner,
    default_command_runner,
)
from mini_harness.tools.file_tools import file_tool_definitions
from tool_harness import DEFAULT_TEST_COMPONENTS, DONE, run_fixture_session, tool_call_entry


class _SentinelRunner:
    """带稳定身份、记录调用并返回哨兵结果的组件 runner。"""

    platform = "sentinel"

    def __init__(self, output: str = "sentinel output") -> None:
        self.calls: list[tuple[str, Path, int]] = []
        self._output = output

    @property
    def info(self) -> ComponentInfo:
        return ComponentInfo("runner/sentinel", COMPONENT_VERSION, config_hash({}))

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
        self.calls.append((command, cwd, timeout_seconds))
        return CommandResult(exit_code=3, output=self._output)


def _bash_session(tmp_path: Path, registry: ToolRegistry, components: object) -> list[object]:
    """跑一个只含一次 `bash` 的 fixture 会话，返回日志记录。"""
    log, _ = asyncio.run(
        run_fixture_session(
            tmp_path,
            "s-runner",
            [
                tool_call_entry("bash", "c1", command="ignored"),
                DONE,
            ],
            registry=registry,
            components=components,
            max_steps=4,
        )
    )
    return list(read_events(log.path))


def test_runner_info_is_stable_and_platform_scoped() -> None:
    runner = PosixCommandRunner()
    first = runner.info
    second = runner.info

    assert first == second
    assert first.id == "runner/posix"
    assert first.version
    assert first.config_hash
    assert set(first.payload()) == {"id", "version", "config_hash"}


def test_runner_info_has_no_path_or_secret() -> None:
    identity = Win32CommandRunner().info

    assert identity.id == "runner/win32"
    joined = " ".join(identity.payload().values())
    assert "/" not in identity.id.replace("runner/", "")
    assert "\\" not in joined
    assert not identity.id.startswith("/")
    assert "sk-" not in joined


def test_default_command_runner_matches_the_platform() -> None:
    runner = default_command_runner()

    if sys.platform == "win32":  # pragma: no cover - Windows 专属
        assert isinstance(runner, Win32CommandRunner)
        assert runner.info.id == "runner/win32"
    else:
        assert isinstance(runner, PosixCommandRunner)
        assert runner.info.id == "runner/posix"


def test_bash_uses_the_component_runner_in_a_session(tmp_path: Path) -> None:
    """真实会话只认组件：注入组件的 runner 被执行，清单末项反映它的身份。"""
    spy = _SentinelRunner()
    components = replace(DEFAULT_TEST_COMPONENTS, runner=spy)
    records = _bash_session(
        tmp_path,
        ToolRegistry([*file_tool_definitions(), *bash_tool_definitions()]),
        components,
    )

    assert spy.calls == [("ignored", tmp_path, DEFAULT_TIMEOUT_SECONDS)]
    results = [record for record in records if record.type == "tool/result"]
    assert results and "sentinel output" in results[0].payload["content"]
    start = next(record for record in records if record.type == "session/start")
    assert start.payload["components"][-1]["id"] == "runner/sentinel"


def test_injected_runner_is_ignored_when_a_session_exists(tmp_path: Path) -> None:
    """有会话时不采用工具闭包注入的 runner：组件是唯一来源。"""
    component_spy = _SentinelRunner("component output")
    injected_spy = _SentinelRunner("injected output")
    records = _bash_session(
        tmp_path,
        ToolRegistry([*file_tool_definitions(), *bash_tool_definitions(runner=injected_spy)]),
        replace(DEFAULT_TEST_COMPONENTS, runner=component_spy),
    )

    assert injected_spy.calls == []
    results = [record for record in records if record.type == "tool/result"]
    assert results and "component output" in results[0].payload["content"]
