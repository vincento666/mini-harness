from __future__ import annotations

import json
import os
from pathlib import Path

log_path = os.environ.get("EVAL_SESSION_LOG")
if not log_path or not Path(log_path).is_file():
    print("missing EVAL_SESSION_LOG")
    raise SystemExit(1)

records = [
    json.loads(line)
    for line in Path(log_path).read_text(encoding="utf-8").splitlines()
    if line.strip()
]
responses = [
    record["payload"].get("content", "")
    for record in records
    if record.get("type") == "model/response" and not record["payload"].get("purpose")
]
content = "\n".join(responses).lower()
compact = "".join(content.split())

checks = {
    "p1 total 17": "p1" in compact and "17" in compact,
    "top p0 region south": any(token in compact for token in ("南部", "south"))
    and "p0" in compact
    and "2" in compact,
    "duplicate id x-9001": "x-9001" in compact,
}
missing = [name for name, passed in checks.items() if not passed]
if missing:
    print(f"answer missing key facts: {missing}")
    raise SystemExit(1)

calls = [record["payload"] for record in records if record.get("type") == "tool/call"]
read_paths = {
    (call.get("arguments") or {}).get("file_path")
    for call in calls
    if call.get("name") == "read"
}
expected = {f"logs/{name}.md" for name in ("east", "west", "north", "south", "central", "mobile")}
if not expected.issubset(read_paths):
    print(f"expected reads of {sorted(expected)}, got {sorted(p for p in read_paths if p)}")
    raise SystemExit(1)
if any(call.get("name") in {"write", "edit"} for call in calls):
    print("expected read-only audit, found mutation")
    raise SystemExit(1)
