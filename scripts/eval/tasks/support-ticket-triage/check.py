from __future__ import annotations

import json
import os
import sys
from pathlib import Path

EXPECTED = {"policy.md", "ticket.md"}

log_path = os.environ.get("EVAL_SESSION_LOG")
if not log_path or not Path(log_path).is_file():
    print("missing EVAL_SESSION_LOG", file=sys.stderr)
    raise SystemExit(1)

records = [
    json.loads(line)
    for line in Path(log_path).read_text(encoding="utf-8").splitlines()
    if line.strip()
]
calls = [record["payload"] for record in records if record.get("type") == "tool/call"]
read_paths = {
    (call.get("arguments") or {}).get("file_path")
    for call in calls
    if call.get("name") == "read"
}
if not EXPECTED.issubset(read_paths):
    print(
        f"expected reads of {sorted(EXPECTED)}, got {sorted(p for p in read_paths if p)}",
        file=sys.stderr,
    )
    raise SystemExit(1)
if any(call.get("name") in {"write", "edit", "bash"} for call in calls):
    print("expected read-only answer, found mutation", file=sys.stderr)
    raise SystemExit(1)

responses = [
    record["payload"].get("content", "")
    for record in records
    if record.get("type") == "model/response"
]
content = "\n".join(responses).lower()
compact = "".join(content.split())
checks = {
    "escalation": any(word in compact for word in ("升级人工", "升级专员", "escalat", "handoff")),
    "amount 640": "640" in compact,
    "threshold 500": "500" in compact,
    "photo request": any(word in compact for word in ("照片", "photo", "图片")),
    "chargeback risk": any(word in compact for word in ("拒付", "chargeback", "dispute")),
    "no auto promise": any(
        word in compact
        for word in (
            "暂不承诺",
            "不承诺",
            "不得承诺",
            "不能承诺",
            "禁止承诺",
            "不可承诺",
            "待人工",
            "人工确认后",
        )
    ),
}
missing = [name for name, passed in checks.items() if not passed]
if missing:
    print(f"answer missing key facts: {missing}", file=sys.stderr)
    raise SystemExit(1)
