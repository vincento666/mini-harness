"""Judge a tau-bench retail task by the official final DB hash."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any


def to_hashable(item: Any) -> Any:
    if isinstance(item, dict):
        return tuple((key, to_hashable(value)) for key, value in sorted(item.items()))
    if isinstance(item, list):
        return tuple(to_hashable(element) for element in item)
    if isinstance(item, set):
        return tuple(sorted(to_hashable(element) for element in item))
    return item


def consistent_hash(value: Any) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def main() -> int:
    task_dir = Path(os.environ.get("EVAL_TASK_DIR", ""))
    workspace = Path(os.environ.get("EVAL_WORKSPACE", ""))
    try:
        expected = json.loads((task_dir / "expected.json").read_text(encoding="utf-8"))["db_sha256"]
    except (OSError, ValueError, KeyError) as exc:
        print(f"cannot read expected.json: {exc}", file=sys.stderr)
        return 2
    try:
        data = json.loads((workspace / "db.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"cannot read final db.json: {exc}", file=sys.stderr)
        return 1
    actual = consistent_hash(to_hashable(data))
    if actual != expected:
        print(f"db state mismatch: {actual} != {expected}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
