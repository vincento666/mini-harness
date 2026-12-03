from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

STEPS = Path(__file__).resolve().parents[1] / "steps.py"


def load_steps():
    spec = importlib.util.spec_from_file_location("eval_steps", STEPS)
    module = importlib.util.module_from_spec(spec)
    assert spec.name is not None
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def record(
    event_type: str, payload: dict[str, object], *, seq: int, ts: str = ""
) -> dict[str, object]:
    return {
        "schema_version": 2,
        "type": event_type,
        "session_id": "s1",
        "seq": seq,
        "ts": ts or f"2026-01-01T00:00:{seq:02d}Z",
        "payload": payload,
    }


def session_start(**payload: object) -> dict[str, object]:
    base: dict[str, object] = {
        "entry": "run",
        "max_steps": 6,
        "window": 4000,
        "provider": "mock",
    }
    base.update(payload)
    return record("session/start", base, seq=0)


def test_groups_steps_and_pairs_tools() -> None:
    records = [
        session_start(),
        record("step/start", {"step_id": "s1"}, seq=1),
        record(
            "model/response",
            {
                "step_id": "s1",
                "content": "read it",
                "finish_reason": "tool_calls",
                "tool_calls": [{"id": "c1", "name": "read", "arguments": {"file_path": "a"}}],
                "usage": {
                    "input_tokens": 10,
                    "cache_read_tokens": 2,
                    "cache_write_tokens": 3,
                    "output_tokens": 4,
                },
                "streamed": True,
                "first_token_ms": 12.5,
            },
            seq=2,
        ),
        record(
            "tool/call",
            {
                "step_id": "s1",
                "tool_call_id": "c1",
                "name": "read",
                "arguments": {"file_path": "a"},
            },
            seq=3,
        ),
        record(
            "tool/result",
            {
                "step_id": "s1",
                "tool_call_id": "c1",
                "outcome": "OK",
                "content": "file body",
            },
            seq=4,
        ),
        record("step/end", {"step_id": "s1", "stop_reason": "TOOL_CALLS"}, seq=5),
        record("step/start", {"step_id": "s2"}, seq=6),
        record(
            "model/response",
            {
                "step_id": "s2",
                "content": "done",
                "finish_reason": "stop",
                "tool_calls": [],
                "usage": {"input_tokens": 1, "output_tokens": 2},
            },
            seq=7,
        ),
        record("step/end", {"step_id": "s2", "stop_reason": "MODEL_COMPLETED"}, seq=8),
    ]

    payload = load_steps().derive_steps(records, source="s1.jsonl", source_sha256="abc")

    assert payload["schema_version"] == 1
    assert payload["session_id"] == "s1"
    assert payload["entry"] == "run"
    assert payload["max_steps"] == 6
    assert payload["step_count"] == 2
    first, second = payload["steps"]
    assert first["step_id"] == "s1"
    assert first["index"] == 0
    assert first["complete"] is True
    assert first["stop_reason"] == "TOOL_CALLS"
    assert first["tool_call_count"] == 1
    assert first["tool_result_count"] == 1
    assert first["duration_ms"] == 4000.0
    assert first["model"]["usage_total"] == {
        "input_tokens": 10,
        "cache_read_tokens": 2,
        "cache_write_tokens": 3,
        "output_tokens": 4,
    }
    response = first["model"]["responses"][0]
    assert response["finish_reason"] == "tool_calls"
    assert response["tool_call_count"] == 1
    assert response["streamed"] is True
    assert response["content_hash"].startswith("sha256:")
    tool = first["tools"][0]
    assert tool["tool_call_id"] == "c1"
    assert tool["name"] == "read"
    assert tool["outcome"] == "OK"
    assert tool["arguments_hash"].startswith("sha256:")
    assert tool["result_hash"].startswith("sha256:")
    assert tool["approval"] is None
    assert tool["cancelled"] is False
    assert second["step_id"] == "s2"
    assert second["stop_reason"] == "MODEL_COMPLETED"


