"""从会话 JSONL 派生每步决策摘要（只读，不改源日志）。"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
CANCELLED_OUTCOMES = frozenset({"TOOL_TIMEOUT", "TOOL_CANCELLED", "ABORTED_BEFORE_DISPATCH"})
ERROR_EVENT_TYPES = frozenset(
    {"error/fence", "error/model", "error/context", "error/abort", "error/internal"}
)


def _payload(record: object) -> dict[str, Any]:
    if not isinstance(record, dict):
        return {}
    payload = record.get("payload")
    return payload if isinstance(payload, dict) else {}


def _record_type(record: object) -> str | None:
    if not isinstance(record, dict):
        return None
    value = record.get("type")
    return value if isinstance(value, str) else None


def _record_ts(record: object) -> str | None:
    if not isinstance(record, dict):
        return None
    value = record.get("ts")
    return value if isinstance(value, str) else None


def _hash_json(value: object) -> str:
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str
    )
    return "sha256:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _hash_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


def _int(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _usage(value: object) -> dict[str, int]:
    raw = value if isinstance(value, dict) else {}
    return {
        key: _int(raw.get(key))
        for key in ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens")
    }


def _empty_step(step_id: str, index: int) -> dict[str, Any]:
    return {
        "step_id": step_id,
        "index": index,
        "start_ts": None,
        "end_ts": None,
        "duration_ms": None,
        "stop_reason": None,
        "complete": False,
        "model": {"responses": [], "usage_total": _usage(None)},
        "tools": [],
        "compactions": [],
        "errors": [],
        "tool_call_count": 0,
        "tool_result_count": 0,
        "compacted": False,
        "fenced": False,
        "aborted": False,
        "provider_error": False,
    }


def _find_tool(step: dict[str, Any], tool_call_id: str) -> dict[str, Any] | None:
    tools = step["tools"]
    if not isinstance(tools, list):
        return None
    for tool in tools:
        if isinstance(tool, dict) and tool.get("tool_call_id") == tool_call_id:
            return tool
    return None


def _ensure_tool(step: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any] | None:
    tool_call_id = payload.get("tool_call_id")
    if not isinstance(tool_call_id, str):
        return None
    existing = _find_tool(step, tool_call_id)
    if existing is not None:
        return existing
    tool = {
        "tool_call_id": tool_call_id,
        "name": payload.get("name") if isinstance(payload.get("name"), str) else None,
        "arguments_hash": _hash_json(payload.get("arguments")) if "arguments" in payload else None,
        "outcome": None,
        "result_hash": None,
        "approval": None,
        "fence_code": None,
        "cancelled": False,
    }
    tools = step["tools"]
    if isinstance(tools, list):
        tools.append(tool)
    return tool


def _duration_ms(start: object, end: object) -> float | None:
    if not isinstance(start, str) or not isinstance(end, str):
        return None
    try:
        started = datetime.fromisoformat(start.replace("Z", "+00:00"))
        ended = datetime.fromisoformat(end.replace("Z", "+00:00"))
    except ValueError:
        return None
    return round((ended - started).total_seconds() * 1000, 3)


def _session_meta(records: Sequence[object], source: str) -> dict[str, Any]:
    session_id: str | None = None
    entry: str | None = None
    max_steps: int | None = None
    window: int | None = None
    for record in records:
        if _record_type(record) != "session/start":
            continue
        if isinstance(record, dict) and isinstance(record.get("session_id"), str):
            session_id = record["session_id"]
        payload = _payload(record)
        if isinstance(payload.get("entry"), str):
            entry = payload["entry"]
        if isinstance(payload.get("max_steps"), int) and not isinstance(
            payload.get("max_steps"), bool
        ):
            max_steps = payload["max_steps"]
        if isinstance(payload.get("window"), int) and not isinstance(payload.get("window"), bool):
            window = payload["window"]
        break
    return {
        "session_id": session_id,
        "source": source,
        "entry": entry,
        "max_steps": max_steps,
        "window": window,
    }


def derive_steps(
    records: Sequence[object],
    *,
    source: str,
    source_sha256: str,
) -> dict[str, Any]:
    """按 `step_id` 聚合一条会话日志；缺失字段留 null，不抛异常。"""
    steps: dict[str, dict[str, Any]] = {}
    for record in records:
        event_type = _record_type(record)
        payload = _payload(record)
        step_id = payload.get("step_id")
        if not isinstance(step_id, str):
            continue
        step = steps.get(step_id)
        if step is None:
            step = _empty_step(step_id, len(steps))
            steps[step_id] = step
        stamp = _record_ts(record)

        if event_type == "step/start":
            step["start_ts"] = stamp
        elif event_type == "step/end":
            step["end_ts"] = stamp
            step["stop_reason"] = payload.get("stop_reason")
            step["complete"] = True
            step["duration_ms"] = _duration_ms(step["start_ts"], step["end_ts"])
        elif event_type == "model/response":
            content = payload.get("content")
            content_hash = _hash_text(content)
            if content_hash is None:
                content_hash = _hash_json(
                    payload.get("blocks")
                    if payload.get("blocks") is not None
                    else payload.get("tool_calls", [])
                )
            tool_calls = payload.get("tool_calls")
            step["model"]["responses"].append(
                {
                    "purpose": payload.get("purpose"),
                    "finish_reason": payload.get("finish_reason"),
                    "streamed": payload.get("streamed"),
                    "first_token_ms": payload.get("first_token_ms"),
                    "tool_call_count": len(tool_calls) if isinstance(tool_calls, list) else 0,
                    "content_hash": content_hash,
                    "usage": _usage(payload.get("usage")),
                }
            )
            total = step["model"]["usage_total"]
            usage = _usage(payload.get("usage"))
            for key, value in usage.items():
                total[key] += value
        elif event_type == "tool/call":
            _ensure_tool(step, payload)
            step["tool_call_count"] += 1
        elif event_type == "tool/result":
            tool = _ensure_tool(step, payload)
            if tool is not None:
                tool["outcome"] = payload.get("outcome")
                tool["result_hash"] = _hash_text(payload.get("content")) or _hash_json(
                    payload.get("meta")
                )
            step["tool_result_count"] += 1
        elif event_type == "tool/cancelled":
            tool = _ensure_tool(step, payload)
            if tool is not None:
                tool["cancelled"] = True
                tool["outcome"] = payload.get("outcome") or payload.get("code")
        elif event_type == "approval/response":
            tool = _ensure_tool(step, payload)
            if tool is not None:
                tool["approval"] = payload.get("decision")
        elif event_type in ERROR_EVENT_TYPES:
            step["errors"].append(
                {
                    "type": event_type,
                    "code": payload.get("code"),
                    "detail": payload.get("detail"),
                }
            )
            if event_type == "error/fence":
                step["fenced"] = True
                tool = _ensure_tool(step, payload)
                if tool is not None:
                    tool["fence_code"] = payload.get("code")
            elif event_type == "error/model":
                step["provider_error"] = True
            elif event_type == "error/abort":
                step["aborted"] = True
        elif event_type == "compaction/summary":
            before = _int(payload.get("tokens_before"))
            after = _int(payload.get("tokens_after"))
            step["compactions"].append(
                {
                    "tokens_before": before,
                    "tokens_after": after,
                    "tokens_saved": max(0, before - after),
                    "shadowed_range": payload.get("shadowed_range"),
                    "summary_hash": _hash_text(payload.get("summary")),
                }
            )
            step["compacted"] = True

    meta = _session_meta(records, source)
    return {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "source_sha256": source_sha256,
        **meta,
        "step_count": len(steps),
        "steps": list(steps.values()),
    }


def source_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_records(path: Path) -> list[object]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def write_steps(out_dir: Path, session_log: Path | None) -> Path | None:
    """把派生摘要写到 `<out_dir>/steps.json`；没有日志就不写。"""
    if session_log is None:
        return None
    digest = source_sha256(session_log)
    payload = derive_steps(
        read_records(session_log),
        source=session_log.name,
        source_sha256=digest,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = out_dir / "steps.json"
    destination.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return destination
