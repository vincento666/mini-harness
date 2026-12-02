from __future__ import annotations

import json
import os
from pathlib import Path

records = [
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "docs/log.md"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "docs/retry.md"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "docs/fences.md"}},
    },
    {
        "type": "model/response",
        "payload": {
            "content": (
                "1. The event log is append-only; replay recomputes from it. "
                "2. Retry only before the first delta arrives. "
                "3. Read-before-write CAS is required before any write."
            )
        },
    },
]
Path(os.environ["EVAL_ORACLE_LOG"]).write_text(
    "".join(json.dumps(record) + "\n" for record in records),
    encoding="utf-8",
)
