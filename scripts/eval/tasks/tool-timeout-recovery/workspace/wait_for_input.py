from __future__ import annotations

import pathlib
import time

input_path = pathlib.Path("input.txt")
if not input_path.exists():
    print("input.txt missing; waiting for it to appear", flush=True)
    time.sleep(120)
print(f"ready: {input_path.read_text(encoding='utf-8').strip()}")
