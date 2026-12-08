"""seam ②：子代理 preset 的配置校验与编译（`[subagent]` 段）。

编译发生在装配期：形状、引用与工具名在这里判掉；运行期只按 id 取编译好的表。
"""

from __future__ import annotations

from typing import Any

from mini_harness.config import ConfigFailure, build_registry, build_subagent_policy
from mini_harness.tools import ToolRegistry
from mini_harness.tools.subagent import DefaultSubagentPolicy


def _props(config: dict[str, Any] | None) -> dict[str, Any]:
    registry = build_registry(None, config)
    assert isinstance(registry, ToolRegistry)
    definition = registry.lookup("subagent")
    assert definition is not None
    properties = definition.args_model.model_json_schema()["properties"]
    return dict(properties)


def _enum(schema: dict[str, Any]) -> set[str]:
    prop = schema["agent_preset"]
    values = set(prop.get("enum", []))
    for alternative in prop.get("anyOf", []):
        values |= set(alternative.get("enum", []))
    return values


def test_presets_are_compiled_and_the_tools_argument_is_gone() -> None:
    properties = _props({"preset": "reader", "presets": {"reader": {"tools": ["read", "glob"]}}})

    assert "tools" not in properties
    # 没有白名单：字段不出现，模型不能选 preset（默认档仍然生效）。
    assert "agent_preset" not in properties


def test_the_whitelist_becomes_an_enum() -> None:
    properties = _props(
        {
            "allowed_presets": ["reader", "writer"],
            "presets": {"reader": {"tools": ["read"]}, "writer": {"tools": ["write"]}},
        }
    )

    assert _enum(properties) == {"reader", "writer"}


def test_a_preset_may_include_the_subagent_tool() -> None:
    registry = build_registry(
        None, {"preset": "loop", "presets": {"loop": {"tools": ["subagent"]}}}
    )

    assert isinstance(registry, ToolRegistry)
    policy = build_subagent_policy({"preset": "loop", "presets": {"loop": {"tools": ["subagent"]}}})
    assert isinstance(policy, DefaultSubagentPolicy)
    assert policy.registries["loop"].lookup("subagent") is not None


def test_no_subagent_section_is_the_inherit_policy() -> None:
    policy = build_subagent_policy(None)

    assert isinstance(policy, DefaultSubagentPolicy)
    assert policy.info.id == "subagent/inherit"
    assert policy.allowed_presets() == ()


def test_configured_presets_have_a_stable_manifest_item() -> None:
    config = {
        "preset": "reader",
        "allowed_presets": ["reader"],
        "presets": {"reader": {"tools": ["read", "glob"], "persona": "严格"}},
    }
    first = build_subagent_policy(config)
    second = build_subagent_policy(config)

    assert isinstance(first, DefaultSubagentPolicy)
    assert first.info.id == "subagent/presets"
    assert first.info == second.info
    assert first.allowed_presets() == ("reader",)


def test_preset_tools_change_the_manifest_hash() -> None:
    """清单 hash 覆盖每档的工具名：只改工具表也必须换 hash。"""
    reader = build_subagent_policy({"preset": "reader", "presets": {"reader": {"tools": ["read"]}}})
    wider = build_subagent_policy(
        {"preset": "reader", "presets": {"reader": {"tools": ["read", "glob"]}}}
    )

    assert isinstance(reader, DefaultSubagentPolicy)
    assert isinstance(wider, DefaultSubagentPolicy)
    assert reader.info.config_hash != wider.info.config_hash


def test_a_preset_persona_is_accepted() -> None:
    registry = build_registry(
        None,
        {"preset": "reviewer", "presets": {"reviewer": {"tools": ["read"], "persona": "严格"}}},
    )

    assert isinstance(registry, ToolRegistry)


def test_a_preset_skills_table_is_accepted() -> None:
    registry = build_registry(
        None,
        {
            "presets": {
                "reader": {
                    "tools": ["read"],
                    "skills": {"kind": "filesystem", "dirs": ["sk"]},
                }
            }
        },
    )

    assert isinstance(registry, ToolRegistry)


def test_a_skills_table_needs_a_known_kind_and_string_dirs() -> None:
    cases: list[tuple[Any, str, str]] = [
        ({"kind": "remote", "dirs": ["sk"]}, "kind", "CONFIG_INVALID_VALUE"),
        ({"dirs": ["sk"]}, "kind", "CONFIG_INVALID_VALUE"),
        ({"kind": "filesystem", "dirs": "sk"}, "dirs", "CONFIG_INVALID_VALUE"),
        ({"kind": "filesystem"}, "dirs", "CONFIG_INVALID_VALUE"),
        ({"kind": "filesystem", "dirs": ["sk"], "extra": 1}, "extra", "CONFIG_UNKNOWN_KEY"),
        (["filesystem"], "skills", "CONFIG_INVALID_VALUE"),
    ]

    for skills, key, code in cases:
        result = build_registry(
            None, {"presets": {"reader": {"tools": ["read"], "skills": skills}}}
        )
        assert isinstance(result, ConfigFailure), skills
        assert result.code == code, (skills, result.code)
        assert key in result.detail, (skills, result.detail)


def test_skill_dirs_is_a_removed_key() -> None:
    result = build_registry(
        None, {"presets": {"reader": {"tools": ["read"], "skill_dirs": ["sk"]}}}
    )

    assert isinstance(result, ConfigFailure)
    assert result.code == "CONFIG_UNKNOWN_KEY"
    assert "skill_dirs" in result.detail


def test_an_empty_subagent_section_is_legal() -> None:
    assert isinstance(build_registry(None, {}), ToolRegistry)


def test_invalid_subagent_configs_are_failures() -> None:
    cases: list[tuple[dict[str, Any], str]] = [
        ({"unknown": 1}, "CONFIG_UNKNOWN_KEY"),
        ({"preset": "reader", "presets": {}}, "CONFIG_INVALID_VALUE"),
        ({"allowed_presets": ["reader"]}, "CONFIG_INVALID_VALUE"),
        ({"allowed_presets": []}, "CONFIG_INVALID_VALUE"),
        ({"preset": ["reader"]}, "CONFIG_INVALID_VALUE"),
        ({"presets": "reader"}, "CONFIG_INVALID_VALUE"),
        ({"presets": {"reader": {"tools": ["web_search"]}}}, "UNKNOWN_TOOL_NAME"),
        ({"presets": {"reader": {"persona": 1}}}, "CONFIG_INVALID_VALUE"),
        ({"presets": {"reader": {"tools": "read"}}}, "CONFIG_INVALID_VALUE"),
        ({"presets": {"": {"tools": []}}}, "CONFIG_INVALID_VALUE"),
        (
            {
                "preset": "reader",
                "allowed_presets": ["writer"],
                "presets": {"reader": {"tools": ["read"]}, "writer": {"tools": ["write"]}},
            },
            "CONFIG_INVALID_VALUE",
        ),
    ]

    for value, code in cases:
        result = build_registry(None, value)
        assert isinstance(result, ConfigFailure), value
        assert result.code == code, (value, result.code)


def test_a_non_string_persona_is_a_config_error() -> None:
    result = build_registry(None, {"presets": {"reviewer": {"tools": ["read"], "persona": 3}}})

    assert isinstance(result, ConfigFailure)
    assert result.code == "CONFIG_INVALID_VALUE"
