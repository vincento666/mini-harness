"""seam ①/⑦：团队预算与熔断（C-08）。

判据只钉外部可观察值：`step/end` / `turn/end` / `session/end` 的 `stop_reason`、
父会话那条 `tool/result`、日志里的事件类型与既有 `sandbox` / `approval` 事实。
"""

from __future__ import annotations

import asyncio
import json
from argparse import Namespace
from collections.abc import Sequence
from pathlib import Path

from cli_blackbox import _cli
from mini_harness.cli.main import (
    EXIT_TEAM_BUDGET_EXCEEDED,
    exit_code_for,
)
from mini_harness.config.assembly import (
    build_team_budget,
    build_team_enabled,
    build_team_question_routing,
)
from mini_harness.config.layering import layer_settings
from mini_harness.config.load import ConfigFailure, validate_config
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.reader import LogReadFailure
from mini_harness.goals import GoalSnapshot
from mini_harness.loop import STOP_REASONS, RunOutcome, run_session_env, start_session
from mini_harness.loop.goal_driver import NO_CONTINUE_REASONS, next_round
from mini_harness.loop.settings import SessionSettings, TeamBudget
from mini_harness.loop.turn_loop import TurnOutcome, settle_turn
from mini_harness.provider import FixtureProvider
from mini_harness.session.assembly import AssemblyRequest, Failure
from mini_harness.session.delegation import MAX_MEMBERS
from mini_harness.session.host import (
    HostSession,
    HostState,
    MessageAccepted,
    create_session,
    submit_message,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.subagent import DefaultSubagentPolicy, subagent_tool_definitions
from tool_harness import (
    DONE,
    build_session_env,
    run_fixture_session,
    run_session_fixture,
    timed_registry,
    tool_call,
    tool_call_entry,
    turn_entry,
)

OBJECTIVE = "把这次运行跑完"
BUDGET = "TEAM_BUDGET_EXCEEDED"


def _records(log: EventLog) -> Sequence[EventRecord]:
    records = read_events(log.path)
    if isinstance(records, LogReadFailure):
        raise AssertionError(records.detail)
    return records


def _records_path(tmp_path: Path, session_id: str) -> Sequence[EventRecord]:
    """子会话的日志按 id 命名，落在父日志同一个目录里。"""
    records = read_events(tmp_path / f"{session_id}.jsonl")
    if isinstance(records, LogReadFailure):
        raise AssertionError(records.detail)
    return records


def _stop_reasons(records: Sequence[EventRecord], event_type: str) -> list[str]:
    return [str(record.payload["stop_reason"]) for record in records if record.type == event_type]


def _usage(entry: dict[str, object], *, input_tokens: int, output_tokens: int) -> dict[str, object]:
    """一步的用量：四桶里只给两桶，另外两桶缺省 0（`usage` 的四桶按缺失补 0）。"""
    return {
        **entry,
        "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
    }


def test_the_stop_reason_vocabulary_gains_exactly_one_value() -> None:
    """词表只多 `TEAM_BUDGET_EXCEEDED`：多一个别的值、少一个既有值都算红。"""
    expected = frozenset(
        {
            "MODEL_COMPLETED",
            "TOOL_CALLS",
            "MAX_STEPS",
            "PROVIDER_ERROR",
            "NETWORK_ERROR",
            "ABORTED",
            "FENCE_DENIED",
            "CONTEXT_WINDOW_EXCEEDED",
            "TEAM_BUDGET_EXCEEDED",
        }
    )

    assert expected == STOP_REASONS


def test_a_budget_cut_round_does_not_start_another_round() -> None:
    """熔断不续轮：有 active 目标且已武装，也停在原地。"""
    active = GoalSnapshot(
        id="g1", revision=1, objective=OBJECTIVE, phase="active", max_rounds=3, rounds_started=1
    )

    assert "TEAM_BUDGET_EXCEEDED" in NO_CONTINUE_REASONS
    assert next_round(goal=active, armed=True, stop_reason="TEAM_BUDGET_EXCEEDED").kind == "stop"


def test_the_budget_is_off_unless_the_deployment_says_otherwise() -> None:
    """缺省全 0，且三条上限逐条读；关闭时 `enabled` 是假（调用点据此整段不执行）。"""
    absent = build_team_budget(None)

    assert (absent.max_tokens, absent.max_wall_seconds, absent.max_steps) == (0, 0, 0)
    assert absent.enabled is False
    # 没配这一节时，会话设置里的预算也是「全关」——与加这个字段之前逐点等价。
    settings = SessionSettings(workspace=Path("/tmp"), provider_name="mock", max_steps=8)
    assert settings.team_budget.enabled is False

    given = build_team_budget(
        {"budget": {"max_tokens": 200000, "max_wall_seconds": 900, "max_steps": 40}}
    )
    assert (given.max_tokens, given.max_wall_seconds, given.max_steps) == (200000, 900, 40)
    assert given.enabled is True


def test_a_bad_budget_value_is_a_config_failure_before_the_session_starts() -> None:
    negative = build_team_budget({"budget": {"max_tokens": -1}})
    assert isinstance(negative, ConfigFailure)
    assert negative.code == "CONFIG_INVALID_VALUE"

    for bad in (True, "900", 1.5):
        failure = build_team_budget({"budget": {"max_wall_seconds": bad}})
        assert isinstance(failure, ConfigFailure)
        assert failure.code == "CONFIG_INVALID_VALUE"

    unknown = build_team_budget({"budget": {"max_token": 1}})
    assert isinstance(unknown, ConfigFailure)
    assert unknown.code == "CONFIG_UNKNOWN_KEY"

    stray = build_team_budget({"maxTokens": 1})
    assert isinstance(stray, ConfigFailure)
    assert stray.code == "CONFIG_UNKNOWN_KEY"


def test_the_config_file_accepts_the_team_section() -> None:
    """`[team.budget]` 是配置文件键（TOML 三键嵌套表）；形状不对是配置层的类型错误。"""
    assert validate_config({"team": {"budget": {"max_tokens": 1}}}) is None
    failure = validate_config({"team": 1})
    assert failure is not None
    assert failure.code == "CONFIG_INVALID_VALUE"


def test_the_question_routing_key_is_a_closed_three_way_switch() -> None:
    """`[team] question_routing`（S3-B）：三档闭集，缺省 `lead`；新键已登记进 `[team]`。"""
    assert build_team_question_routing(None) == "lead"
    assert build_team_question_routing({}) == "lead"
    for value in ("lead", "human", "off"):
        assert build_team_question_routing({"question_routing": value}) == value

    for bad in ("auto", 1, None):
        failure = build_team_question_routing({"question_routing": bad})
        assert isinstance(failure, ConfigFailure)
        assert failure.code == "CONFIG_INVALID_VALUE"

    # 新键进了 `_TEAM_KEYS`：整节校验不再把它当未知键，未知键仍然拒。
    assert build_team_budget({"question_routing": "off"}) == TeamBudget()
    assert validate_config({"team": {"question_routing": "human"}}) is None


def test_the_budget_defaults_are_closed_in_the_layer_stack() -> None:
    """三层塌陷后，「没配」与「配成全 0」同义；`team` 与 `goal` 一样只有配置文件一个来源。"""
    assert layer_settings(Namespace(), {}, {}).team is None
    assert layer_settings(Namespace(), {"team": {"budget": {"max_steps": 3}}}, {}).team == {
        "budget": {"max_steps": 3}
    }


def test_team_budget_zero_means_unlimited_per_dimension() -> None:
    assert TeamBudget().enabled is False
    assert TeamBudget(max_tokens=0, max_wall_seconds=0, max_steps=7).enabled is True


async def test_a_completing_step_still_gets_the_budget_word(tmp_path: Path) -> None:
    """硬上限优先于「这一步本来要收尾」：模型自己停手也改不掉超限的事实。"""
    provider = FixtureProvider(entries=[_usage(dict(DONE), input_tokens=90, output_tokens=10)])

    log, outcome = await run_session_fixture(
        tmp_path, "s-c08-complete", provider, team_budget=TeamBudget(max_tokens=50)
    )

    assert _stop_reasons(_records(log), "step/end") == [BUDGET]
    assert outcome.stop_reason == BUDGET


async def test_the_token_reading_sums_all_four_usage_buckets(tmp_path: Path) -> None:
    """四桶都进总账：缓存命中与写入这两桶漏掉就会少算（`reasoning` 是 output 的子集，不再加）。"""
    usage = {
        "input_tokens": 5,
        "cache_read_tokens": 60,
        "cache_write_tokens": 5,
        "output_tokens": 5,
        "reasoning_tokens": 4,
    }
    provider = FixtureProvider(entries=[{**dict(DONE), "usage": usage}])

    log, outcome = await run_session_fixture(
        tmp_path, "s-c08-buckets", provider, team_budget=TeamBudget(max_tokens=50)
    )

    assert outcome.stop_reason == BUDGET
    assert _stop_reasons(_records(log), "step/end") == [BUDGET]


async def test_going_over_the_token_limit_cuts_the_step_with_the_budget_word(
    tmp_path: Path,
) -> None:
    """token 是**运行级**累计：第一步 60 不超 100，第二步累到 120 就熔断。"""
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    provider = FixtureProvider(
        entries=[
            _usage(
                turn_entry(tool_call("read", "c1", file_path="a.md")),
                input_tokens=50,
                output_tokens=10,
            ),
            _usage(
                turn_entry(tool_call("read", "c2", file_path="a.md")),
                input_tokens=50,
                output_tokens=10,
            ),
            DONE,
        ]
    )

    log, outcome = await run_session_fixture(
        tmp_path, "s-c08-token", provider, team_budget=TeamBudget(max_tokens=100)
    )
    records = _records(log)

    assert outcome.stop_reason == BUDGET
    assert outcome.steps == 2
    # 超限的第二步收尾词是预算词；三处同词，且没有第三步。
    assert _stop_reasons(records, "step/end") == ["TOOL_CALLS", BUDGET]
    assert _stop_reasons(records, "turn/end") == [BUDGET]
    assert _stop_reasons(records, "session/end") == [BUDGET]
    assert [record.type for record in records].count("step/start") == 2


async def test_going_over_the_wall_clock_limit_cuts_the_step_with_the_budget_word(
    tmp_path: Path,
) -> None:
    """墙钟在步末按运行起点到边界的单调时钟差比较：慢的一步跑完就熔断。"""
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    observed: list[tuple[str, float, float]] = []
    provider = FixtureProvider(
        entries=[turn_entry(tool_call("read", "c1", file_path="a.md")), DONE]
    )

    log, outcome = await run_session_fixture(
        tmp_path,
        "s-c08-wall",
        provider,
        registry=timed_registry(observed, {"a.md": 1.1}),
        team_budget=TeamBudget(max_wall_seconds=1),
    )
    records = _records(log)

    assert outcome.stop_reason == BUDGET
    assert _stop_reasons(records, "step/end") == [BUDGET]
    assert _stop_reasons(records, "session/end") == [BUDGET]


async def test_the_wall_clock_comes_from_the_run_not_from_the_log_timestamps(
    tmp_path: Path,
) -> None:
    """日志里的 `ts` 来自更早的会话时不该误熔断：时长读的是单调时钟，不是 `ts` 差。"""
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    provider = FixtureProvider(entries=[DONE])
    log, env = build_session_env(
        tmp_path, "s-c08-wall-ts", provider, team_budget=TeamBudget(max_wall_seconds=1)
    )
    started = start_session(prompt="任务", entry="run", env=env)
    assert started is None
    # 把 `session/start` 的 `ts` 改成两年前：`seq` 不动，日志仍是合法记录。
    lines = log.path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    assert first["type"] == "session/start"
    first["ts"] = "2024-01-01T00:00:00+00:00"
    log.path.write_text(
        "\n".join([json.dumps(first, ensure_ascii=False), *lines[1:]]) + "\n", encoding="utf-8"
    )

    outcome = await run_session_env(prompt="任务", entry="run", env=env, cancel=asyncio.Event())

    assert outcome.stop_reason == "MODEL_COMPLETED"


async def test_the_team_step_cap_wins_over_max_steps_at_the_same_step(tmp_path: Path) -> None:
    """同一步两者都成立时记预算词；预算关掉才是 `MAX_STEPS`（零回归的对照）。"""
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    # 两侧都带用量：关闭预算时这些 token 一个都不该被当成上限（0 = 不限，不是 0 = 立刻熔断），
    # 开启后 token 这一维仍是 0（关），只有步数这一维会在第二步达到上限。
    used = [
        _usage(entry, input_tokens=50, output_tokens=10)
        for entry in (
            turn_entry(tool_call("read", "c1", file_path="a.md")),
            turn_entry(tool_call("read", "c2", file_path="a.md")),
            DONE,
        )
    ]

    log, outcome = await run_session_fixture(
        tmp_path,
        "s-c08-steps",
        FixtureProvider(entries=list(used)),
        max_steps=2,
        team_budget=TeamBudget(max_steps=2),
    )
    assert _stop_reasons(_records(log), "step/end") == ["TOOL_CALLS", BUDGET]
    assert outcome.stop_reason == BUDGET

    plain, control = await run_session_fixture(
        tmp_path / "off",
        "s-c08-steps-off",
        FixtureProvider(entries=list(used)),
        max_steps=2,
    )
    assert _stop_reasons(_records(plain), "step/end") == ["TOOL_CALLS", "MAX_STEPS"]
    assert control.stop_reason == "MAX_STEPS"


async def test_a_budget_cut_round_starts_no_next_round_even_with_an_active_goal(
    tmp_path: Path,
) -> None:
    """有 active 目标且已武装也不续轮：轮数与目标相位都不动。"""
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    log, env = build_session_env(
        tmp_path,
        "s-c08-no-continue",
        FixtureProvider(
            entries=[
                _usage(
                    turn_entry(tool_call("read", "c1", file_path="a.md")),
                    input_tokens=90,
                    output_tokens=10,
                )
            ]
        ),
        team_budget=TeamBudget(max_tokens=10),
    )
    snapshot = GoalSnapshot(
        id="g1", revision=1, objective=OBJECTIVE, phase="active", max_rounds=3, rounds_started=0
    )
    written = log.append("goal/updated", {"goal": snapshot.model_dump(exclude_none=True)})
    assert isinstance(written, EventRecord), written
    env.goal_runtime.armed = True

    outcome = await run_session_env(prompt="任务", entry="run", env=env, cancel=asyncio.Event())
    records = _records(log)

    assert outcome.stop_reason == BUDGET
    assert [record.type for record in records].count("turn/start") == 1
    goals = [record.payload["goal"] for record in records if record.type == "goal/updated"]
    assert goals[-1]["rounds_started"] == 0
    assert goals[-1]["phase"] == "active"


def test_settle_turn_disarms_the_goal_without_changing_its_phase(tmp_path: Path) -> None:
    """收尾判定只解除武装：熔断不是目标失败，`phase` 留在 `active`（人 `/goal resume` 可续）。"""
    _log, env = build_session_env(
        tmp_path,
        "s-c08-settle",
        FixtureProvider(entries=[DONE]),
        team_budget=TeamBudget(max_steps=1),
    )
    env.goal_runtime.armed = True

    settled = settle_turn(
        env=env, turn=TurnOutcome(stop_reason=BUDGET, steps=1), steps=1, goal_round=True
    )

    assert settled.failure is None
    assert settled.decision.kind == "stop"
    assert env.goal_runtime.armed is False


async def test_a_budget_cut_does_not_touch_the_other_axes(tmp_path: Path) -> None:
    """熔断不串轴：没有 `error/fence` / `error/context`，轮首的 sandbox / approval 不变。"""
    (tmp_path / "a.md").write_text("hello\n", encoding="utf-8")
    provider = FixtureProvider(
        entries=[
            _usage(
                turn_entry(tool_call("read", "c1", file_path="a.md")),
                input_tokens=90,
                output_tokens=10,
            )
        ]
    )

    log, outcome = await run_session_fixture(
        tmp_path,
        "s-c08-axes",
        provider,
        sandbox="workspace-write",
        approval="ask",
        team_budget=TeamBudget(max_tokens=10),
    )
    records = _records(log)
    types = [record.type for record in records]

    assert outcome.stop_reason == BUDGET
    assert "error/fence" not in types
    assert "error/context" not in types
    assert "error/abort" not in types
    turn_start = next(record for record in records if record.type == "turn/start")
    assert (turn_start.payload["sandbox"], turn_start.payload["approval"]) == (
        "workspace-write",
        "ask",
    )
    outcomes = [record.payload["outcome"] for record in records if record.type == "tool/result"]
    assert all(word.startswith("DENIED_") is False for word in outcomes)
    # 事件类型只可能是既有集合：熔断不新增事件类型。
    assert set(types) <= {
        "session/start",
        "turn/start",
        "user/message",
        "step/start",
        "context/assembled",
        "model/request",
        "model/response",
        "tool/call",
        "tool/result",
        "step/end",
        "turn/end",
        "session/end",
    }


def _delegation_registry() -> ToolRegistry:
    """父会话的工具表：文件工具、`bash` 与 `subagent`（与 seam ⑦ 的用例同形）。"""
    return ToolRegistry(
        [*file_tool_definitions(), *bash_tool_definitions(), *subagent_tool_definitions()]
    )


async def test_a_budget_cut_member_is_not_a_success_in_the_parent_result(tmp_path: Path) -> None:
    """成员的熔断在父结果里必须是失败：`outcome != OK`、`stop_reason` 是预算词、状态在旧词表内。"""
    (tmp_path / "a.md").write_text("内容\n", encoding="utf-8")
    entries = [
        tool_call_entry("subagent", "c1", task="读一遍"),
        _usage(
            turn_entry(tool_call("read", "c2", file_path="a.md")), input_tokens=90, output_tokens=10
        ),
        DONE,
    ]

    log, outcome = await run_fixture_session(
        tmp_path,
        "s-c08-parent",
        entries,
        registry=_delegation_registry(),
        prompt="父任务",
        team_budget=TeamBudget(max_tokens=50),
    )
    records = _records(log)
    result = next(record for record in records if record.type == "tool/result")
    # `meta` 的键在 `tool/result` 顶层展开（结构化回执，ADR-0074）。
    subagent_meta = result.payload["subagent"]

    assert result.payload["outcome"] != "OK"
    assert subagent_meta["stop_reason"] == BUDGET
    # 复用既有状态词表：新增枚举值会让第二套词表出现（design F2）。
    assert subagent_meta["status"] in {
        "ok",
        "invalid_args",
        "denied_by_approval",
        "denied_by_fence",
        "io_failed",
        "depth_exceeded",
        "activation_limit",
    }
    # 子会话自己的日志以预算词收尾；父轮拿到结果后照常跑下一步（父的读数不受牵连）。
    child = _records_path(tmp_path, subagent_meta["child_session_id"])
    assert _stop_reasons(child, "session/end") == [BUDGET]
    assert "error/abort" not in [record.type for record in records]
    assert [record.type for record in records].count("step/start") == 2
    assert outcome.stop_reason == "MODEL_COMPLETED"


def test_the_member_cap_is_still_eight_even_with_a_budget() -> None:
    """成员数是第四类上限：预算不抬它，第 9 个仍然 `ACTIVATION_LIMIT_REACHED`（C-06）。"""
    assert DefaultSubagentPolicy().max_active == MAX_MEMBERS == 8
    # 预算表里没有「成员数」这一键：写了就是未知键，部署改不了 8 这个默认。
    failure = build_team_budget({"budget": {"max_members": 16}})
    assert isinstance(failure, ConfigFailure)
    assert failure.code == "CONFIG_UNKNOWN_KEY"


def _budget_config(tmp_path: Path, **limits: int) -> Path:
    body = "\n".join(f"{name} = {value}" for name, value in limits.items())
    path = tmp_path / "mini.config.toml"
    path.write_text(f"[team.budget]\n{body}\n", encoding="utf-8")
    return path


async def _drain(handle: HostSession, timeout: float = 10.0) -> None:
    """等轮链自己走完：每轮收尾可能起下一轮，所以要循环等到非 running。"""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while handle.status == "running":
        task = handle.task
        if task is None:
            await asyncio.sleep(0.01)
            continue
        await asyncio.wait_for(asyncio.shield(task), timeout=deadline - loop.time())


async def test_the_host_ends_the_whole_run_with_the_budget_word(tmp_path: Path) -> None:
    """宿主里熔断是整次运行的收尾：`status` 变 `ended`、`session/end` 同词、不再开轮。"""
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "a.md").write_text("内容\n", encoding="utf-8")
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps(
            [
                _usage(
                    turn_entry(tool_call("read", "c1", file_path="a.md")),
                    input_tokens=90,
                    output_tokens=10,
                ),
                DONE,
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(tmp_path / "workspace"),
            provider="mock",
            fixture=str(fixture),
            session_dir=str(tmp_path / "sessions"),
            config=str(_budget_config(tmp_path, max_tokens=10)),
            approval="auto",
        ),
        allow_auto_approval=True,
    )
    handle = create_session(state, state.defaults, {})
    assert isinstance(handle, HostSession)

    assert isinstance(submit_message(handle, "任务"), MessageAccepted)
    await _drain(handle)

    records = _records(handle.log)
    assert handle.status == "ended"
    assert handle.view()["status"] == "ended"
    assert _stop_reasons(records, "session/end") == [BUDGET]
    assert [record.type for record in records].count("turn/start") == 1
    # 队列不续：会话已经结束，再投一条是 404 语义的结果。
    assert isinstance(submit_message(handle, "再来一句"), Failure)