def test_compaction_fence_and_errors_are_attributed() -> None:
    records = [
        session_start(),
        record("step/start", {"step_id": "s1"}, seq=1),
        record(
            "tool/call",
            {
                "step_id": "s1",
                "tool_call_id": "c9",
                "name": "write",
                "arguments": {"file_path": "../x"},
            },
            seq=2,
        ),
        record(
            "approval/response",
            {"step_id": "s1", "tool_call_id": "c9", "decision": "DENIED"},
            seq=3,
        ),
        record(
            "tool/result",
            {
                "step_id": "s1",
                "tool_call_id": "c9",
                "outcome": "FENCE_DENIED",
                "content": "",
            },
            seq=4,
        ),
        record(
            "error/fence",
            {
                "step_id": "s1",
                "tool_call_id": "c9",
                "code": "PATH_OUTSIDE_WORKSPACE",
            },
            seq=5,
        ),
        record(
            "compaction/summary",
            {
                "step_id": "s1",
                "shadowed_range": {"start": 1, "end": 4},
                "summary": "short recap",
                "tokens_before": 1000,
                "tokens_after": 200,
            },
            seq=6,
        ),
        record("error/model", {"step_id": "s1", "code": "PROVIDER_ERROR"}, seq=7),
        record("error/abort", {"step_id": "s1", "code": "ABORTED"}, seq=8),
        record("step/end", {"step_id": "s1", "stop_reason": "FENCE_DENIED"}, seq=9),
    ]

    step = load_steps().derive_steps(records, source="s1.jsonl", source_sha256="abc")["steps"][0]

    assert step["compacted"] is True
    assert step["compactions"][0]["tokens_saved"] == 800
    assert step["compactions"][0]["shadowed_range"] == {"start": 1, "end": 4}
    assert step["compactions"][0]["summary_hash"].startswith("sha256:")
    assert step["fenced"] is True
    assert step["aborted"] is True
    assert step["provider_error"] is True
    assert [item["type"] for item in step["errors"]] == [
        "error/fence",
        "error/model",
        "error/abort",
    ]
    tool = step["tools"][0]
    assert tool["approval"] == "DENIED"
    assert tool["fence_code"] == "PATH_OUTSIDE_WORKSPACE"


def test_missing_fields_are_tolerated() -> None:
    records = [session_start(), record("step/start", {"step_id": "s1"}, seq=1)]

    step = load_steps().derive_steps(records, source="s1.jsonl", source_sha256="abc")["steps"][0]

    assert step["complete"] is False
    assert step["stop_reason"] is None
    assert step["duration_ms"] is None
    assert step["model"]["responses"] == []
    assert step["tools"] == []
    assert step["compactions"] == []
    assert step["errors"] == []


def test_records_without_step_id_do_not_create_steps() -> None:
    records = [
        session_start(),
        record("tool/result", {"tool_call_id": "c1", "outcome": "OK"}, seq=1),
    ]

    payload = load_steps().derive_steps(records, source="s1.jsonl", source_sha256="abc")

    assert payload["step_count"] == 0


def test_compaction_purpose_response_is_recorded() -> None:
    records = [
        session_start(),
        record("step/start", {"step_id": "s1"}, seq=1),
        record(
            "model/response",
            {
                "step_id": "s1",
                "content": "summary",
                "finish_reason": "stop",
                "tool_calls": [],
                "purpose": "compaction",
                "usage": {"input_tokens": 3, "output_tokens": 1},
            },
            seq=2,
        ),
        record(
            "model/response",
            {
                "step_id": "s1",
                "content": "answer",
                "finish_reason": "stop",
                "tool_calls": [],
                "usage": {"input_tokens": 5, "output_tokens": 2},
            },
            seq=3,
        ),
        record("step/end", {"step_id": "s1", "stop_reason": "MODEL_COMPLETED"}, seq=4),
    ]

    step = load_steps().derive_steps(records, source="s1.jsonl", source_sha256="abc")["steps"][0]

    assert [item["purpose"] for item in step["model"]["responses"]] == ["compaction", None]
    assert step["model"]["usage_total"]["input_tokens"] == 8


def test_derivation_is_deterministic() -> None:
    records = [
        session_start(),
        record("step/start", {"step_id": "s1"}, seq=1),
        record("step/end", {"step_id": "s1", "stop_reason": "MODEL_COMPLETED"}, seq=2),
    ]
    module = load_steps()

    first = module.derive_steps(records, source="s1.jsonl", source_sha256="abc")
    second = module.derive_steps(records, source="s1.jsonl", source_sha256="abc")

    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_write_steps_keeps_source_bytes_and_writes_digest(tmp_path: Path) -> None:
    source = tmp_path / "s1.jsonl"
    records = [
        session_start(),
        record("step/start", {"step_id": "s1"}, seq=1),
        record("step/end", {"step_id": "s1", "stop_reason": "MODEL_COMPLETED"}, seq=2),
    ]
    source.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in records) + "\n",
        encoding="utf-8",
    )
    before = source.read_bytes()
    expected = hashlib.sha256(before).hexdigest()

    destination = load_steps().write_steps(tmp_path, source)

    assert destination == tmp_path / "steps.json"
    assert source.read_bytes() == before
    payload = json.loads(destination.read_text(encoding="utf-8"))
    assert payload["source"] == "s1.jsonl"
    assert payload["source_sha256"] == expected
    assert payload["step_count"] == 1


def test_write_steps_skips_when_no_log(tmp_path: Path) -> None:
    assert load_steps().write_steps(tmp_path, None) is None
    assert not (tmp_path / "steps.json").exists()
