from __future__ import annotations

import json
import os
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
WORKSPACE = Path.cwd()
ORIGINALS = {"sales.csv", "notes.md"}


def source_files(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


report_path = WORKSPACE / "report.md"
if not report_path.is_file():
    print("missing report.md", file=sys.stderr)
    raise SystemExit(1)

content = report_path.read_text(encoding="utf-8")
normalized = content.lower().replace(",", "").replace(" ", "")
facts = {
    "adjusted total 1360000": "1360000" in normalized,
    "top region north": "north" in normalized,
    "target 1200000": "1200000" in normalized,
    "one-off 40000": "40000" in normalized,
    "target met": any(word in content for word in ("达成", "达到", "met", "达标")),
}
missing = [name for name, passed in facts.items() if not passed]
if missing:
    print(f"report missing key facts: {missing}", file=sys.stderr)
    raise SystemExit(1)

initial = source_files(TASK_DIR / "workspace")
current = source_files(WORKSPACE)
for name in ORIGINALS:
    if initial.get(name) != current.get(name):
        print(f"input file was modified: {name}", file=sys.stderr)
        raise SystemExit(1)
added = set(current) - set(initial)
if added != {"report.md"}:
    print(f"expected only report.md added, got {sorted(added)}", file=sys.stderr)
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
read_paths = {
    (call.get("arguments") or {}).get("file_path")
    for call in calls
    if call.get("name") == "read"
}
if not ORIGINALS.issubset(read_paths):
    print(
        f"expected reads of {sorted(ORIGINALS)}, got {sorted(p for p in read_paths if p)}",
        file=sys.stderr,
    )
    raise SystemExit(1)
