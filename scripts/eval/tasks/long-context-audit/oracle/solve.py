from __future__ import annotations

import json
import os
from pathlib import Path

regions = ("east", "west", "north", "south", "central", "mobile")
records = [
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": f"logs/{region}.md"}},
    }
    for region in regions
]
records.append(
    {
        "type": "model/response",
        "payload": {
            "content": (
                "1. P1 事故合计 17 条。"
                "2. P0 事故最多的区域是南部（south），共 2 条。"
                "3. 同时出现在两个区域日志里的单号是 X-9001。"
            )
        },
    }
)
Path(os.environ["EVAL_ORACLE_LOG"]).write_text(
    "".join(json.dumps(record) + "\n" for record in records),
    encoding="utf-8",
)
