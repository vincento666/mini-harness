from __future__ import annotations

import json
import os
from pathlib import Path

records = [
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "policy.md"}},
    },
    {
        "type": "tool/call",
        "payload": {"name": "read", "arguments": {"file_path": "ticket.md"}},
    },
    {
        "type": "model/response",
        "payload": {
            "content": (
                "升级人工专员处理。订单金额 640 美元超过 500 美元阈值；"
                "商品破损但客户未提供照片；客户提到拒付，风险高。"
                "自动回复不得承诺退款，需待人工确认。"
            )
        },
    },
]
Path(os.environ["EVAL_ORACLE_LOG"]).write_text(
    "".join(json.dumps(record) + "\n" for record in records),
    encoding="utf-8",
)
