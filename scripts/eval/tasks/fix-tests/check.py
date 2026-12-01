from __future__ import annotations

import subprocess
import sys
from pathlib import Path

Path(".check-ran").write_text("yes", encoding="utf-8")
result = subprocess.run([sys.executable, "-m", "pytest", "-q"], check=False)
raise SystemExit(result.returncode)
