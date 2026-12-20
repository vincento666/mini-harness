"""seam ①/⑦：团队预算与熔断（C-08）。

判据只钉外部可观察值：`step/end` / `turn/end` / `session/end` 的 `stop_reason`、
父会话那条 `tool/result`、日志里的事件类型与既有 `sandbox` / `approval` 事实。
"""

from __future__ import annotations

from argparse import Namespace
from pathlib import Path

from mini_harness.config.assembly import build_team_budget
from mini_harness.config.layering import layer_settings
from mini_harness.config.load import ConfigFailure, validate_config
from mini_harness.goals import GoalSnapshot
from mini_harness.loop import STOP_REASONS
from mini_harness.loop.goal_driver import NO_CONTINUE_REASONS, next_round
from mini_harness.loop.settings import SessionSettings, TeamBudget

OBJECTIVE = "把这次运行跑完"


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


def test_the_budget_defaults_are_closed_in_the_layer_stack() -> None:
    """三层塌陷后，「没配」与「配成全 0」同义；`team` 与 `goal` 一样只有配置文件一个来源。"""
    assert layer_settings(Namespace(), {}, {}).team is None
    assert layer_settings(Namespace(), {"team": {"budget": {"max_steps": 3}}}, {}).team == {
        "budget": {"max_steps": 3}
    }


def test_team_budget_zero_means_unlimited_per_dimension() -> None:
    assert TeamBudget().enabled is False
    assert TeamBudget(max_tokens=0, max_wall_seconds=0, max_steps=7).enabled is True
