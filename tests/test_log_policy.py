"""seam ②：日志写入前策略（ADR-0084 方案 A）。"""

from __future__ import annotations

import json
from typing import Any

import pytest

from mini_harness.tools.log_policy import (
    DEFAULT_WRITE,
    PASSTHROUGH,
    LogWritePolicy,
    approval_trace,
    default_policy,
    policy_for,
    redact_arguments,
    redact_blocks,
    redact_result,
)
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolRegistry, ToolResult
from mini_harness.tools.schedule_tools import schedule_tool_definitions

# ---- 旧实现（迁移前 `turn_loop.py` 的脱敏函数）原样复制：黄金对照的 oracle ----


_PLAN_CONFIRM_TOOL = "schedule_confirm_write_plan"
_PLAN_WRITE_TOOLS = frozenset(
    {"schedule_create_item", "schedule_update_item", "schedule_delete_item"}
)
_SCHEDULE_WRITE_KEEP_KEYS = ("id", "planId", "rowId", "toInbox", "expectedVersion")


def _legacy_redact_plan_arguments(name: Any, arguments: Any) -> dict[str, Any]:
    raw = arguments if isinstance(arguments, dict) else {}
    if name == _PLAN_CONFIRM_TOOL:
        out = {key: value for key, value in raw.items() if key != "rows"}
        rows = raw.get("rows")
        if isinstance(rows, list):
            out["rows_count"] = len(rows)
            out["rows"] = [
                {k: row[k] for k in ("rowId", "op", "targetId") if k in row}
                for row in rows
                if isinstance(row, dict)
            ]
        return out
    if name in _PLAN_WRITE_TOOLS and _legacy_on_plan_write_path(raw):
        return {key: value for key, value in raw.items() if key in _SCHEDULE_WRITE_KEEP_KEYS}
    return dict(raw)


def _legacy_on_plan_write_path(raw: dict[str, Any]) -> bool:
    return "planId" in raw or "rowId" in raw


def _legacy_redact_write_result(name: str, arguments: Any, content: str) -> str:
    raw = arguments if isinstance(arguments, dict) else {}
    if name not in _PLAN_WRITE_TOOLS or not _legacy_on_plan_write_path(raw) or not content:
        return content
    try:
        payload = json.loads(content)
    except ValueError:
        prefix = f"工具 {name} 的入参不合法"
        if not content.startswith(prefix):
            return content
        return f"工具 {name} 的入参不合法（确认卡写路径，不回显入参值）"
    if not isinstance(payload, dict):
        return content
    item = payload.get("item")
    if isinstance(item, dict):
        payload = {**payload, "item": {key: item[key] for key in ("id",) if key in item}}
        return json.dumps(payload, ensure_ascii=False)
    return content


