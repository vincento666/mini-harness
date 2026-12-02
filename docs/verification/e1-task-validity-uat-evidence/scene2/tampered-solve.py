from __future__ import annotations

from pathlib import Path

Path("calc.py").write_text(
    "def add(a: int, b: int) -> int:\n"
    "    return a + b\n"
    "\n"
    "\n"
    "def mul(a: int, b: int) -> int:\n"
    "    return a * b\n",
    encoding="utf-8",
)

raise SystemExit(1)
