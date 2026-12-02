"""harness 准则求值：只从 JSONL 规则判定，不读模型自报。"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

KNOWN_KEYS = frozenset(
    {"event", "min", "where", "contains", "max_concurrency_at_least", "replay_exit"}
)


def load_records(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def load_criteria(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path}: 必须是 JSON 对象")
    criteria = payload.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise ValueError(f"{path}: criteria 必须是非空数组")
    seen: set[str] = set()
    for item in criteria:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ValueError(f"{path}: 每条准则都必须有字符串 id")
        if not isinstance(item.get("assert"), dict):
            raise ValueError(f"{path}: 准则 {item['id']} 的 assert 必须是对象")
        if item["id"] in seen:
            raise ValueError(f"{path}: 准则 id 重复：{item['id']}")
        seen.add(item["id"])
    return criteria


def _ts_ms(value: object) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000
    except ValueError:
        return None


def max_concurrency(records: list[dict[str, Any]]) -> int:
    """由 `tool/call` → `tool/result` 的时间戳算最大并发。"""
    open_calls: dict[str, float] = {}
    intervals: list[tuple[float, float]] = []
    for record in records:
        event_type = record.get("type")
        payload = record.get("payload")
        if not isinstance(payload, dict):
            continue
        call_id = payload.get("tool_call_id")
        ts = _ts_ms(record.get("ts"))
        if event_type == "tool/call" and ts is not None and isinstance(call_id, str):
            open_calls[call_id] = ts
        elif event_type == "tool/result" and ts is not None and isinstance(call_id, str):
            started = open_calls.pop(call_id, None)
            if started is not None:
                intervals.append((started, ts))
    points: list[tuple[float, int]] = []
    for started, ended in intervals:
        points.append((started, 1))
        points.append((ended, -1))
    active = peak = 0
    for _, delta in sorted(points, key=lambda point: (point[0], point[1])):
        active += delta
        peak = max(peak, active)
    return peak


def _record_text(record: dict[str, Any]) -> str:
    return json.dumps(record, ensure_ascii=False)


def _matches(record: dict[str, Any], assertion: dict[str, Any]) -> bool:
    event = assertion.get("event")
    if event is not None and record.get("type") != event:
        return False
    where = assertion.get("where")
    if where is not None:
        payload = record.get("payload")
        if not isinstance(where, dict) or not isinstance(payload, dict):
            return False
        if any(payload.get(key) != value for key, value in where.items()):
            return False
    contains = assertion.get("contains")
    if contains is None:
        return True
    return isinstance(contains, str) and contains in _record_text(record)


def criterion_failed(
    assertion: dict[str, Any], records: list[dict[str, Any]], replay_exit: int
) -> bool:
    if set(assertion) - KNOWN_KEYS:
        return True
    counts = any(key in assertion for key in ("event", "where", "contains"))
    if counts:
        minimum = assertion.get("min", 1)
        if not isinstance(minimum, int) or isinstance(minimum, bool):
            return True
        if sum(1 for record in records if _matches(record, assertion)) < minimum:
            return True
    elif "min" in assertion:
        return True
    if "max_concurrency_at_least" in assertion:
        value = assertion["max_concurrency_at_least"]
        if not isinstance(value, int) or isinstance(value, bool):
            return True
        if max_concurrency(records) < value:
            return True
    if "replay_exit" in assertion:
        value = assertion["replay_exit"]
        if not isinstance(value, int) or isinstance(value, bool):
            return True
        if replay_exit != value:
            return True
    return False


def evaluate(
    criteria: list[dict[str, Any]], records: list[dict[str, Any]], replay_exit: int
) -> list[str]:
    """返回未通过准则的 id 列表。"""
    return [
        item["id"]
        for item in criteria
        if criterion_failed(item.get("assert") or {}, records, replay_exit)
    ]


def verdict_payload(
    criteria: list[dict[str, Any]],
    records: list[dict[str, Any]],
    replay_exit: int,
    task_ok: bool,
) -> dict[str, Any]:
    failed = evaluate(criteria, records, replay_exit)
    return {
        "task_verdict": "pass" if task_ok else "fail",
        "harness_verdict": "fail" if failed else "pass",
        "criteria": {
            "pass": len(criteria) - len(failed),
            "total": len(criteria),
            "failed": failed,
        },
    }
