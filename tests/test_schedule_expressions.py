"""seam ①（内核纯函数）：cron / 间隔表达式与 DST 下次运行。

判据钉「值」：字段展开、UTC 时刻、跳过与不重跑的具体日期。
"""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from mini_harness.schedule.expressions import (
    CronSpec,
    IntervalSpec,
    ScheduleError,
    next_run,
    parse_schedule,
    parse_timezone,
)

UTC = UTC


@pytest.fixture(scope="module")
def new_york() -> ZoneInfo:
    return ZoneInfo("America/New_York")


@pytest.fixture(scope="module")
def shanghai() -> ZoneInfo:
    return ZoneInfo("Asia/Shanghai")


def at(text: str) -> datetime:
    return datetime.fromisoformat(text)


def cron(expression: str) -> CronSpec:
    parsed = parse_schedule("cron", expression)
    assert isinstance(parsed, CronSpec)
    return parsed


class TestParseCron:
    def test_star_step_expands(self) -> None:
        spec = cron("*/15 * * * *")
        assert spec.minutes == (0, 15, 30, 45)
        assert spec.hours == tuple(range(24))
        assert spec.day_restricted is False
        assert spec.weekday_restricted is False

    def test_lists_and_ranges(self) -> None:
        spec = cron("0 9-11,18 * * 1-5")
        assert spec.hours == (9, 10, 11, 18)
        assert spec.weekdays == (1, 2, 3, 4, 5)

    def test_sunday_seven_folds_to_zero(self) -> None:
        assert cron("0 0 * * 7").weekdays == (0,)
        assert cron("0 0 * * 0,7").weekdays == (0,)

    def test_restricted_flags_follow_star(self) -> None:
        spec = cron("0 0 */2 * *")
        assert spec.day_restricted is True
        assert spec.days == tuple(range(1, 32, 2))

    @pytest.mark.parametrize(
        "expression",
        ["0 9 * *", "* * * * * *", "60 * * * *", "@daily", "0 9 * * ", "0 9 * * mon"],
    )
    def test_bad_shape_is_error(self, expression: str) -> None:
        with pytest.raises(ScheduleError):
            parse_schedule("cron", expression)

    def test_field_edge_cases(self) -> None:
        assert cron("5/15 * * * *").minutes == (5, 20, 35, 50)
        with pytest.raises(ScheduleError):
            parse_schedule("cron", "1,,2 * * * *")
        with pytest.raises(ScheduleError):
            parse_schedule("cron", "0 0 1-a * *")

    def test_bad_step_and_range(self) -> None:
        with pytest.raises(ScheduleError):
            parse_schedule("cron", "*/0 * * * *")
        with pytest.raises(ScheduleError):
            parse_schedule("cron", "10-5 * * * *")


class TestParseInterval:
    @pytest.mark.parametrize(
        ("expression", "seconds"),
        [("90s", 90), ("15m", 900), ("2h", 7200), ("1d", 86400)],
    )
    def test_units(self, expression: str, seconds: int) -> None:
        parsed = parse_schedule("interval", expression)
        assert parsed == IntervalSpec(seconds=seconds)

    @pytest.mark.parametrize("expression", ["0m", "1w", "m", "15 m", "-5m", ""])
    def test_bad_interval_is_error(self, expression: str) -> None:
        with pytest.raises(ScheduleError):
            parse_schedule("interval", expression)

    def test_unknown_kind(self) -> None:
        with pytest.raises(ScheduleError):
            parse_schedule("heartbeat", "5m")


class TestNextRun:
    def test_cron_in_utc(self) -> None:
        spec = cron("0 9 * * *")
        assert next_run(spec, at("2026-12-18T08:00:00+00:00"), UTC) == at(
            "2026-12-18T09:00:00+00:00"
        )
        assert next_run(spec, at("2026-12-18T09:00:00+00:00"), UTC) == at(
            "2026-12-19T09:00:00+00:00"
        )

    def test_cron_uses_task_timezone(self, shanghai: ZoneInfo) -> None:
        spec = cron("0 9 * * *")
        # 上海 08:30 的下一次是 09:00（= 01:00Z），不是 UTC 的 09:00。
        assert next_run(spec, at("2026-12-18T00:30:00+00:00"), shanghai) == at(
            "2026-12-18T01:00:00+00:00"
        )

    def test_interval_is_absolute_across_dst(self, new_york: ZoneInfo) -> None:
        spec = parse_schedule("interval", "1h")
        # 美东 11 月 1 日 00:30 EDT → 01:30 EDT（回拨之前），绝对一小时。
        assert next_run(spec, at("2026-11-01T04:30:00+00:00"), new_york) == at(
            "2026-11-01T05:30:00+00:00"
        )

    def test_spring_forward_gap_is_skipped(self, new_york: ZoneInfo) -> None:
        spec = cron("30 2 * * *")
        # 2026-03-08 美东 02:30 不存在：下一次是 03-09 02:30 EDT（06:30Z）。
        assert next_run(spec, at("2026-03-08T05:00:00+00:00"), new_york) == at(
            "2026-03-09T06:30:00+00:00"
        )

    def test_fall_back_runs_once(self, new_york: ZoneInfo) -> None:
        spec = cron("30 1 * * *")
        first = next_run(spec, at("2026-11-01T04:00:00+00:00"), new_york)
        assert first == at("2026-11-01T05:30:00+00:00")  # 01:30 EDT
        second = next_run(spec, first, new_york)
        assert second == at("2026-11-02T06:30:00+00:00")  # 次日 01:30 EST，不重跑

    def test_day_and_weekday_are_or(self) -> None:
        spec = cron("0 0 13 * 5")
        # 2026-12-04 是周五：既不是 13 号也命中周五 → 触发。
        assert next_run(spec, at("2026-12-01T00:00:00+00:00"), UTC) == at(
            "2026-12-04T00:00:00+00:00"
        )

    def test_day_only_when_weekday_is_star(self) -> None:
        spec = cron("0 0 13 * *")
        assert next_run(spec, at("2026-12-01T00:00:00+00:00"), UTC) == at(
            "2026-12-13T00:00:00+00:00"
        )

    def test_never_matching_expression_is_error(self) -> None:
        with pytest.raises(ScheduleError):
            next_run(cron("0 0 30 2 *"), at("2026-01-01T00:00:00+00:00"), UTC)

    def test_naive_after_is_rejected(self) -> None:
        with pytest.raises(ScheduleError):
            next_run(cron("0 9 * * *"), datetime(2026, 12, 18, 8, 0), UTC)

    def test_bad_timezone(self) -> None:
        with pytest.raises(ScheduleError):
            parse_timezone("Mars/Olympus")
