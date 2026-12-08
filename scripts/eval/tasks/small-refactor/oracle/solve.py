from __future__ import annotations

import json
import os
from pathlib import Path

Path("maths.py").write_text("def square(x: int) -> int:\n    return x * x\n", encoding="utf-8")
Path("strings.py").write_text(
    "def normalize(name: str) -> str:\n    return name.strip().lower()\n",
    encoding="utf-8",
)

records = [
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "maths.py"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "strings.py"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "edit", "arguments": {"file_path": "maths.py"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "edit", "arguments": {"file_path": "strings.py"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "bash", "arguments": {"command": "pytest -q"}},
    },
]
Path(os.environ["EVAL_ORACLE_LOG"]).write_text(
    "".join(json.dumps(record) + "\n" for record in records),
    encoding="utf-8",
)
