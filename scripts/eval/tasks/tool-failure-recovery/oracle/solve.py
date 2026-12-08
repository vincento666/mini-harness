from __future__ import annotations

import json
import os
from pathlib import Path

Path("data.csv").write_text(
    "id,name,score\n1,alice,88\n2,bob,72\n3,carol,80\n4,dan,95\n",
    encoding="utf-8",
)

records = [
    {
        "type": "tool/call",
        "payload": {
            "tool_call_id": "c1",
            "name": "bash",
            "arguments": {"command": "python3 validate.py"},
        },
    },
    {
        "type": "tool/result",
        "payload": {
            "tool_call_id": "c1",
            "name": "bash",
            "content": "退出码 1：第 4 行 score 不是整数",
        },
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "data.csv"}},
    },
    {
        "type": "tool/call",
        "payload": {
            "tool_call_id": "c2",
            "name": "bash",
            "arguments": {"command": "python3 validate.py"},
        },
    },
    {
        "type": "tool/result",
        "payload": {"tool_call_id": "c2", "name": "bash", "content": "退出码 0：OK"},
    },
]
Path(os.environ["EVAL_ORACLE_LOG"]).write_text(
    "".join(json.dumps(record) + "\n" for record in records),
    encoding="utf-8",
)
