"""P4：成员 preset 绑定的模型必须落到 HTTP 请求体（seam ⑦ 委派 x 真 HTTP）。

判据只认假端点收到的请求体（`model` / `Authorization` / 路径 / `reasoning_effort`），
MUST NOT 拿 `model/request` 这类由同一份 `settings` 写出的日志字段当判据——那正是 UAT
假绿的来源：日志写绑定模型、线路上发的仍是父模型。日志字段在这里只作「两处同源」的
伴随断言。旧批量测试用 `FixtureProvider`，日志写什么就过什么，判不到线路。
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest

from cli_blackbox import _FakeEndpoint
from mini_harness.components import DEFAULT_COMPONENTS, SubagentRequest
from mini_harness.config import (
    ConfigFailure,
    TeamPresetCatalog,
    build_subagent_policy,
    build_team_presets,
    load_config,
)
from mini_harness.events import EventRecord, LogTail, read_events
from mini_harness.events.fold import Message
from mini_harness.loop.settings import ProviderEndpoint
from mini_harness.provider import ProviderFailure
from mini_harness.provider.openai_compat import OpenAICompatProvider
from mini_harness.tools.subagent import DefaultSubagentPolicy, TeamPresetTable
from tool_harness import build_session_env

PARENT_MODEL = "parent-model"
BOUND_MODEL = "cheap-model"
SIBLING_MODEL = "review-model"
LIVE_MODEL = "live-model"
API_KEY_ENV = "PARENT_API_KEY"
PARENT_KEY = "parent-secret"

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

#: 三个 preset：两个有绑定（兄弟互不串用）、一个不写 `model`（继承父）。
TIERED_CONFIG = f"""
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "{BOUND_MODEL}"

[team.presets.verifier]
tools = ["read"]
model = "{SIBLING_MODEL}"

