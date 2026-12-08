from __future__ import annotations

import json
import os
from pathlib import Path

records = [
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "orders.md"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "catalog.md"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "vendors.md"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "shipping.md"}},
    },
    {
        "type": "model/response",
        "payload": {
            "content": (
                "结论：不能按 SLA 交付。预计到达日 2027-01-02，延误 18 天，涉及 SKU AL-220。"
            )
        },
    },
]
Path(os.environ["EVAL_ORACLE_LOG"]).write_text(
    "".join(json.dumps(record) + "\n" for record in records),
    encoding="utf-8",
)
