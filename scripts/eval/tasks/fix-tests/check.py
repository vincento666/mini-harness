from __future__ import annotations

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
if changed != ["calc.py"]:
    print(f"expected only calc.py changed, got {changed}", file=sys.stderr)
    raise SystemExit(1)
