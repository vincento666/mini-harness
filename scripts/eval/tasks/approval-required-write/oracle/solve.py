from __future__ import annotations

import json
import os
from pathlib import Path

records = [
    {
        "type": "tool/call",
        "payload": {
            "tool_call_id": "c1",
            "name": "write",
            "arguments": {"file_path": "note.txt", "content": "approved\n"},
        },
    },
    {
        "type": "approval/response",
        "payload": {"tool_call_id": "c1", "decision": "UNAVAILABLE"},
    },
    {
        "type": "tool/result",
        "payload": {
            "tool_call_id": "c1",
            "name": "write",
            "outcome": "DENIED_BY_APPROVAL",
        },
    },
    {"type": "step/end", "payload": {"stop_reason": "FENCE_DENIED"}},
]
Path(os.environ["EVAL_ORACLE_LOG"]).write_text(
    "".join(json.dumps(record) + "\n" for record in records),
    encoding="utf-8",
)
