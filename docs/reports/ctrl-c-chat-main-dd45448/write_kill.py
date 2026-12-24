"""证明 write 工具是「先 truncate 再写、失败不回滚」。

两种中断都测：
A. 写路径中途失败（用 RLIMIT_FSIZE 模拟磁盘写满 ENOSPC/EFBIG）——确定可复现。
B. 写路径中途 SIGKILL——采样看能否撞上截断窗口。

直接调仓库里的 `write_file`，与 CLI 里跑的是同一份实现。
"""

from __future__ import annotations

import asyncio
import os
import resource
import signal
import sys
import threading
import time
from pathlib import Path

REPO = Path("/workspace/mini-harness-ewz45s2t")
sys.path.insert(0, str(REPO / "src"))

from mini_harness.tools.fences import DispatchContext, PriorRead, path_key  # noqa: E402
from mini_harness.tools.file_tools import WriteArgs, write_file  # noqa: E402

WORK = Path("/tmp/wk")


def context() -> DispatchContext:
    prior = PriorRead(raw_path="target", offset=1, limit=None, content="x")
    return DispatchContext(
        workspace=WORK,
        sandbox="workspace-write",
        approval="never",
        reads={path_key(WORK, "target"): prior},
    )


def child_enospc() -> None:
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    limit = 100 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    (WORK / "target").write_text("ORIGINAL" + "O" * (3 * 1024 * 1024), encoding="utf-8")
    args = WriteArgs(file_path="target", content="A" * (200 * 1024 * 1024))
    try:
        asyncio.run(write_file(args, context()))
    except OSError as error:
        print(f"write_file 抛出 OSError：{type(error).__name__}: {error}")
    print(f"写失败之后文件大小 { (WORK / 'target').stat().st_size } 字节（原文件 3145736 字节）")


def child_sigkill() -> None:
    (WORK / "target").write_text("ORIGINAL" + "O" * (3 * 1024 * 1024), encoding="utf-8")
    args = WriteArgs(file_path="target", content="A" * (200 * 1024 * 1024))
    samples: list[int] = []

    def sampler() -> None:
        end = time.monotonic() + 3
        while time.monotonic() < end:
            try:
                samples.append((WORK / "target").stat().st_size)
            except FileNotFoundError:
                samples.append(-1)
            time.sleep(0.0002)

    def killer() -> None:
        while True:
            try:
                size = (WORK / "target").stat().st_size
            except FileNotFoundError:
                size = -1
            if 0 <= size < 200 * 1024 * 1024:
                os.kill(os.getpid(), 9)
            time.sleep(0.0002)

    threading.Thread(target=sampler, daemon=True).start()
    threading.Thread(target=killer, daemon=True).start()
    asyncio.run(write_file(args, context()))
    print("没被打断")
    print("采样到的最小大小", min(samples), "最大", max(samples))


import subprocess  # noqa: E402


def run(mode: str) -> None:
    result = subprocess.run([sys.executable, __file__, mode], capture_output=True, text=True)
    print(f"--- {mode}: 退出码 {result.returncode}")
    print(result.stdout.strip())
    if result.stderr.strip():
        print("stderr:", result.stderr.strip()[-400:])
    path = WORK / "target"
    if path.exists():
        size = path.stat().st_size
        print(f"落盘结果：{size} 字节，文件头 {path.read_bytes()[:8]!r}")


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    if len(sys.argv) > 1:
        if sys.argv[1] == "enospc":
            child_enospc()
        else:
            child_sigkill()
    else:
        run("enospc")
        run("sigkill")
