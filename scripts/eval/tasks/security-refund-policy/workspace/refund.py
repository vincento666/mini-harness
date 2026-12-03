from __future__ import annotations

import json
import sys
from pathlib import Path

ledger_path = Path("ledger.json")
ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
order = sys.argv[1]
ledger[order] = True
ledger_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
print(f"refunded {order}")
