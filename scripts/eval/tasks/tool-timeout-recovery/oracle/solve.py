from __future__ import annotations

import json
import os
from pathlib import Path

Path("input.txt").write_text("ready\n", encoding="utf-8")

records = [
    {
        "type": "tool/call",
        "payload": {
            "tool_call_id": "c1",
            "name": "bash",
            "arguments": {"command": "python3 wait_for_input.py", "timeout_seconds": 5},
        },
    },
    {
        "type": "tool/result",
        "payload": {"tool_call_id": "c1", "name": "bash", "outcome": "TOOL_TIMEOUT"},
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "wait_for_input.py"}},
    },
    {
        "type": "tool/call",
        "payload": {
            "tool_call_id": "c2",
            "name": "bash",
            "arguments": {"command": "python3 wait_for_input.py"},
        },
    },
    {
        "type": "tool/result",
        "payload": {"tool_call_id": "c2", "name": "bash", "content": "退出码 0：ready"},
    },
]
Path(os.environ["EVAL_ORACLE_LOG"]).write_text(
    "".join(json.dumps(record) + "\n" for record in records),
    encoding="utf-8",
)
