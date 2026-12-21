"""Phase 3 `team-model-tiering`：preset 的静态模型绑定（seam ② / ⑥ / ⑦）。

判据只钉外部可观察值：`build_subagent_policy` 的 `ConfigFailure.code` 与 `detail`、CLI
退出码与 stderr、子日志的 `model/request` / `session/start` / `turn/start`、工具 schema
的键集、部署组合事实的 `config_hash`。

三条已定口径（2026-12-21）：preset 表即白名单；mock 下写 `model` 直接失败；非法模型在
装配期拒绝，不在派发期。
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from cli_blackbox import _cli
from mini_harness.config import ConfigFailure, build_subagent_policy
from mini_harness.events import LogReadFailure, read_events
from mini_harness.loop.settings import ProviderEndpoint, TeamBudget
from mini_harness.tools import ToolRegistry
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.subagent import DefaultSubagentPolicy, subagent_tool_definitions
from mini_harness.tools.team_messaging import team_tool_definitions
from paths import HELLO_SCENARIO
from tool_harness import (
    DEFAULT_TEST_COMPONENTS,
    DONE,
    run_fixture_session,
    tool_call_entry,
)

#: 父会话生效的端点：三条结伴事实，只有 `model` 会被 preset 覆盖。
PARENT_ENDPOINT = ProviderEndpoint(
    base_url="https://api.deepseek.com",
    model="deepseek-reasoner",
    api_key_env="DEEPSEEK_API_KEY",
)

MODEL_KEYS = {"model", "tier", "auto"}


def _presets(model: Any = None) -> dict[str, Any]:
    """一档 `explorer`；`model` 给了就写进去（`None` 表示不写这一位）。"""
    spec: dict[str, Any] = {"tools": ["read"]}
    if model is not None:
        spec["model"] = model
    return {"allowed_presets": ["explorer"], "presets": {"explorer": spec}}


def _policy(model: Any = None, *, provider: str | None = "deepseek") -> DefaultSubagentPolicy:
    policy = build_subagent_policy(_presets(model), provider=provider)
    assert isinstance(policy, DefaultSubagentPolicy), policy
    return policy


def _child_paths(root: Path) -> list[Path]:
    return [path for path in sorted(root.glob("*.jsonl")) if path.stem != "s-parent"]


def _payloads(path: Path, event_type: str) -> list[dict[str, Any]]:
    records = read_events(path)
    if isinstance(records, LogReadFailure):
        raise AssertionError(records.detail)
    return [dict(record.payload) for record in records if record.type == event_type]


async def _spawn_child(
    root: Path, model: Any, *, budget: TeamBudget | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """跑一次「父会话派一个 explorer 子会话」，返回子日志的三类载荷。

    父与子共用一份 `FixtureProvider`：第一条是父的工具调用，第二条归子会话。
    """
    root.mkdir(parents=True, exist_ok=True)
    policy = _policy(model)
    entries: list[dict[str, object]] = [
        tool_call_entry("subagent", "c1", task="读 AGENTS.md 首段", agent_preset="explorer"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]
    _, outcome = await run_fixture_session(
        root,
        "s-parent",
        entries,
        registry=ToolRegistry([*file_tool_definitions(), *subagent_tool_definitions(policy)]),
        prompt="父任务",
        provider_name="deepseek",
        endpoint=PARENT_ENDPOINT,
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
        team_budget=budget,
    )
    assert outcome.stop_reason in {"MODEL_COMPLETED", "TEAM_BUDGET_EXCEEDED"}, outcome
    child = _child_paths(root)
    assert len(child) == 1, child
    return (
        _payloads(child[0], "model/request"),
        _payloads(child[0], "session/start"),
        _payloads(child[0], "turn/start"),
    )


# --- 1. 配置位与装配期校验（seam ⑥ / 配置层） ------------------------------


def test_a_preset_model_is_compiled_into_the_policy() -> None:
    """preset 表即白名单：写进 `model` 的模型名就是被授权的那个，不再有第二个白名单键。"""
    policy = _policy("deepseek-chat")

    assert dict(policy.models) == {"explorer": "deepseek-chat"}
    # 不写这一位时没有绑定（继承父），既有形状逐点不变。
    assert dict(_policy().models) == {}


def test_a_model_must_be_a_non_blank_string() -> None:
    """空串、纯空白、非字符串都是 `CONFIG_INVALID_VALUE`，`detail` 点名那一档 preset。"""
    for bad in ("", "   ", 3, ["deepseek-chat"]):
        failure = build_subagent_policy(_presets(bad), provider="deepseek")

        assert isinstance(failure, ConfigFailure), bad
        assert failure.code == "CONFIG_INVALID_VALUE", bad
        assert "explorer" in failure.detail, bad


def test_a_model_binding_under_mock_is_a_config_failure() -> None:
    """mock 没有端点，模型名在那里没有意义：直接失败，MUST NOT 静默忽略。"""
    failure = build_subagent_policy(_presets("deepseek-chat"), provider="mock")

    assert isinstance(failure, ConfigFailure)
    assert failure.code == "CONFIG_INVALID_VALUE"
    assert "explorer" in failure.detail
    # 同一份配置换个真 provider 就合法：这条判据钉的是「mock 才失败」。
    assert isinstance(_policy("deepseek-chat"), DefaultSubagentPolicy)


def test_a_tier_key_is_still_an_unknown_key() -> None:
    """档位词不是配置面：`tier` / `auto` 都是 `CONFIG_UNKNOWN_KEY`。"""
    for key in ("tier", "auto"):
        presets = _presets("deepseek-chat")
        presets["presets"]["explorer"][key] = "fast"

        failure = build_subagent_policy(presets, provider="deepseek")

        assert isinstance(failure, ConfigFailure), key
        assert failure.code == "CONFIG_UNKNOWN_KEY", key
        assert key in failure.detail, key


def test_the_cli_refuses_a_model_binding_under_mock(tmp_path: Path) -> None:
    """装配期失败：退出码 2、`INVALID_ARGUMENT` 面上、`sessions/` 里没有新日志。"""
    (tmp_path / "mini.config.toml").write_text(
        '[subagent.presets.explorer]\ntools = ["read"]\nmodel = "deepseek-chat"\n',
        encoding="utf-8",
    )

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2, result.stderr
    assert "INVALID_ARGUMENT" in result.stderr
    # 失败理由是「mock 下模型无处生效」，不是「未知键」。
    assert "mock" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


# --- 2. 派发期查表（seam ⑦ 委派） ------------------------------------------


async def test_a_preset_model_binds_the_child_endpoint(tmp_path: Path) -> None:
    """A1：子会话每一步都是 preset 的模型；父会话不变；端点另三条与父逐字相同。"""
    requests, child_start, _ = await _spawn_child(tmp_path, "deepseek-chat")
    parent_requests = _payloads(tmp_path / "s-parent.jsonl", "model/request")

    assert {request["model"] for request in requests} == {"deepseek-chat"}
    assert {request["model"] for request in parent_requests} == {"deepseek-reasoner"}
    assert child_start[0]["model"] == "deepseek-chat"
    assert (child_start[0]["base_url"], child_start[0]["api_key_env"]) == (
        PARENT_ENDPOINT.base_url,
        PARENT_ENDPOINT.api_key_env,
    )
    assert {request["provider"] for request in requests} == {"deepseek"}


async def test_a_preset_without_a_model_inherits_the_parent(tmp_path: Path) -> None:
    """A2：没写 `model` 的 preset 逐字继承父端点（模型与另三条都一样）。"""
    requests, child_start, _ = await _spawn_child(tmp_path, None)

    assert {request["model"] for request in requests} == {"deepseek-reasoner"}
    assert child_start[0]["model"] == "deepseek-reasoner"
    assert (child_start[0]["base_url"], child_start[0]["api_key_env"]) == (
        PARENT_ENDPOINT.base_url,
        PARENT_ENDPOINT.api_key_env,
    )


async def test_a_budget_break_keeps_a_single_model(tmp_path: Path) -> None:
    """A5：被 `TEAM_BUDGET_EXCEEDED` 收尾的子会话只调用过一个模型，没有换模型续跑。"""
    root = tmp_path / "budget"
    root.mkdir()
    policy = _policy("deepseek-chat")
    entries: list[dict[str, object]] = [
        tool_call_entry("subagent", "c1", task="读 AGENTS.md 首段", agent_preset="explorer"),
        {
            **dict(DONE),
            "content": "子完成",
            "usage": {"input_tokens": 90, "output_tokens": 10},
        },
        DONE,
    ]

    await run_fixture_session(
        root,
        "s-parent",
        entries,
        registry=ToolRegistry([*file_tool_definitions(), *subagent_tool_definitions(policy)]),
        prompt="父任务",
        provider_name="deepseek",
        endpoint=PARENT_ENDPOINT,
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
        team_budget=TeamBudget(max_tokens=50),
    )

    child = _child_paths(root)
    assert len(child) == 1, child
    assert [record["stop_reason"] for record in _payloads(child[0], "turn/end")] == [
        "TEAM_BUDGET_EXCEEDED"
    ]
    models = [record["model"] for record in _payloads(child[0], "model/request")]
    assert models == ["deepseek-chat"]


# --- 3. 冻结面与解耦（seam ② / ⑥） ----------------------------------------


def test_the_tool_face_has_no_model_field() -> None:
    """A3：`subagent` 与 `team_spawn` 的入参 schema（含嵌套）里没有模型相关键。"""
    policy = _policy("deepseek-chat")
    registry = ToolRegistry([*subagent_tool_definitions(policy), *team_tool_definitions()])

    def keys(schema: Any) -> set[str]:
        found: set[str] = set()
        if isinstance(schema, dict):
            for key, value in schema.items():
                found.add(key)
                found |= keys(value)
        elif isinstance(schema, list):
            for item in schema:
                found |= keys(item)
        return found

    for name in ("subagent", "team_spawn"):
        definition = registry.lookup(name)
        assert definition is not None, name
        assert keys(definition.args_model.model_json_schema()) & MODEL_KEYS == set(), name


async def test_changing_the_model_does_not_touch_tools_or_fences(tmp_path: Path) -> None:
    """A6：只改模型时，子的工具表、沙箱、审批与步上限逐字不变。"""
    _, first_start, first_turn = await _spawn_child(tmp_path / "first", "deepseek-chat")
    _, second_start, second_turn = await _spawn_child(tmp_path / "second", "deepseek-chat-v2")

    assert first_start[0]["model"] != second_start[0]["model"]
    for key in ("tools", "max_steps", "sandbox", "approval"):
        assert first_start[0][key] == second_start[0][key], key
    assert first_turn == second_turn


def test_the_model_binding_changes_the_deploy_hash() -> None:
    """模型绑定是部署组合事实的一部分：只改它也要换 `config_hash`。"""
    first = _policy("deepseek-chat")
    second = _policy("deepseek-chat-v2")
    wider = build_subagent_policy(
        {
            "allowed_presets": ["explorer"],
            "presets": {"explorer": {"tools": ["read", "glob"], "model": "deepseek-chat"}},
        },
        provider="deepseek",
    )

    assert isinstance(wider, DefaultSubagentPolicy)
    assert first.info.config_hash != second.info.config_hash
    assert first.info.config_hash != wider.info.config_hash


async def test_the_mock_parent_still_runs_without_a_model_binding(tmp_path: Path) -> None:
    """零回归守卫：不写 `model` 时 mock 下一切照旧（子 `model/request` 的端点字段是 null）。"""
    policy = _policy(provider=None)
    entries: list[dict[str, object]] = [
        tool_call_entry("subagent", "c1", task="看 a.md", agent_preset="explorer"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=ToolRegistry([*file_tool_definitions(), *subagent_tool_definitions(policy)]),
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
    )

    child = _child_paths(tmp_path)
    assert len(child) == 1, child
    assert [record["model"] for record in _payloads(child[0], "model/request")] == [None]
