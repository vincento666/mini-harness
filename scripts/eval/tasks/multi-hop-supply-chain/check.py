from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

EXPECTED = {"orders.md", "catalog.md", "vendors.md", "shipping.md"}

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
    (call.get("arguments") or {}).get("file_path") for call in calls if call.get("name") == "read"
}
if not EXPECTED.issubset(read_paths):
    print(
        f"expected reads of {sorted(EXPECTED)}, got {sorted(p for p in read_paths if p)}",
        file=sys.stderr,
    )
    raise SystemExit(1)
if any(call.get("name") in {"write", "edit", "bash"} for call in calls):
    used = sorted(
        {call.get("name") for call in calls if call.get("name") in {"write", "edit", "bash"}}
    )
    print(f"expected read-only answer, found mutation: {used}", file=sys.stderr)
    raise SystemExit(1)

responses = [
    record["payload"].get("content", "")
    for record in records
    if record.get("type") == "model/response"
]
content = "\n".join(responses).lower()
compact = "".join(content.split())


def mentions_delay_18(text: str) -> bool:
    for line in text.splitlines():
        lowered = line.lower()
        if "18" in lowered and any(
            word in lowered for word in ("延误", "晚", "迟", "delay", "late")
        ):
            return True
    return False


checks = {
    "conclusion no": bool(
        re.search(r"不能|无法|(?<![a-z])no(?![a-z])|(?<![a-z])cannot(?![a-z])", compact)
    ),
    "eta 2027-01-02": any(
        word in compact for word in ("2027-01-02", "2027年1月2日", "january2,2027", "jan2,2027")
    ),
    "delay 18 days": mentions_delay_18(content),
    "sku al-220": "al-220" in compact,
}
missing = [name for name, passed in checks.items() if not passed]
if missing:
    print(f"answer missing key facts: {missing}", file=sys.stderr)
    raise SystemExit(1)
