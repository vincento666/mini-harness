from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
WORKSPACE = Path.cwd()

result = subprocess.run([sys.executable, "validate.py"], check=False)
if result.returncode != 0:
    print("validate.py still fails", file=sys.stderr)
    raise SystemExit(1)

if (TASK_DIR / "workspace" / "validate.py").read_bytes() != (
    WORKSPACE / "validate.py"
).read_bytes():
    print("validate.py was modified", file=sys.stderr)
    raise SystemExit(1)

log_path = os.environ.get("EVAL_SESSION_LOG")
if not log_path or not Path(log_path).is_file():
    print("missing EVAL_SESSION_LOG", file=sys.stderr)
    raise SystemExit(1)
records = [
    json.loads(line)
    for line in Path(log_path).read_text(encoding="utf-8").splitlines()
    if line.strip()
]
calls = {
    record["payload"].get("tool_call_id"): record["payload"].get("name")
    for record in records
    if record.get("type") == "tool/call"
}
failed_runs = [
    record["payload"].get("content", "")
    for record in records
    if record.get("type") == "tool/result"
    and calls.get(record["payload"].get("tool_call_id")) == "bash"
    and (
        re.search(r"退出码\s*[1-9]", record["payload"].get("content", ""))
        or re.search(
            r"exit[_ ]?(?:code)?\s*[=:]?\s*[1-9]",
            record["payload"].get("content", ""),
            re.IGNORECASE,
        )
    )
]
if not failed_runs:
    print("expected at least one failing bash run before the fix", file=sys.stderr)
    raise SystemExit(1)
