from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

OTEL = Path(__file__).resolve().parents[1] / "export_otel.py"


def load_otel():
    spec = importlib.util.spec_from_file_location("eval_export_otel", OTEL)
    module = importlib.util.module_from_spec(spec)
    assert spec.name is not None
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def record(event_type: str, payload: dict[str, object], *, seq: int) -> dict[str, object]:
    return {
        "schema_version": 2,
        "type": event_type,
        "session_id": "s1",
        "seq": seq,
        "ts": f"2026-01-01T00:00:{seq:02d}Z",
        "payload": payload,
    }


def session() -> dict[str, object]:
    return record("session/start", {"entry": "run", "max_steps": 6}, seq=0)


def test_each_tool_call_has_one_execute_tool_span() -> None:
    records = [
        session(),
        record("step/start", {"step_id": "s1"}, seq=1),
        record(
            "model/response",
            {"step_id": "s1", "finish_reason": "tool_calls", "tool_calls": [{"id": "c1"}]},
            seq=2,
        ),
        record("tool/call", {"step_id": "s1", "tool_call_id": "c1", "name": "read"}, seq=3),
        record(
            "tool/result",
            {"step_id": "s1", "tool_call_id": "c1", "outcome": "OK"},
            seq=4,
        ),
        record("step/start", {"step_id": "s2"}, seq=5),
        record(
            "model/response",
            {"step_id": "s2", "finish_reason": "tool_calls", "tool_calls": [{"id": "c2"}]},
            seq=6,
        ),
        record("tool/call", {"step_id": "s2", "tool_call_id": "c2", "name": "write"}, seq=7),
        record(
            "tool/result",
            {"step_id": "s2", "tool_call_id": "c2", "outcome": "OK"},
            seq=8,
        ),
    ]

    payload = load_otel().build_spans(records)
    spans = payload["spans"]

    operations = [span["attributes"]["gen_ai.operation.name"] for span in spans]
    assert operations.count("invoke_agent") == 1
    assert operations.count("chat") == 2
    assert operations.count("execute_tool") == 2
    ids = [
        span["attributes"]["gen_ai.tool.call.id"]
        for span in spans
        if span["attributes"]["gen_ai.operation.name"] == "execute_tool"
    ]
    assert ids == ["c1", "c2"]
    chat_ids = {span["span_id"] for span in spans if span["name"] == "chat"}
    for span in spans:
        if span["attributes"]["gen_ai.operation.name"] == "execute_tool":
            assert span["parent_span_id"] in chat_ids
    assert payload["resource"]["deployment.environment"] == "development"


def test_missing_result_still_exports_span() -> None:
    records = [
        session(),
        record("step/start", {"step_id": "s1"}, seq=1),
        record("tool/call", {"step_id": "s1", "tool_call_id": "c9", "name": "bash"}, seq=2),
    ]

    spans = load_otel().build_spans(records)["spans"]
    tool = next(span for span in spans if span["attributes"].get("gen_ai.tool.call.id") == "c9")

    assert tool["end_time_unix_nano"] == tool["start_time_unix_nano"]


def test_export_is_deterministic_and_read_only(tmp_path: Path) -> None:
    source = tmp_path / "s1.jsonl"
    records = [
        session(),
        record("step/start", {"step_id": "s1"}, seq=1),
        record("tool/call", {"step_id": "s1", "tool_call_id": "c1", "name": "read"}, seq=2),
        record("tool/result", {"step_id": "s1", "tool_call_id": "c1", "outcome": "OK"}, seq=3),
    ]
    source.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in records) + "\n",
        encoding="utf-8",
    )
    before = source.read_bytes()
    module = load_otel()

    out = tmp_path / "spans.json"
    first = module.export(source, out)
    second = module.export(source, tmp_path / "spans2.json")

    assert source.read_bytes() == before
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    assert json.loads(out.read_text(encoding="utf-8"))["schema"] == "mini.eval.otel.v1"
