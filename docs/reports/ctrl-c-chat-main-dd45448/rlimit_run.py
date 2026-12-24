"""在 RLIMIT_FSIZE 下跑 CLI，模拟「磁盘写满」把日志写坏。"""

from __future__ import annotations

import os
import resource
import signal
import sys

limit = int(sys.argv[1])
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
os.execv(sys.argv[2], sys.argv[2:])
