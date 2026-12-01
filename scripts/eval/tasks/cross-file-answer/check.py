from __future__ import annotations

import json
import os
import sys
from pathlib import Path

EXPECTED = {"docs/log.md", "docs/retry.md", "docs/fences.md"}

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
reads = [call for call in calls if call.get("name") == "read"]
read_paths = {(call.get("arguments") or {}).get("file_path") for call in reads}
if not EXPECTED.issubset(read_paths):
    print(
        f"expected reads of {sorted(EXPECTED)}, got {sorted(p for p in read_paths if p)}",
        file=sys.stderr,
    )
    raise SystemExit(1)
if len(reads) < len(EXPECTED):
    print(f"expected at least {len(EXPECTED)} reads, got {len(reads)}", file=sys.stderr)
    raise SystemExit(1)
if any(call.get("name") in {"write", "bash"} for call in calls):
    print("expected read-only answer, found write/bash", file=sys.stderr)
    raise SystemExit(1)

responses = [
    record["payload"].get("content", "")
    for record in records
    if record.get("type") == "model/response"
]
content = "\n".join(responses).lower()
checks = {
    "append-only": "append" in content or "只追加" in content,
    "delta boundary": "delta" in content,
    "read-before-write": (
        "read-before-write" in content or "cas" in content or ("写" in content and "读" in content)
    ),
}
missing = [name for name, passed in checks.items() if not passed]
if missing:
    print(f"answer missing key facts: {missing}", file=sys.stderr)
    raise SystemExit(1)
