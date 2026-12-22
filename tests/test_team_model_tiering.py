"""Phase 3 `team-model-tiering`（D4）：成员 preset 的静态模型绑定（seam ② / ⑦）。

基线是 `change/team-preset-hot-reload-impl@b080fbc`：`[team.presets.*]` 的整表校验、
派生快照与热重载已在那里落地；配置层判据在 `tests/test_team_presets.py`，本文件只钉
派生侧的增量判据：成员日志的 `model/request` / `session/start`、快照 revision、工具面。

已定口径（2026-12-21）：preset 表即白名单；mock 下写 `model` 直接失败；非法模型在装配期
拒绝，不在派发期；模型进快照事实，新派生用新模型、已派生成员不变。
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from cli_blackbox import _FakeEndpoint
from mini_harness.components import SubagentRequest
from mini_harness.config import (
    TeamPresetCatalog,
    build_subagent_policy,
    build_team_presets,
)
from mini_harness.events import LogReadFailure, read_events
from mini_harness.loop.settings import ProviderEndpoint, TeamBudget
from mini_harness.provider import FixtureProvider, Provider
from mini_harness.provider.openai_compat import OpenAICompatProvider
from mini_harness.tools import ToolRegistry
from mini_harness.tools.subagent import (
    DefaultSubagentPolicy,
    TeamPresetTable,
    subagent_tool_definitions,
)
from mini_harness.tools.team_messaging import team_tool_definitions
from tool_harness import DEFAULT_TEST_COMPONENTS, DONE, build_session_env

#: 父会话生效的端点：三条结伴事实，只有 `model` 会被 preset 覆盖。
PARENT_ENDPOINT = ProviderEndpoint(
    base_url="https://api.deepseek.com",
    model="deepseek-reasoner",
    api_key_env="DEEPSEEK_API_KEY",
)

PARENT_MODEL = "deepseek-reasoner"
BOUND_MODEL = "deepseek-chat"
MODEL_KEYS = {"model", "tier", "auto"}


def _team_config(model: Any = None) -> dict[str, Any]:
    """`[team].presets` 的一档 `explorer`；`model` 给了就写进去。"""
    spec: dict[str, Any] = {"tools": ["read"]}
    if model is not None:
        spec["model"] = model
    return {"enabled": True, "presets": {"explorer": spec}}


def _table(model: Any = None) -> TeamPresetTable:
    table = build_team_presets(_team_config(model), provider="deepseek")
    assert isinstance(table, TeamPresetTable), table
    return table


def _catalog(tmp_path: Path, model: Any = None) -> tuple[TeamPresetCatalog, Path]:
    """写一份真实配置文件，再按装配期的同一路径建 catalog（重载读的是它）。"""
    path = tmp_path / "mini.config.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read"]\n'
        + (f'model = "{model}"\n' if model is not None else ""),
        encoding="utf-8",
    )
    table = _table(model)
    catalog = TeamPresetCatalog(
        path,
        allowed=table.ids(),
        table=table,
        provider="deepseek",
        # 本文件判的是派生事实，不判重载日志行。
        on_event=lambda _event: None,
    )
    return catalog, path


def _payloads(path: Path, event_type: str) -> list[dict[str, Any]]:
    records = read_events(path)
    if isinstance(records, LogReadFailure):
        raise AssertionError(records.detail)
    return [dict(record.payload) for record in records if record.type == event_type]


async def _wait_for(path: Path, event_type: str, *, timeout: float = 5.0) -> None:
    """等到子日志出现该类记录；成员随后会停在 idle 等消息，不等它自然收尾。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _payloads(path, event_type):
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"子日志没有写出 {event_type}")


async def _spawn_member(
    root: Path,
    catalog: TeamPresetCatalog,
    *,
    preset: str = "explorer",
    entries: list[dict[str, Any]] | None = None,
    budget: TeamBudget | None = None,
    provider: Provider | None = None,
    endpoint: ProviderEndpoint | None = None,
) -> Path:
    """按生产派生路径建一个成员，等它跑完一轮，再取消它的 idle 等待。

    父会话本身不跑：fixture 的第一条归成员，模型只看成员自己的 `model/request`。
    """
    root.mkdir(parents=True, exist_ok=True)
    policy = build_subagent_policy(None, team_presets=catalog)
    assert isinstance(policy, DefaultSubagentPolicy), policy
    _, parent = build_session_env(
        root,
        "s-parent",
        FixtureProvider(entries=[DONE] if entries is None else entries)
        if provider is None
        else provider,
        provider_name="deepseek",
        endpoint=PARENT_ENDPOINT if endpoint is None else endpoint,
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
        team_budget=budget,
    )
    outcome = policy.spawn_member(
        SubagentRequest(task="读 AGENTS.md 首段", preset=preset, name="scout"),
        parent,
        parent_tool_call_id=None,
    )
    assert outcome.status == "ok", outcome
    path = root / f"{outcome.session_id}.jsonl"
    task = parent.delegation.member_tasks[outcome.session_id]
    try:
        await _wait_for(path, "turn/end")
    finally:
        # 成员在轮边界阻塞等消息（C-10）：判据只到这一轮为止，取消它的 idle。
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    return path


# --- 1. 派生期快照（seam ⑦ 委派） -----------------------------------------


async def test_a_member_preset_model_binds_the_child_endpoint(tmp_path: Path) -> None:
    """成员每一步都是 preset 的模型；端点另三条与父逐字相同。"""
    catalog, _ = _catalog(tmp_path, BOUND_MODEL)

    log = await _spawn_member(tmp_path, catalog)
    requests = _payloads(log, "model/request")
    start = _payloads(log, "session/start")

    assert {request["model"] for request in requests} == {BOUND_MODEL}
    assert start[0]["model"] == BOUND_MODEL
    assert (start[0]["base_url"], start[0]["api_key_env"]) == (
        PARENT_ENDPOINT.base_url,
        PARENT_ENDPOINT.api_key_env,
    )
    assert {request["provider"] for request in requests} == {"deepseek"}


