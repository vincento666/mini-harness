"""seam ②/⑤：命令执行器作为组件时的清单身份。

判据钉「值」：`info` 的三键、id 随平台、同平台稳定、不含路径；adapter 选择仍按平台。
"""

from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from mini_harness.components import COMPONENT_VERSION, ComponentInfo, config_hash
from mini_harness.events import read_events
from mini_harness.tools import ToolRegistry
from mini_harness.tools.bash_tools import DEFAULT_TIMEOUT_SECONDS, bash_tool_definitions
from mini_harness.tools.command_runner import (
    CommandResult,
    PosixCommandRunner,
    Win32CommandRunner,
    default_command_runner,
    subprocess_env,
)
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.write_deny import ConfinedCommand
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


# 该丢的名字：四种旧词根、六类补上的漏网名（凭据/认证/证书/PAT/kube 配置/SSH agent 套接字）、
# 以及 `MINIHNS_` 前缀。每条都单独列出来，避免「某个词根其实没进正则」被别名掩盖。
_DROPPED_ENV_NAMES = (
    "OPENROUTER_API_KEY",
    "GITHUB_TOKEN",
    "DB_PASSWORD",
    "MY_SECRET",
    "lowercase_token",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "DOCKER_AUTH_CONFIG",
    "GITHUB_PAT",
    "KUBECONFIG",
    "SSH_AUTH_SOCK",
    "AZURE_CLIENT_CERTIFICATE",
    "MINIHNS_HOME",
    "MINIHNS_SESSION_TOKEN",
)

# 该留的名字与**值**：子进程拿到的必须逐字相同。后三个是词边界的反例——
# 子串匹配会把它们连坐丢掉，而它们跟凭据毫无关系。
_KEPT_ENV_VALUES = {
    "VISIBLE_MARKER": "kept",
    "MONKEY": "banana",
    "KEYSTONE": "kept",
    "TOKENIZERS_PARALLELISM": "false",
    "HOME": "/tmp/minihns-home",
    "LANG": "C.UTF-8",
}

_DROPPED_ENV_VALUE = "should-not-leak"


def _seed_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """把两类变量同时摆进父进程环境：该丢的与该留的。"""
    for name in _DROPPED_ENV_NAMES:
        monkeypatch.setenv(name, _DROPPED_ENV_VALUE)
    for name, value in _KEPT_ENV_VALUES.items():
        monkeypatch.setenv(name, value)


def _path_value(env: Mapping[str, str]) -> str:
    """大小写无关地取 `PATH` 的值：Windows 的 `os.environ` 把名字拼成 `Path`。

    S1 的判据是「`PATH` 原样保留」，不是「键名恰好全大写」——`subprocess_env()` 回的是普通
    dict，写死 `env["PATH"]` 在 Windows 上是 KeyError（run #517 的 Windows 端就是这条红的）。
    """
    for name, value in env.items():
        if name.upper() == "PATH":
            return value
    raise AssertionError(f"PATH 不在环境里：{sorted(env)}")


def test_subprocess_env_drops_sensitive_names_and_keeps_the_rest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """口径是「名字里的独立片段」：词根不区分大小写、`MINIHNS_` 前缀，其余原样保留。"""
    _seed_environment(monkeypatch)

    env = subprocess_env()

    for name in _DROPPED_ENV_NAMES:
        assert name not in env
    for name, value in _KEPT_ENV_VALUES.items():
        assert env[name] == value
    assert _path_value(env) == _path_value(os.environ)


def test_path_is_found_when_the_platform_spells_it_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Windows 的 `os.environ` 只有 `Path`：普通 dict 上 `env["PATH"]` 是 KeyError。

    回归用例（Linux 可跑）：故意把环境换成 Windows 的大小写形态，`PATH` 仍要按值保住。
    """
    monkeypatch.setattr(
        os, "environ", {"Path": "C:\\Windows\\system32", "TOKEN": "should-not-leak"}
    )

    env = subprocess_env()

    assert env == {"Path": "C:\\Windows\\system32"}
    assert _path_value(env) == "C:\\Windows\\system32"


async def test_bash_child_process_does_not_see_sensitive_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`bash -c env` 的真实输出：敏感变量不出现，非敏感变量还在（子进程是唯一的判据）。"""
    if sys.platform == "win32":  # pragma: no cover - `env` 是 POSIX 命令
        pytest.skip("`env` 是 POSIX 命令")
    _seed_environment(monkeypatch)

    result = await PosixCommandRunner().run(
        "env", cwd=tmp_path, timeout_seconds=DEFAULT_TIMEOUT_SECONDS, sandbox="workspace-write"
    )

    assert result.exit_code == 0
    # 逐行断言：名字前面必须是换行，`LD_LIBRARY_PATH=` 之类的后缀同名项满足不了 `\nPATH=`。
    lines = f"\n{result.output}"
    for name in _DROPPED_ENV_NAMES:
        assert f"\n{name}=" not in lines
    assert f"\n{_DROPPED_ENV_VALUE}\n" not in lines
    for name, value in _KEPT_ENV_VALUES.items():
        assert f"\n{name}={value}\n" in lines
    assert "\nPATH=" in lines


class _PassthroughProvider:
    """把命令原样包回 `/bin/sh -c`：走的是 `create_subprocess_exec` 那条路径。"""

    def probe(self) -> None:
        return None

    def confine(self, command: str, workspace: Path) -> ConfinedCommand:
        return ConfinedCommand(argv=["/bin/sh", "-c", command])


async def test_the_confined_exec_path_gets_the_same_filtered_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """两条起进程的路径都传 env：只给 shell 那条传的改法在这条判据下会红。"""
    if sys.platform == "win32":  # pragma: no cover - `env` 是 POSIX 命令
        pytest.skip("`env` 是 POSIX 命令")
    _seed_environment(monkeypatch)

    result = await PosixCommandRunner(write_deny=_PassthroughProvider()).run(
        "env",
        cwd=tmp_path,
        timeout_seconds=DEFAULT_TIMEOUT_SECONDS,
        sandbox="workspace-write",
        os_write_deny=True,
    )

    assert result.exit_code == 0
    assert "OPENROUTER_API_KEY" not in result.output
    assert "MINIHNS_" not in result.output
    assert "VISIBLE_MARKER=kept" in result.output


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
