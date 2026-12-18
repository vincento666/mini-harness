"""定时任务的两种表达式：5 字段 cron 与固定间隔。

两件事分开：`parse_schedule` 只校验形状（纯函数，不碰时钟），`next_run` 只按给定时钟
算下一次（时区与 DST 在这里收敛）。cron 的时区语义是**本地墙钟**：字段匹配的是任务时区里
的日历与钟点；固定间隔的语义是**绝对时长**，与 DST 无关。

DST 的两条规则（`docs/adr/0071-schedule-expressions-are-wall-clock.md`）：
- 春季跳过的钟点不存在：`30 2 * * *` 在跳变当天不跑，下一次是次日 02:30。
- 秋季回拨的钟点出现两次：只在第一次出现时跑；第二次的同一墙钟不再触发。

`next_run` 一律返回 UTC 的 aware datetime：存储与比较只认 UTC，渲染交给调用方。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# cron 的五个字段与各自取值域（dow 额外接受 7 当周日）。
_FIELD_BOUNDS: tuple[tuple[str, int, int], ...] = (
    ("minute", 0, 59),
    ("hour", 0, 23),
    ("day", 1, 31),
    ("month", 1, 12),
    ("weekday", 0, 7),
)
_INTERVAL = re.compile(r"^(\d+)([smhd])$")
_INTERVAL_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
# 搜索上限：4 年。闰日与某些组合（如 2 月 30 日）永远不匹配，不能无限找。
_MAX_SEARCH_DAYS = 1462


class ScheduleError(ValueError):
    """表达式或时区不合法：只描述为什么，调用方映射成 HTTP 400 或启动期失败。"""


@dataclass(frozen=True)
class CronSpec:
    """5 字段 cron 的展开结果；字段都已排序去重，语义在 `next_run` 里。"""

    minutes: tuple[int, ...]
    hours: tuple[int, ...]
    days: tuple[int, ...]
    months: tuple[int, ...]
    weekdays: tuple[int, ...]
    day_restricted: bool
    weekday_restricted: bool


@dataclass(frozen=True)
class IntervalSpec:
    """固定间隔：以秒为单位的绝对时长。"""

    seconds: int


ScheduleSpec = CronSpec | IntervalSpec

KINDS: tuple[str, ...] = ("cron", "interval")


def parse_timezone(name: str) -> ZoneInfo:
    """IANA 时区名；`UTC` 与 `Asia/Shanghai` 同一条路，没有别的别名。"""
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ScheduleError(f"不认识的时区：{name}") from error


def parse_schedule(kind: str, expression: str) -> ScheduleSpec:
    """按 `kind` 解析表达式；形状不对一律 `ScheduleError`。"""
    if kind == "interval":
        return _parse_interval(expression)
    if kind == "cron":
        return _parse_cron(expression)
    raise ScheduleError(f"不认识的表达式类型：{kind}")


def _parse_interval(expression: str) -> IntervalSpec:
    matched = _INTERVAL.match(expression.strip())
    if matched is None:
        raise ScheduleError(f"间隔表达式要写成 30s / 15m / 2h / 1d，收到：{expression}")
    seconds = int(matched.group(1)) * _INTERVAL_SECONDS[matched.group(2)]
    if seconds <= 0:
        raise ScheduleError(f"间隔必须大于零：{expression}")
    return IntervalSpec(seconds=seconds)


def _parse_cron(expression: str) -> CronSpec:
    fields = expression.split()
    if len(fields) != 5:
        raise ScheduleError(
            f"cron 要五个字段（分 时 日 月 周），收到 {len(fields)} 个：{expression}"
        )
    values = [
        _parse_field(text, low, high)
        for text, (_, low, high) in zip(fields, _FIELD_BOUNDS, strict=True)
    ]
    minutes, hours, days, months, weekdays = values
    if 7 in weekdays:
        weekdays = tuple(sorted({0 if item == 7 else item for item in weekdays}))
    return CronSpec(
        minutes=minutes,
        hours=hours,
        days=days,
        months=months,
        weekdays=weekdays,
        day_restricted=fields[2] != "*",
        weekday_restricted=fields[4] != "*",
    )


def _parse_field(text: str, low: int, high: int) -> tuple[int, ...]:
    """一个字段：`*`、`n`、`a-b`、`*/n`、`a-b/n` 与逗号列表；不支持名字与 `?`。"""
    picked: set[int] = set()
    for part in text.split(","):
        if part == "":
            raise ScheduleError(f"字段里有空项：{text}")
        base, _, step_text = part.partition("/")
        step = 1
        if step_text:
            if not step_text.isdigit() or int(step_text) <= 0:
                raise ScheduleError(f"步长必须是正整数：{part}")
            step = int(step_text)
        if base == "*":
            start, end = low, high
        elif "-" in base:
            start_text, _, end_text = base.partition("-")
            if not start_text.isdigit() or not end_text.isdigit():
                raise ScheduleError(f"区间两端必须是数字：{part}")
            start, end = int(start_text), int(end_text)
            if start > end:
                raise ScheduleError(f"区间起点大于终点：{part}")
        elif base.isdigit():
            start = end = int(base)
            if step_text:
                end = high
        else:
            raise ScheduleError(f"字段取值不合法：{part}")
        if start < low or end > high:
            raise ScheduleError(f"字段超出范围 {low}-{high}：{part}")
        picked.update(range(start, end + 1, step))
    return tuple(sorted(picked))


def next_run(spec: ScheduleSpec, after: datetime, zone: tzinfo) -> datetime:
    """`after` 之后的下一次触发时刻（UTC aware）。

    固定间隔按绝对时长推进，与 DST 无关；cron 在 `zone` 的墙钟里找下一个匹配时刻。
    """
    if after.tzinfo is None:
        raise ScheduleError("after 必须是带时区的时刻")
    if isinstance(spec, IntervalSpec):
        return after.astimezone(UTC) + timedelta(seconds=spec.seconds)
    local = after.astimezone(zone)
    start_date = local.date()
    for offset in range(_MAX_SEARCH_DAYS):
        day = start_date + timedelta(days=offset)
        if not _day_matches(spec, day):
            continue
        for hour in spec.hours:
            for minute in spec.minutes:
                naive = datetime(day.year, day.month, day.day, hour, minute)
                candidate = _localize(naive, zone)
                if candidate is not None and candidate > after:
                    return candidate
    raise ScheduleError("未来四年内没有匹配的时刻：表达式永远不会触发")


def _localize(naive: datetime, zone: tzinfo) -> datetime | None:
    """墙钟 → UTC；春季跳变里不存在的墙钟返回 `None`（跳过，不顺延）。"""
    aware = naive.replace(tzinfo=zone, fold=0)
    if aware.astimezone(UTC).astimezone(zone).replace(tzinfo=None) != naive:
        return None
    return aware.astimezone(UTC)


def _day_matches(spec: CronSpec, day: date) -> bool:
    """月、日、周三个字段：日与周都限定时是「或」，否则各自都要匹配（标准 cron）。"""
    if day.month not in spec.months:
        return False
    day_ok = day.day in spec.days
    weekday_ok = (day.weekday() + 1) % 7 in spec.weekdays
    if spec.day_restricted and spec.weekday_restricted:
        return day_ok or weekday_ok
    return day_ok and weekday_ok