async def test_a_member_preset_without_a_model_inherits_the_parent(tmp_path: Path) -> None:
    """没写 `model` 的成员 preset 逐字继承父端点（模型与另三条都一样）。"""
    catalog, _ = _catalog(tmp_path)

    log = await _spawn_member(tmp_path, catalog)
    start = _payloads(log, "session/start")

    assert {request["model"] for request in _payloads(log, "model/request")} == {PARENT_MODEL}
    assert start[0]["model"] == PARENT_MODEL
    assert (start[0]["base_url"], start[0]["api_key_env"]) == (
        PARENT_ENDPOINT.base_url,
        PARENT_ENDPOINT.api_key_env,
    )


async def test_a_reloaded_model_only_changes_the_next_member(tmp_path: Path) -> None:
    """模型的快照语义：改表后新派生用新模型，已派生成员的日志与 revision 都不变。"""
    catalog, path = _catalog(tmp_path, BOUND_MODEL)
    old = await _spawn_member(tmp_path, catalog)
    old_start = _payloads(old, "session/start")
    before = old.read_bytes()

    path.write_text(
        '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read"]\n'
        'model = "deepseek-reasoner"\n',
        encoding="utf-8",
    )

    assert {request["model"] for request in _payloads(old, "model/request")} == {BOUND_MODEL}
    new = await _spawn_member(tmp_path, catalog)
    new_start = _payloads(new, "session/start")

    assert {request["model"] for request in _payloads(new, "model/request")} == {PARENT_MODEL}
    assert old_start[0]["components"] != new_start[0]["components"]
    assert old.read_bytes() == before


async def test_a_budget_break_keeps_a_single_model(tmp_path: Path) -> None:
    """被 `TEAM_BUDGET_EXCEEDED` 收尾的成员只调用过一个模型，没有换模型续跑。"""
    catalog, _ = _catalog(tmp_path, BOUND_MODEL)
    log = await _spawn_member(
        tmp_path,
        catalog,
        entries=[
            {
                **dict(DONE),
                "usage": {"input_tokens": 90, "output_tokens": 10},
            }
        ],
        budget=TeamBudget(max_tokens=50),
    )

    assert [record["stop_reason"] for record in _payloads(log, "turn/end")] == [
        "TEAM_BUDGET_EXCEEDED"
    ]
    assert [record["model"] for record in _payloads(log, "model/request")] == [BOUND_MODEL]


# --- 2. 冻结面与解耦（seam ② / ⑥） ----------------------------------------


def test_the_tool_face_has_no_model_field() -> None:
    """`subagent` 与 `team_spawn` 的入参 schema（含嵌套）里没有模型相关键。"""
    policy = build_subagent_policy(None, team_presets=_table(BOUND_MODEL))
    assert isinstance(policy, DefaultSubagentPolicy)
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
    """只改模型时，成员的工具表、沙箱、审批与步上限逐字不变。"""
    first_catalog, _ = _catalog(tmp_path / "first", BOUND_MODEL)
    second_catalog, _ = _catalog(tmp_path / "second", "deepseek-chat-v2")

    first = await _spawn_member(tmp_path / "first", first_catalog)
    second = await _spawn_member(tmp_path / "second", second_catalog)
    first_start = _payloads(first, "session/start")
    second_start = _payloads(second, "session/start")

    assert first_start[0]["model"] != second_start[0]["model"]
    for key in ("tools", "max_steps", "sandbox", "approval"):
        assert first_start[0][key] == second_start[0][key], key
    assert _payloads(first, "turn/start") == _payloads(second, "turn/start")


# --- 3. 线路上发的模型（seam ⑦ 委派 x 真 HTTP） ----------------------------


#: 假端点的合法回包：一轮就停，成员不进入工具调用。
_OK_BODY: dict[str, Any] = {
    "id": "chatcmpl-1",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "done", "tool_calls": []},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 11, "completion_tokens": 5, "total_tokens": 16},
}

PARENT_API_KEY = "parent-secret"


async def test_the_member_request_body_carries_the_bound_model(tmp_path: Path) -> None:
    """模型绑定必须落到 HTTP 请求体：只改 `settings.endpoint` 只改日志，line 上仍是父的模型。

    真适配器 + loopback 假端点：判据读服务端收到的 `model`、`Authorization` 与路径，
    不读 `model/request` 这类由同一份 settings 写出的日志字段（那是自证）。
    """
    catalog, _ = _catalog(tmp_path, BOUND_MODEL)
    with _FakeEndpoint(status=200, body=_OK_BODY) as fake:
        endpoint = ProviderEndpoint(
            base_url=fake.base_url, model=PARENT_MODEL, api_key_env="PARENT_API_KEY"
        )
        provider = OpenAICompatProvider(
            base_url=endpoint.base_url, model=endpoint.model, api_key=PARENT_API_KEY
        )

        log = await _spawn_member(tmp_path, catalog, provider=provider, endpoint=endpoint)

    assert [seen["body"]["model"] for seen in fake.requests] == [BOUND_MODEL]
    assert {seen["authorization"] for seen in fake.requests} == {f"Bearer {PARENT_API_KEY}"}
    assert {seen["path"] for seen in fake.requests} == {"/v1/chat/completions"}
    # 日志面上的绑定也仍然在：两处必须同源，不能一处改一处不改。
    assert _payloads(log, "session/start")[0]["model"] == BOUND_MODEL
