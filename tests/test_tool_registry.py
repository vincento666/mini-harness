"""seam ②：注册表的内容、结果词表、三段派发的顺序。"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any, get_args

from mini_harness.config import ConfigFailure, build_registry
from mini_harness.config.assembly import CORE_TOOL_NAMES
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.fences import ApprovalDecision, DispatchContext, path_key
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.registry import (
    ToolArgs,
    ToolDefinition,
    ToolOutcome,
    ToolRegistry,
    ToolResult,
)
from tool_harness import dispatch_call

_FIVE_TOOLS = ["read", "write", "edit", "glob", "grep"]
_FIVE_MUTATES = [False, True, True, False, False]

_RAN: list[Any] = []


class _StubArgs(ToolArgs):
    file_path: str

    def target_path(self) -> str | None:
        return self.file_path


class _ApprovingGate:
    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        return "APPROVED"


async def _stub_run(args: Any, context: DispatchContext) -> ToolResult:
    _RAN.append(args)
    return ToolResult(outcome="OK", content="执行了")


def _stub_registry(*, mutates: bool) -> ToolRegistry:
    return ToolRegistry(
        [
            ToolDefinition(
                name="stub",
                description="测试桩工具",
                args_model=_StubArgs,
                mutates=mutates,
                run=_stub_run,
            )
        ]
    )


def test_the_registry_holds_exactly_the_five_file_tools() -> None:
    definitions = file_tool_definitions()
    registry = ToolRegistry(definitions)

    assert [tool.name for tool in definitions] == _FIVE_TOOLS
    assert [tool.mutates for tool in definitions] == _FIVE_MUTATES
    assert all(tool.description and tool.args_model is not None for tool in definitions)
    assert all(tool.run is not None for tool in definitions)
    assert [(spec.name, spec.description) for spec in registry.specs()] == [
        (tool.name, tool.description) for tool in definitions
    ]
    assert all(
        set(spec.model_dump()) == {"name", "description", "parameters"} for spec in registry.specs()
    )


def test_the_native_file_tools_say_they_are_the_way_to_do_it() -> None:
    """三个原生工具的描述各带一句「什么时候用我」，并点明不必用 `bash` 的等价命令（ADR-0030）。"""
    by_name = {tool.name: tool for tool in file_tool_definitions()}
    expected = {"glob": "列文件", "grep": "搜内容", "read": "读文件"}

    for name, purpose in expected.items():
        description = by_name[name].description
        assert purpose in description
        assert "bash" in description


def test_the_bash_description_points_at_the_native_tools() -> None:
    """`bash` 的描述把等价能力指给原生工具，六份描述都不写平台专用命令（ADR-0029 / 0030）。"""
    by_name = {
        tool.name: tool.description for tool in [*file_tool_definitions(), *bash_tool_definitions()]
    }

    assert "glob" in by_name["bash"]
    assert "grep" in by_name["bash"]
    for description in by_name.values():
        assert re.search(r"\bdir\b", description) is None
        assert "findstr" not in description
        assert "Get-Content" not in description


def test_the_parameter_schema_a_model_sees_comes_from_the_dispatch_side_model() -> None:
    """工具面的参数 schema 由派发侧的 `args_model` 派生，不是手搓的第二份描述。"""
    definitions = file_tool_definitions()
    registry = ToolRegistry(definitions)
    by_name = {spec.name: spec for spec in registry.specs()}

    for tool in definitions:
        parameters = by_name[tool.name].parameters
        assert parameters == tool.args_model.model_json_schema()
        assert parameters["type"] == "object"
        assert parameters["properties"]
        assert tool.name in {"read", "write", "edit", "glob", "grep"}


def test_the_core_profile_keeps_only_the_core_tools_and_skill() -> None:
    """`tools = "core"` 是唯一的预设名：可选组不常驻，发现入口 `skill` 留在里面。"""
    registry = build_registry("core")

    assert isinstance(registry, ToolRegistry)
    assert [tool.name for tool in registry.definitions()] == list(CORE_TOOL_NAMES)
    assert "skill" in CORE_TOOL_NAMES
    assert "create_goal" not in CORE_TOOL_NAMES


def test_an_unknown_tool_profile_is_a_config_failure() -> None:
    """拼错的预设名不能静默退化成全开：它和未知工具名同形，是一条配置失败。"""
    failure = build_registry("cor")

    assert isinstance(failure, ConfigFailure)
    assert failure.code == "CONFIG_INVALID_VALUE"


def test_developer_only_docstrings_do_not_reach_the_model_facing_schema() -> None:
    """类 docstring 只给人读；它会变成 `parameters.description`，所以不能写实现细节。"""
    registry = build_registry(None)
    assert isinstance(registry, ToolRegistry)

    rendered = json.dumps([spec.parameters for spec in registry.specs()], ensure_ascii=False)
    for leaked in ("_args_model", "required` 会显式列出", "照 DSH", "whole-list replacement"):
        assert leaked not in rendered


def test_the_outcome_vocabulary_has_thirty_six_values_and_no_not_implemented() -> None:
    outcomes = set(get_args(ToolOutcome))

    assert len(outcomes) == 36
    assert "NOT_IMPLEMENTED" not in outcomes
    required = {
        "DENIED_BY_FENCE",
        "DENIED_BY_APPROVAL",
        "UNKNOWN_TOOL",
        "TOOL_ARGS_INVALID",
        "TOOL_IO_FAILED",
        "MEMORY_DUPLICATE",
        "MEMORY_CONSOLIDATION_REJECTED",
        "MEMORY_INDEX_MODE",
        "TOOL_TIMEOUT",
        "TOOL_CANCELLED",
        "NOT_A_DIRECTORY",
        "ABORTED_BEFORE_DISPATCH",
        "TOOL_OUTCOME_UNKNOWN",
        "NETWORK_DISABLED",
        "NETWORK_ERROR",
    }
    assert required <= outcomes


async def _raise_timeout(args: Any, context: DispatchContext) -> ToolResult:
    raise TimeoutError("执行段超时")


async def _raise_cancelled(args: Any, context: DispatchContext) -> ToolResult:
    raise asyncio.CancelledError("执行段被打断")


def _raising_registry(run: Any) -> ToolRegistry:
    return ToolRegistry(
        [
            ToolDefinition(
                name="stub",
                description="执行段抛异常的桩工具",
                args_model=_StubArgs,
                mutates=False,
                run=run,
            )
        ]
    )


class _DenyingGate:
    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        return "DENIED"


async def test_the_pipeline_never_produces_the_two_kernel_only_outcomes(
    tmp_path: Path,
) -> None:
    """`ABORTED_BEFORE_DISPATCH` 与 `TOOL_OUTCOME_UNKNOWN` 是内核专用词：工具与管线自己跑不出它们。

    这条护栏守的是「工具假装自己被取消了」：执行段逃出的异常只能塌成 `TOOL_TIMEOUT` 与
    `TOOL_CANCELLED`，不能借这两个词绕过派发段。
    """
    observed: set[str] = set()

    async def settle(name: str, arguments: dict[str, Any], **options: Any) -> None:
        outcome = await dispatch_call(tmp_path, name, arguments, **options)
        observed.add(outcome.result.outcome)

    await settle("stub", {"file_path": "a.md"}, registry=_stub_registry(mutates=False))
    await settle("stub", {}, registry=_stub_registry(mutates=False))
    await settle("nosuch_tool", {})
    await settle("stub", {"file_path": "a.md"}, registry=_raising_registry(_raise_timeout))
    await settle("stub", {"file_path": "a.md"}, registry=_raising_registry(_raise_cancelled))
    await settle("write", {"file_path": "a.md", "content": "x\n"}, sandbox="read-only")
    await settle(
        "write",
        {"file_path": "new.md", "content": "x\n"},
        approval="ask",
        approval_gate=_DenyingGate(),
    )

    assert {"TOOL_TIMEOUT", "TOOL_CANCELLED"} <= observed
    assert observed <= {
        "OK",
        "TOOL_ARGS_INVALID",
        "UNKNOWN_TOOL",
        "TOOL_TIMEOUT",
        "TOOL_CANCELLED",
        "DENIED_BY_FENCE",
        "DENIED_BY_APPROVAL",
    }


async def test_invalid_arguments_skip_both_the_fence_and_the_execution(tmp_path: Path) -> None:
    _RAN.clear()
    outcome = await dispatch_call(
        tmp_path,
        "stub",
        {},
        sandbox="read-only",
        approval="ask",
        registry=_stub_registry(mutates=True),
        approval_gate=_ApprovingGate(),
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert outcome.fence_code is None
    assert outcome.approval is None
    assert _RAN == []


async def test_a_fence_denial_skips_the_execution(tmp_path: Path) -> None:
    _RAN.clear()
    outcome = await dispatch_call(
        tmp_path,
        "stub",
        {"file_path": "../outside.md"},
        registry=_stub_registry(mutates=True),
        approval_gate=_ApprovingGate(),
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "OUTSIDE_WORKSPACE"
    assert outcome.raw_path == "../outside.md"
    assert outcome.path == path_key(tmp_path, "../outside.md")
    assert _RAN == []


async def test_invalid_arguments_are_caught_before_the_fence_is_consulted(tmp_path: Path) -> None:
    """入参不合法且路径越界时，报的是校验段的 `TOOL_ARGS_INVALID`，不是围栏段的拒绝。"""
    outcome = await dispatch_call(tmp_path, "write", {"file_path": "../outside.md", "content": 7})

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert outcome.fence_code is None


_BUILTIN_TOOLS = [
    "read",
    "write",
    "edit",
    "glob",
    "grep",
    "bash",
    "subagent",
    "skill",
    "exit_plan_mode",
    "present",
    "ask_user",
    "todo",
    "get_todos",
    "get_goal",
    "create_goal",
    "update_goal",
    "memory",
    "memory_write_topic",
]


def test_the_builtin_registry_has_its_definitions_in_order() -> None:
    registry = build_registry(None)

    assert isinstance(registry, ToolRegistry)
    assert [spec.name for spec in registry.specs()] == _BUILTIN_TOOLS


def test_a_whitelist_keeps_only_the_listed_tools() -> None:
    """白名单筛出的是内置顺序，不是名单里写的顺序。"""
    registry = build_registry(["grep", "read"])

    assert isinstance(registry, ToolRegistry)
    assert [spec.name for spec in registry.specs()] == ["read", "grep"]


def test_an_empty_whitelist_is_legal() -> None:
    registry = build_registry([])

    assert isinstance(registry, ToolRegistry)
    assert registry.specs() == []


def test_an_unknown_tool_name_in_the_whitelist_is_a_config_failure() -> None:
    failure = build_registry(["read", "web_search"])

    assert isinstance(failure, ConfigFailure)
    assert failure.code == "UNKNOWN_TOOL_NAME"
    assert "web_search" in failure.detail


def test_definitions_returns_a_copy_in_registration_order() -> None:
    definitions = file_tool_definitions()[:2]
    registry = ToolRegistry(definitions)

    listed = registry.definitions()

    assert [tool.name for tool in listed] == [tool.name for tool in definitions]
    listed.clear()
    assert len(registry.definitions()) == 2


def test_approval_detail_is_empty_for_a_tool_without_a_path() -> None:
    class _NoPath(ToolArgs):
        query: str = ""

    args = _NoPath()

    assert args.target_path() is None
    assert args.approval_detail() == ""