def test_the_cli_maps_the_budget_word_to_its_own_exit_code() -> None:
    outcome = RunOutcome(session_id="s", stop_reason=BUDGET, steps=1)

    assert exit_code_for(outcome) == EXIT_TEAM_BUDGET_EXCEEDED == 6
    # 不复用围栏/上下文溢出的码：三条轴各走各的。
    assert exit_code_for(RunOutcome(session_id="s", stop_reason="FENCE_DENIED", steps=1)) == 3
    assert (
        exit_code_for(RunOutcome(session_id="s", stop_reason="CONTEXT_WINDOW_EXCEEDED", steps=1))
        == 4
    )


def _budget_blackbox_args(tmp_path: Path) -> list[str]:
    (tmp_path / "ws").mkdir(exist_ok=True)
    (tmp_path / "ws" / "a.md").write_text("内容\n", encoding="utf-8")
    fixture = tmp_path / "bb.json"
    fixture.write_text(
        json.dumps(
            [
                _usage(
                    turn_entry(tool_call("read", "c1", file_path="a.md")),
                    input_tokens=90,
                    output_tokens=10,
                ),
                DONE,
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return [
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        "--config",
        str(_budget_config(tmp_path, max_tokens=10)),
        "--session-dir",
        str(tmp_path / "sessions"),
        "--workspace",
        str(tmp_path / "ws"),
    ]


def test_a_real_run_process_exits_6_and_writes_the_word(tmp_path: Path) -> None:
    """seam ⑥：真实子进程里熔断 = 退出码 6 + `session/end` 同词（壳读的失败态就是这条事实）。"""
    args = _budget_blackbox_args(tmp_path)

    result = _cli("run", "-p", "任务", *args, cwd=tmp_path)

    assert result.returncode == EXIT_TEAM_BUDGET_EXCEEDED
    logs = list((tmp_path / "sessions").glob("*.jsonl"))
    assert len(logs) == 1
    records = read_events(logs[0])
    assert not isinstance(records, LogReadFailure)
    assert [
        record.payload["stop_reason"] for record in records if record.type == "session/end"
    ] == [BUDGET]


def test_a_real_chat_process_ends_the_session_on_the_budget_word(tmp_path: Path) -> None:
    """chat 里熔断也不回提示符：会话以同词收尾，进程以 6 退出。"""
    args = _budget_blackbox_args(tmp_path)

    result = _cli("chat", *args, cwd=tmp_path, stdin_text="任务\n")

    assert result.returncode == EXIT_TEAM_BUDGET_EXCEEDED
    logs = list((tmp_path / "sessions").glob("*.jsonl"))
    assert len(logs) == 1
    records = read_events(logs[0])
    assert not isinstance(records, LogReadFailure)
    assert [
        record.payload["stop_reason"] for record in records if record.type == "session/end"
    ] == [BUDGET]


def test_the_team_preset_switch_is_a_bool_and_defaults_off() -> None:
    """`[team] enabled`（C-07 / D2）：Team 面是 opt-in，缺省关；非布尔是配置失败。"""
    assert build_team_enabled(None) is False
    assert build_team_enabled({}) is False
    assert build_team_enabled({"enabled": True}) is True
    # 与预算互不影响：只配预算不打开 Team 面，只打开 Team 面也不产生预算。
    assert build_team_enabled({"budget": {"max_steps": 8}}) is False
    assert build_team_budget({"enabled": True}).enabled is False

    for bad in (1, "true", None):
        failure = build_team_enabled({"enabled": bad})
        assert isinstance(failure, ConfigFailure), bad
        assert failure.code == "CONFIG_INVALID_VALUE"