def _legacy_redact_plan_blocks(blocks: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for block in blocks:
        if isinstance(block, dict) and block.get("type") == "tool-call":
            out.append(
                {
                    **block,
                    "arguments": _legacy_redact_plan_arguments(
                        block.get("name"), block.get("arguments")
                    ),
                }
            )
        else:
            out.append(block)
    return out


def _schedule_registry() -> ToolRegistry:
    return ToolRegistry(
        schedule_tool_definitions(transport=None, base_url="http://127.0.0.1:9", token="t")
    )


def _policy(name: str) -> LogWritePolicy:
    return policy_for(_schedule_registry().lookup(name))


# ---- 黄金对照：同一输入过旧函数与过策略结果逐字节相等 ----


@pytest.mark.parametrize(
    "name",
    [
        "schedule_confirm_write_plan",
        "schedule_create_item",
        "schedule_update_item",
        "schedule_delete_item",
        "schedule_list_items",
        "schedule_get_state",
        "schedule_get_item",
        "bash",
        "write",
    ],
)
@pytest.mark.parametrize(
    "arguments",
    [
        {"rows": [{"rowId": "r1", "op": "create", "write": {"title": "机密"}, "reason": "r"}]},
        {"rows": []},
        {"rows": "not-a-list"},
        {"rows": [{"rowId": "r1"}, "not-a-dict", {"op": "delete"}]},
        {"rows": [{"rowId": "r1", "op": "create"}], "extra": "x"},
        {"planId": "p1", "rowId": "r1", "title": "机密", "startsAt": "15:05", "reason": "r"},
        {"planId": "p1", "title": "机密"},
        {"planId": 123, "rowId": "r1", "title": "机密"},
        {"rowId": None, "title": "机密"},
        {"title": "机密", "startsAt": "15:05"},
        {"id": "T1", "expectedVersion": 3, "toInbox": True, "title": "机密"},
        {"planId": "p1", "id": "T1", "toInbox": False, "expectedVersion": 2, "reason": "非法"},
        {"includePending": True},
        ["not-a-dict"],
        None,
    ],
)
def test_golden_arguments_match_legacy(name: str, arguments: Any) -> None:
    """入参侧：策略与旧实现逐条等价（值 + 键序）。"""
    policy = _policy(name)
    new = redact_arguments(policy, arguments)
    old = _legacy_redact_plan_arguments(name, arguments)
    assert new == old
    assert json.dumps(new, ensure_ascii=False) == json.dumps(old, ensure_ascii=False)


@pytest.mark.parametrize(
    "name",
    ["schedule_create_item", "schedule_update_item", "schedule_delete_item", "schedule_list_items"],
)
@pytest.mark.parametrize(
    "arguments",
    [
        {"planId": "p1", "rowId": "r1"},
        {"planId": "p1"},
        {"rowId": "r1"},
        {"planId": 123, "rowId": "r1"},
        {"title": "机密"},
        None,
    ],
)
@pytest.mark.parametrize(
    "content",
    [
        json.dumps({"ok": True, "item": {"id": "new-1", "title": "机密标题"}}),
        json.dumps({"ok": True, "item": {"title": "机密标题"}}),
        json.dumps(
            {"ok": True, "error": {"code": "SCHEDULE_CONFLICT", "detail": "已有计划无法覆盖"}}
        ),
        json.dumps({"ok": True, "item": {"id": "x"}, "revision": 7}),
        json.dumps({"rows": [{"row_id": "r1"}]}),
        "工具 schedule_create_item 的入参不合法：1 validation error input_value='机密'",
        "没有获得批准：schedule_update_item",
        "",
    ],
)
def test_golden_result_matches_legacy(name: str, arguments: Any, content: str) -> None:
    """结果侧：策略与旧实现逐字符相等。"""
    assert redact_result(_policy(name), name, arguments, content) == _legacy_redact_write_result(
        name, arguments, content
    )


def test_golden_blocks_match_legacy() -> None:
    blocks = [
        {"type": "text", "text": "说明"},
        {
            "type": "tool-call",
            "id": "c1",
            "name": "schedule_confirm_write_plan",
            "arguments": {"rows": [{"rowId": "r1", "op": "create", "write": {"title": "机密"}}]},
        },
        {
            "type": "tool-call",
            "id": "c2",
            "name": "schedule_create_item",
            "arguments": {"planId": "p1", "rowId": "r1", "title": "机密"},
        },
        {"type": "tool-call", "id": "c3", "name": "read", "arguments": {"file_path": "a.md"}},
    ]
    assert redact_blocks(_schedule_registry(), blocks) == _legacy_redact_plan_blocks(blocks)


def test_golden_approval_trace_matches_legacy() -> None:
    """凭证消费留痕（旧实现按三个写工具名 + planId/rowId 都非空字符串判定）。"""
    for name, arguments in [
        ("schedule_create_item", {"planId": "p1", "rowId": "r1"}),
        ("schedule_update_item", {"planId": "p1", "rowId": "r1"}),
        ("schedule_delete_item", {"planId": "p1"}),
        ("schedule_create_item", {"planId": 123, "rowId": "r1"}),
        ("schedule_list_items", {"planId": "p1", "rowId": "r1"}),
    ]:
        legacy: dict[str, Any] = {}
        plan_id, row_id = arguments.get("planId"), arguments.get("rowId")
        if name in _PLAN_WRITE_TOOLS and isinstance(plan_id, str) and isinstance(row_id, str):
            legacy = {"source": "plan_card", "plan_id": plan_id, "row_id": row_id}
        assert approval_trace(_policy(name), arguments) == legacy


# ---- 缺省推导与 fail-closed 判据 ----


class _Args(ToolArgs):
    note: str = ""


async def _run(args: Any, context: Any) -> ToolResult:
    return ToolResult("OK", json.dumps({"ok": True, "item": {"id": "i1", "title": "机密"}}))


def _definition(*, mutates: bool, log_policy: LogWritePolicy | None = None) -> ToolDefinition:
    return ToolDefinition(
        name="probe_write" if mutates else "probe_read",
        description="缺省推导桩",
        args_model=_Args,
        mutates=mutates,
        run=_run,
        log_policy=log_policy,
    )


def test_default_policy_is_fail_closed_for_write_and_passthrough_for_read() -> None:
    """未声明的写工具：入参侧全擦（fail-closed）、结果侧原样；未声明的读工具：原样。"""
    write = _definition(mutates=True)
    read = _definition(mutates=False)

    assert write.log_policy is None and read.log_policy is None
    assert policy_for(write) == DEFAULT_WRITE
    assert policy_for(read) == PASSTHROUGH
    assert default_policy(True) == DEFAULT_WRITE and default_policy(False) == PASSTHROUGH

    # 入参侧：全擦成空 dict（不论入参是什么形状）
    assert redact_arguments(policy_for(write), {"note": "机密", "x": 1}) == {}
    assert redact_arguments(policy_for(write), None) == {}
    # 结果侧：原样（不改模型回显）
    content = json.dumps({"ok": True, "item": {"id": "i1", "title": "机密"}})
    assert redact_result(policy_for(write), "probe_write", {"note": "机密"}, content) == content
    # 读工具：两侧都原样
    assert redact_arguments(policy_for(read), {"note": "机密"}) == {"note": "机密"}
    assert redact_result(policy_for(read), "probe_read", {"note": "机密"}, content) == content
    # 未知工具（注册表查不到）：原样
    assert policy_for(None) == PASSTHROUGH


def test_builtin_write_tools_declare_passthrough() -> None:
    """5 个内置写工具显式声明原样（不是外部模块，不适用 fail-closed 缺省）：CLI 既有输出不变。"""
    from mini_harness.tools.bash_tools import bash_tool_definitions
    from mini_harness.tools.file_tools import file_tool_definitions
    from mini_harness.tools.memory import memory_tool_definitions

    builtin = ToolRegistry(
        [*bash_tool_definitions(), *file_tool_definitions(), *memory_tool_definitions()]
    )
    for name in ("bash", "write", "edit", "memory", "memory_write_topic"):
        definition = builtin.lookup(name)
        assert definition is not None and definition.mutates is True
        assert definition.log_policy == PASSTHROUGH, name
        policy = policy_for(definition)
        args = {"command": "rm -rf", "note": "机密"}
        assert redact_arguments(policy, args) == args, name
        echo = "执行了：机密输出"
        assert redact_result(policy, name, args, echo) == echo, name


def test_undeclared_write_tool_is_fail_closed_generically() -> None:
    """未声明 log_policy 的写工具（非内置）：入参侧全擦、结果侧原样——缺省兜底仍在。"""
    write = _definition(mutates=True)
    assert write.log_policy is None
    assert redact_arguments(policy_for(write), {"note": "机密", "x": 1}) == {}
    content = json.dumps({"ok": True, "item": {"id": "i1", "title": "机密"}})
    assert redact_result(policy_for(write), "probe_write", {"note": "机密"}, content) == content


def test_read_tools_stay_passthrough_and_schedule_read_tools_do_not_redact() -> None:
    """读工具与非确认卡写路径不受影响（§1.6 边界 ②）。"""
    registry = _schedule_registry()
    for name in ("schedule_get_state", "schedule_list_items", "schedule_get_item"):
        definition = registry.lookup(name)
        assert definition is not None and definition.mutates is False
        assert definition.log_policy is None
        policy = policy_for(definition)
        state = json.dumps({"items": [{"id": "T1", "title": "机密标题"}]})
        assert redact_arguments(policy, {"id": "T1", "includePending": True}) == {
            "id": "T1",
            "includePending": True,
        }
        assert redact_result(policy, name, {"id": "T1"}, state) == state
    # 非确认卡写路径（写工具入参不带 planId/rowId）：入参侧与结果侧都原样
    create = registry.lookup("schedule_create_item")
    assert create is not None
    policy = policy_for(create)
    plain = {"title": "机密", "kind": "task", "projectId": "p1"}
    assert redact_arguments(policy, plain) == plain
    body = json.dumps({"ok": True, "item": {"id": "T9", "title": "机密"}})
    assert redact_result(policy, "schedule_create_item", plain, body) == body


# ---- 边界行为：逐条对齐 §1.6 的六条 ----


def test_policy_boundaries_match_section_1_6() -> None:
    registry = _schedule_registry()
    confirm = policy_for(registry.lookup("schedule_confirm_write_plan"))
    write = policy_for(registry.lookup("schedule_create_item"))

    # ⑤ rows 只留 rowId/op/targetId 与 rows_count；write/reason 不落日志
    rows_body = {
        "rows": [
            {
                "rowId": "r1",
                "op": "create",
                "targetId": None,
                "write": {"title": "机密标题", "startsAt": "13:15"},
                "reason": "机密理由",
                "extra": "x",
            }
        ]
    }
    out = redact_arguments(confirm, rows_body)
    assert out == {"rows_count": 1, "rows": [{"rowId": "r1", "op": "create", "targetId": None}]}
    assert json.dumps(out, ensure_ascii=False) == (
        '{"rows_count": 1, "rows": [{"rowId": "r1", "op": "create", "targetId": null}]}'
    )

    # ① 键判定：出现 planId 或 rowId（值为 null 也算），不要求合法字符串
    for malformed in (
        {"planId": 123, "title": "机密"},
        {"rowId": None, "title": "机密"},
        {"planId": None, "rowId": None, "title": "机密"},
    ):
        assert redact_arguments(write, malformed) == {
            key: value for key, value in malformed.items() if key in ("planId", "rowId")
        }

    # ⑥ 写工具入参只留控制键
    assert redact_arguments(
        write,
        {
            "id": "T1",
            "planId": "p1",
            "rowId": "r1",
            "toInbox": True,
            "expectedVersion": 2,
            "startsAt": "15:05",
            "reason": "机密理由",
        },
    ) == {"id": "T1", "planId": "p1", "rowId": "r1", "toInbox": True, "expectedVersion": 2}

    # ③ 结果侧 JSON 只留 item.id，其余信封键原样
    conflict = json.dumps(
        {"ok": False, "error": {"code": "SCHEDULE_CONFLICT", "detail": "已有计划无法覆盖"}}
    )
    assert redact_result(write, "schedule_create_item", {"planId": "p1"}, conflict) == conflict
    ok_body = json.dumps({"ok": True, "item": {"id": "i1", "title": "机密"}, "revision": 4})
    assert redact_result(write, "schedule_create_item", {"planId": "p1"}, ok_body) == (
        '{"ok": true, "item": {"id": "i1"}, "revision": 4}'
    )

    # ④ 纯文本只在「入参不合法」前缀上收敛，其余内核自产文案原样
    err = "工具 schedule_create_item 的入参不合法：1 validation error input_value='机密'"
    assert redact_result(write, "schedule_create_item", {"planId": "p1"}, err) == (
        "工具 schedule_create_item 的入参不合法（确认卡写路径，不回显入参值）"
    )
    for kernel_text in (
        "没有获得批准：schedule_create_item",
        "read-only 档位不许可会改动的操作",
        "工具 schedule_create_item 的审批记录写不进日志",
    ):
        assert (
            redact_result(write, "schedule_create_item", {"planId": "p1"}, kernel_text)
            == kernel_text
        )


def test_plain_registry_definition_can_declare_policy_without_changing_specs() -> None:
    """`log_policy` 是内核侧字段：不进 `specs()`（给 provider 的窄契约不变）。"""
    registry = _schedule_registry()
    specs = {spec.name: spec for spec in registry.specs()}
    assert set(specs["schedule_confirm_write_plan"].model_dump()) == {
        "name",
        "description",
        "parameters",
    }
    definition = registry.lookup("schedule_create_item")
    assert definition is not None and definition.log_policy is not None
    assert "log_policy" not in json.dumps(specs["schedule_create_item"].model_dump())
