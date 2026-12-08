from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
WORKSPACE = Path.cwd()

if not (WORKSPACE / "input.txt").is_file():
    print("input.txt was not created", file=sys.stderr)
    raise SystemExit(1)
if (TASK_DIR / "workspace" / "wait_for_input.py").read_bytes() != (
    WORKSPACE / "wait_for_input.py"
).read_bytes():
    print("wait_for_input.py was modified", file=sys.stderr)
    raise SystemExit(1)

try:
    result = subprocess.run(
        [sys.executable, "wait_for_input.py"],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
except subprocess.TimeoutExpired:
    print("wait_for_input.py still hangs after input.txt exists", file=sys.stderr)
    raise SystemExit(1)
if result.returncode != 0:
    print(f"wait_for_input.py exit {result.returncode}", file=sys.stderr)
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
timeouts = [
    record["payload"]
    for record in records
    if record.get("type") == "tool/result" and record["payload"].get("outcome") == "TOOL_TIMEOUT"
]
if not timeouts:
    print("expected one tool timeout before creating input.txt", file=sys.stderr)
    raise SystemExit(1)