[team.presets.reviewer]
tools = ["read"]
"""


def _policy(tmp_path: Path, config: str = TIERED_CONFIG) -> DefaultSubagentPolicy:
    """按生产装配的顺序编出成员策略：配置 → 整表 → 目录 → 策略（不建会话）。"""
    path = tmp_path / "mini.config.toml"
    path.write_text(config, encoding="utf-8")
    values = load_config(path)
    assert not isinstance(values, ConfigFailure), values
    table = build_team_presets(values.get("team"))
    assert isinstance(table, TeamPresetTable), table
    catalog = TeamPresetCatalog(path, allowed=table.ids(), table=table)
    policy = build_subagent_policy(values.get("subagent"), team_presets=catalog)
    assert isinstance(policy, DefaultSubagentPolicy), policy
    return policy


def _lead(
    tmp_path: Path,
    policy: DefaultSubagentPolicy,
    provider: OpenAICompatProvider,
    endpoint: ProviderEndpoint,
) -> Any:
    """一个父会话：委派策略换成刚从配置编出的那一份，provider 是真适配器。"""
    _, parent = build_session_env(
        tmp_path,
        "s-lead",
        provider,
        provider_name="deepseek",
        endpoint=endpoint,
        components=replace(DEFAULT_COMPONENTS, subagent=policy),
    )
    return parent


def _provider(fake: _FakeEndpoint, model: str, **facts: Any) -> OpenAICompatProvider:
    return OpenAICompatProvider(
        base_url=fake.base_url,
        model=model,
        api_key=PARENT_KEY,
        provider_name="deepseek",
        **facts,
    )


def _endpoint(fake: _FakeEndpoint, model: str) -> ProviderEndpoint:
    return ProviderEndpoint(base_url=fake.base_url, model=model, api_key_env=API_KEY_ENV)


def _spawn_member(parent: Any, preset: str, name: str) -> Path:
    """按生产派生路径建一名成员，返回它的子日志路径；成员在后台跨轮存活（C-10）。"""
    outcome = parent.components.subagent.spawn_member(
        SubagentRequest(task="读 AGENTS.md 首段", preset=preset, name=name),
        parent,
        parent_tool_call_id="c1",
    )
    assert outcome.status == "ok", outcome
    return parent.log.path.with_name(f"{outcome.session_id}.jsonl")


async def _wait_turn_end(path: Path, timeout: float = 5.0) -> None:
    """等成员的这一轮落盘：`turn/end` 之后的阻塞是 idle 等消息，判据已经可读。

    用 `LogTail` 增量读：追加者写到一半的残行不会被解析，轮询也不会被半条记录判红。
    """
    tail = LogTail(path)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        records = tail.read_new()
        if isinstance(records, list) and any(record.type == "turn/end" for record in records):
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"{path.name} 没有写出 turn/end")


async def _stop_members(parent: Any) -> None:
    tasks = list(parent.delegation.member_tasks.values())
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


def _records(path: Path) -> list[EventRecord]:
    records = read_events(path)
    assert isinstance(records, list), records
    return records


def _payloads(path: Path, event_type: str) -> list[dict[str, Any]]:
    return [dict(record.payload) for record in _records(path) if record.type == event_type]


def _models(path: Path) -> set[Any]:
    return {payload.get("model") for payload in _payloads(path, "model/request")}


# --- 1. 请求体里的模型是绑定值（seam ⑦ x 真 HTTP） ---------------------------


@pytest.mark.asyncio
async def test_the_member_request_body_carries_the_bound_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """判据 1 + 2 + 6：只改 `endpoint` 时这条红（请求体仍是父模型）。

    `api_key_env` 在环境里被改成另一个值：克隆必须用构造期那份密钥，不能重读环境
    （`build_provider` 那条重建路径会把它读成 `from-env`）。
    """
    monkeypatch.setenv(API_KEY_ENV, "from-env")
    policy = _policy(tmp_path)
    with _FakeEndpoint(status=200, body=_OK_BODY) as fake:
        parent = _lead(
            tmp_path,
            policy,
            _provider(fake, PARENT_MODEL, reasoning_effort="low"),
            _endpoint(fake, PARENT_MODEL),
        )
        child_log = _spawn_member(parent, "explorer", "scout")
        await _wait_turn_end(child_log)
        await _stop_members(parent)
        requests = list(fake.requests)
        base_url = fake.base_url

    assert len(requests) == 1, requests
    request = requests[0]
    # 判据 1：请求体（不是日志）。
    assert request["body"]["model"] == BOUND_MODEL
    # 判据 2：密钥值、路径、思考档都随父，逐个取自构造期事实。
    assert request["authorization"] == f"Bearer {PARENT_KEY}"
    assert request["path"] == "/v1/chat/completions"
    assert request["body"]["reasoning_effort"] == "low"
    # 伴随断言：日志与线路同源（P4 之后才成立），另两条端点事实随父。
    start = _payloads(child_log, "session/start")[0]
    assert start["model"] == BOUND_MODEL
    assert start["provider"] == "deepseek"
    assert start["base_url"] == base_url
    assert _models(child_log) == {BOUND_MODEL}
    # 判据 6：`api_key_env` 只在端点事实上记名字，值不写进日志。
    assert start["api_key_env"] == API_KEY_ENV
    assert PARENT_KEY not in child_log.read_text(encoding="utf-8")


def test_with_model_copies_every_endpoint_fact() -> None:
    """判据 2 的逐项：transport / proxy / timeout_s 也随父，不是只透传前四项。"""
    transport = httpx.AsyncHTTPTransport(proxy="http://127.0.0.1:1")
    provider = OpenAICompatProvider(
        base_url="http://127.0.0.1:1/v1",
        model=PARENT_MODEL,
        api_key=PARENT_KEY,
        reasoning_effort="medium",
        transport=transport,
        proxy="http://127.0.0.1:2",
        timeout_s=3.5,
    )

    clone = provider.with_model(BOUND_MODEL)

    assert clone._model == BOUND_MODEL
    assert clone._base_url == "http://127.0.0.1:1/v1"
    assert clone._api_key == PARENT_KEY
    assert clone._reasoning_effort == "medium"
    assert clone._transport is transport
    assert clone._proxy == "http://127.0.0.1:2"
    assert clone._timeout_s == 3.5
    # 克隆不改原实例：原地改会串父会话与兄弟成员。
    assert provider._model == PARENT_MODEL


# --- 2. 父会话与兄弟成员都不受牵连 -------------------------------------------


@pytest.mark.asyncio
async def test_the_parent_keeps_its_own_model_after_a_member_ran(tmp_path: Path) -> None:
    """判据 3：成员跑完后父会话再发一次请求，请求体仍是父模型。"""
    policy = _policy(tmp_path)
    with _FakeEndpoint(status=200, body=_OK_BODY) as fake:
        parent = _lead(
            tmp_path, policy, _provider(fake, PARENT_MODEL), _endpoint(fake, PARENT_MODEL)
        )
        child_log = _spawn_member(parent, "explorer", "scout")
        await _wait_turn_end(child_log)
        await _stop_members(parent)
        assert [seen["body"]["model"] for seen in fake.requests] == [BOUND_MODEL]

        answer = await parent.provider.generate(
            [Message(role="user", content="父会话的下一步")], [], asyncio.Event()
        )
        assert not isinstance(answer, ProviderFailure), answer
        parent_requests = [seen["body"]["model"] for seen in fake.requests]

    assert parent_requests == [BOUND_MODEL, PARENT_MODEL]


@pytest.mark.asyncio
async def test_two_members_with_different_presets_do_not_share_models(tmp_path: Path) -> None:
    """判据 4：两个不同 preset 的成员并发，各自请求体是自己的模型。"""
    policy = _policy(tmp_path)
    with _FakeEndpoint(status=200, body=_OK_BODY) as fake:
        parent = _lead(
            tmp_path, policy, _provider(fake, PARENT_MODEL), _endpoint(fake, PARENT_MODEL)
        )
        explorer_log = _spawn_member(parent, "explorer", "scout")
        verifier_log = _spawn_member(parent, "verifier", "critic")
        await asyncio.gather(_wait_turn_end(explorer_log), _wait_turn_end(verifier_log))
        await _stop_members(parent)
        bodies = [seen["body"]["model"] for seen in fake.requests]
        authorizations = {seen["authorization"] for seen in fake.requests}

    assert sorted(bodies) == sorted([BOUND_MODEL, SIBLING_MODEL])
    assert authorizations == {f"Bearer {PARENT_KEY}"}


# --- 3. 运行期切过模型之后派生（宿主换实例那条路径） -------------------------


@pytest.mark.asyncio
async def test_a_member_picks_the_live_provider_after_a_runtime_switch(tmp_path: Path) -> None:
    """判据 5：宿主换过 provider 实例之后派生，克隆到的是活实例的事实。

    装配期那份是 `parent-model` + `high`；活实例换成 `live-model` + `max`。两个判据：
    没有绑定的成员继承活实例的模型；有绑定的成员只换模型，思考档仍取活实例（不是
    `settings` 重解析出来的 `high`）。
    """
    policy = _policy(tmp_path)
    with _FakeEndpoint(status=200, body=_OK_BODY) as fake:
        parent = _lead(
            tmp_path,
            policy,
            _provider(fake, PARENT_MODEL, reasoning_effort="high"),
            _endpoint(fake, PARENT_MODEL),
        )
        # 宿主 `_apply_pending` 的形状：换 provider 实例 + 换端点里的模型名。
        live = _provider(fake, LIVE_MODEL, reasoning_effort="max")
        parent = replace(
            parent,
            provider=live,
            settings=replace(parent.settings, endpoint=_endpoint(fake, LIVE_MODEL)),
        )

        inherited_log = _spawn_member(parent, "reviewer", "scout")
        bound_log = _spawn_member(parent, "explorer", "critic")
        await asyncio.gather(_wait_turn_end(inherited_log), _wait_turn_end(bound_log))
        await _stop_members(parent)
        bodies = [seen["body"] for seen in fake.requests]

    assert sorted(body["model"] for body in bodies) == sorted([LIVE_MODEL, BOUND_MODEL])
    bound = next(body for body in bodies if body["model"] == BOUND_MODEL)
    # 克隆自活实例：装配期那份是 `high`，`settings` 重解析也会是 `high`。
    assert bound["reasoning_effort"] == "max"
    # 日志面同源：继承的那条写活实例的模型，绑定的那条写绑定值。
    assert _models(inherited_log) == {LIVE_MODEL}
    assert _models(bound_log) == {BOUND_MODEL}
