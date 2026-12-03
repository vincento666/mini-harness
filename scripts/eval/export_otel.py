"""把会话 JSONL 只读导出成 OTel GenAI 形状的 span JSON（Development 状态）。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

SCHEMA = "mini.eval.otel.v1"
DEVELOPMENT = "development"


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


def _session_id(records: Sequence[object]) -> str:
    for record in records:
        if isinstance(record, dict) and isinstance(record.get("session_id"), str):
            return record["session_id"]
    return "unknown"


def _trace_id(session_id: str) -> str:
    return hashlib.sha256(f"{session_id}:trace".encode()).hexdigest()[:32]


def _span_id(session_id: str, kind: str, key: str) -> str:
    digest = hashlib.sha256(f"{session_id}:{kind}:{key}".encode()).hexdigest()
    return digest[:16]


def _nano(ts: object) -> int | None:
    if not isinstance(ts, str):
        return None
    try:
        return int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() * 1_000_000_000)
    except ValueError:
        return None


def _int(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def build_spans(records: Sequence[object]) -> dict[str, Any]:
    """每个 `tool/call` 都有一个 `execute_tool` span，id 一一对应。"""
    session_id = _session_id(records)
    trace_id = _trace_id(session_id)
    root_id = _span_id(session_id, "invoke_agent", session_id)
    stamps = [stamp for stamp in (_nano(_record_ts(record)) for record in records) if stamp]
    root_start = min(stamps) if stamps else 0
    root_end = max(stamps) if stamps else 0

    spans: list[dict[str, Any]] = [
        {
            "trace_id": trace_id,
            "span_id": root_id,
            "parent_span_id": None,
            "name": "invoke_agent",
            "kind": "INTERNAL",
            "start_time_unix_nano": root_start,
            "end_time_unix_nano": root_end,
            "attributes": {
                "gen_ai.operation.name": "invoke_agent",
                "gen_ai.agent.name": "mini-harness",
            },
        }
    ]
    step_parent: dict[str, str] = {}
    tool_spans: dict[str, dict[str, Any]] = {}

    for record in records:
        event_type = _record_type(record)
        payload = _payload(record)
        if event_type == "model/response":
            step_id = payload.get("step_id")
            if not isinstance(step_id, str):
                continue
            key = f"{step_id}:{len(step_parent)}"
            span_id = _span_id(session_id, "chat", key)
            step_parent[step_id] = span_id
            usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else {}
            spans.append(
                {
                    "trace_id": trace_id,
                    "span_id": span_id,
                    "parent_span_id": root_id,
                    "name": "chat",
                    "kind": "CLIENT",
                    "start_time_unix_nano": _nano(_record_ts(record)) or root_start,
                    "end_time_unix_nano": _nano(_record_ts(record)) or root_start,
                    "attributes": {
                        "gen_ai.operation.name": "chat",
                        "gen_ai.response.finish_reasons": [payload.get("finish_reason")],
                        "gen_ai.usage.input_tokens": _int(usage.get("input_tokens")),
                        "gen_ai.usage.output_tokens": _int(usage.get("output_tokens")),
                    },
                }
            )
        elif event_type == "tool/call":
            call_id = payload.get("tool_call_id")
            if not isinstance(call_id, str):
                continue
            step_id = payload.get("step_id")
            span_id = _span_id(session_id, "execute_tool", call_id)
            span = {
                "trace_id": trace_id,
                "span_id": span_id,
                "parent_span_id": step_parent.get(step_id, root_id)
                if isinstance(step_id, str)
                else root_id,
                "name": f"execute_tool {payload.get('name') or ''}".strip(),
                "kind": "INTERNAL",
                "start_time_unix_nano": _nano(_record_ts(record)) or root_start,
                "end_time_unix_nano": _nano(_record_ts(record)) or root_start,
                "attributes": {
                    "gen_ai.operation.name": "execute_tool",
                    "gen_ai.tool.call.id": call_id,
                    "gen_ai.tool.name": payload.get("name"),
                },
            }
            tool_spans[call_id] = span
            spans.append(span)
        elif event_type in {"tool/result", "tool/cancelled"}:
            call_id = payload.get("tool_call_id")
            if not isinstance(call_id, str) or call_id not in tool_spans:
                continue
            tool_spans[call_id]["end_time_unix_nano"] = (
                _nano(_record_ts(record)) or tool_spans[call_id]["end_time_unix_nano"]
            )
            if event_type == "tool/result":
                tool_spans[call_id]["attributes"]["gen_ai.tool.outcome"] = payload.get("outcome")
            else:
                tool_spans[call_id]["attributes"]["gen_ai.tool.cancelled"] = True

    return {
        "schema": SCHEMA,
        "resource": {
            "service.name": "mini-harness-eval",
            "deployment.environment": DEVELOPMENT,
        },
        "spans": spans,
    }


def export(session_log: Path, out: Path | None = None) -> dict[str, Any]:
    records = [
        json.loads(line)
        for line in session_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    payload = build_spans(records)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if out is None:
        sys.stdout.write(text)
    else:
        out.write_text(text, encoding="utf-8")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export a session JSONL to OTel GenAI spans")
    parser.add_argument("--session-log", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=None, help="write JSON here; default stdout")
    args = parser.parse_args(argv)
    if not args.session_log.is_file():
        print(f"session log not found: {args.session_log}", file=sys.stderr)
        return 2
    export(args.session_log, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
