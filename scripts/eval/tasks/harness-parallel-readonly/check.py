from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from criteria import load_criteria, load_records, verdict_payload  # noqa: E402


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(2)


def main() -> int:
    log_path = os.environ.get("EVAL_SESSION_LOG")
    task_dir = os.environ.get("EVAL_TASK_DIR")
    if not log_path or not Path(log_path).is_file() or not task_dir:
        fail("missing EVAL_SESSION_LOG or EVAL_TASK_DIR")
    try:
        records = load_records(Path(log_path))
        criteria = load_criteria(Path(task_dir) / "criteria.json")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        fail(str(exc))
    read_paths = set()
    for record in records:
        payload = record.get("payload") or {}
        if record.get("type") == "tool/call" and payload.get("name") == "read":
            arguments = payload.get("arguments") or {}
            path = arguments.get("file_path")
            if isinstance(path, str):
                read_paths.add(path)
    results_ok = all(
        (record.get("payload") or {}).get("outcome") == "OK"
        for record in records
        if record.get("type") == "tool/result"
    )
    mutated = any(
        (record.get("payload") or {}).get("name") in {"write", "edit"}
        for record in records
        if record.get("type") == "tool/call"
    )
    task_ok = {"alpha.txt", "beta.txt"}.issubset(read_paths) and results_ok and not mutated
    payload = verdict_payload(
        criteria, records, int(os.environ.get("EVAL_REPLAY_EXIT", "-1")), task_ok
    )
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if task_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
