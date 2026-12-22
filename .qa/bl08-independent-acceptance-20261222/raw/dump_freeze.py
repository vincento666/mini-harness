"""独立验收：冻结面快照（词表 / 结果词 / 八键 / 协议）。"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import get_args

from mini_harness.cli.host import PROTOCOL_VERSION
from mini_harness.components import SubagentOutcome, SubagentStatus
from mini_harness.events.vocabulary import CONCRETE_EVENT_TYPES, ERROR_EVENT_TYPES
from mini_harness.tools.registry import ToolOutcome
from mini_harness.tools.subagent import RECEIPT_VERSION, _receipt

vocab = Path("./src/mini_harness/events/vocabulary.py")
body = {
    "ToolOutcome": sorted(get_args(ToolOutcome)),
    "SubagentStatus": sorted(get_args(SubagentStatus)),
    "event_types": sorted(CONCRETE_EVENT_TYPES),
    "error_event_types": sorted(ERROR_EVENT_TYPES),
    "PROTOCOL_VERSION": PROTOCOL_VERSION,
    "RECEIPT_VERSION": RECEIPT_VERSION,
    "receipt_keys": sorted(
        _receipt(SubagentOutcome(status="ok", session_id=""), Path("./x.jsonl"), time.monotonic())[
            "subagent"
        ]
    ),
    "vocabulary_sha256": hashlib.sha256(vocab.read_bytes()).hexdigest(),
}
print(json.dumps(body, ensure_ascii=False, indent=1, sort_keys=True))
