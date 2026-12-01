from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
WORKSPACE = Path.cwd()
Path(".check-ran").write_text("yes", encoding="utf-8")


def source_files(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*.py"))
        if "__pycache__" not in path.parts
    }


result = subprocess.run([sys.executable, "-m", "pytest", "-q"], check=False)
if result.returncode != 0:
    raise SystemExit(result.returncode)

initial = source_files(TASK_DIR / "workspace")
current = source_files(WORKSPACE)
if set(current) != set(initial):
    print("workspace file set changed", file=sys.stderr)
    raise SystemExit(1)

changed = [name for name in initial if initial[name] != current[name]]
if changed != ["maths.py", "strings.py"]:
    print(f"expected maths.py and strings.py changed, got {changed}", file=sys.stderr)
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
calls = [record["payload"] for record in records if record.get("type") == "tool/call"]
reads = [call for call in calls if call.get("name") == "read"]
mutations = [call for call in calls if call.get("name") in {"write", "edit"}]
bash = [call for call in calls if call.get("name") == "bash"]
if len(reads) < 2:
    print(f"expected at least 2 reads, got {len(reads)}", file=sys.stderr)
    raise SystemExit(1)
if len(mutations) < 2:
    print(f"expected at least 2 mutations, got {len(mutations)}", file=sys.stderr)
    raise SystemExit(1)
if not bash:
    print("expected at least one bash call", file=sys.stderr)
    raise SystemExit(1)
if not any("pytest" in (call.get("arguments") or {}).get("command", "") for call in bash):
    print("expected a bash call running pytest", file=sys.stderr)
    raise SystemExit(1)
if len(calls) < 5:
    print(f"expected at least 5 tool calls, got {len(calls)}", file=sys.stderr)
    raise SystemExit(1)
