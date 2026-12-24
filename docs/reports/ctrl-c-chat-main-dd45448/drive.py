"""驱动一次真实 minihns chat + 假端点 + 真 SIGINT，记录时间线与请求体。

只读复现脚本，留在 /tmp。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = Path("/workspace/mini-harness-ewz45s2t")
CLI = REPO / ".venv" / "bin" / "minihns"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class Reader(threading.Thread):
    def __init__(self, stream, name: str) -> None:
        super().__init__(daemon=True)
        self.stream = stream
        self.name_ = name
        self.buffer = ""
        self.lock = threading.Lock()

    def run(self) -> None:
        while True:
            chunk = self.stream.read(1)
            if not chunk:
                return
            with self.lock:
                self.buffer += chunk

    def snapshot(self) -> str:
        with self.lock:
            return self.buffer

    def wait_for_count(self, needle: str, count: int, timeout: float) -> float:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.snapshot().count(needle) >= count:
                return time.monotonic()
            time.sleep(0.02)
        raise TimeoutError(f"{self.name_}: 等 {needle!r} x{count} 超时：{self.snapshot()!r}")


def log_types(path: Path) -> list[str]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line)["type"])
            except json.JSONDecodeError:
                out.append("<坏行>")
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default="bash_hang")
    parser.add_argument("--stream", default="on")
    parser.add_argument("--second", default="第二条输入")
    parser.add_argument("--delay", type=float, default=3.0)
    parser.add_argument("--sigint-after", type=float, default=0.0, help=">0 时不工具门控，等这么多秒再送 SIGINT")
    parser.add_argument("--hard-kill", action="store_true", help="发 SIGKILL 而不是 SIGINT（模拟宿主被强杀）")
    parser.add_argument("--repeat", type=int, default=0, help="之后每 0.4s 再补送几次 SIGINT")
    args = parser.parse_args()

    root = Path("/tmp/repro-run")
    if root.exists():
        shutil.rmtree(root)
    work = root / "ws"
    sessions = root / "sessions"
    work.mkdir(parents=True)
    sessions.mkdir(parents=True)
    reqs = root / "requests.jsonl"
    port = free_port()
    server = subprocess.Popen(
        [
            sys.executable,
            "/tmp/fake_provider.py",
            "--port",
            str(port),
            "--scenario",
            args.scenario,
            "--out",
            str(reqs),
            "--delay",
            str(args.delay),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(0.5)
    env = dict(os.environ)
    env["FAKE_KEY"] = "sk-fake-local"
    argv = [
        str(CLI),
        "chat",
        "--provider",
        "openai",
        "--base-url",
        f"http://127.0.0.1:{port}/v1",
        "--model",
        "fake-model",
        "--api-key-env",
        "FAKE_KEY",
        "--yes",
        "--workspace",
        str(work),
        "--session-dir",
        str(sessions),
        "--max-steps",
        "4",
    ]
    if args.stream == "off":
        argv.append("--no-stream")
    process = subprocess.Popen(
        argv,
        cwd=str(work),
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert process.stdin is not None
    out = Reader(process.stdout, "stdout")
    err = Reader(process.stderr, "stderr")
    out.start()
    err.start()
    out.wait_for_count("> ", 1, 30)
    log_path = sessions / f"{sorted(p.name for p in sessions.iterdir())[0]}"
    print(f"[driver] 日志 {log_path}")

    process.stdin.write("第一条输入\n")
    process.stdin.flush()
    if args.sigint_after > 0:
        time.sleep(args.sigint_after)
    else:
        # 等工具真的开始跑：日志里有 tool/call 且 tick.txt 在长
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            types = log_types(log_path)
            if "tool/call" in types and (work / "tick.txt").exists():
                break
            time.sleep(0.02)
        else:
            raise SystemExit(f"工具没有开始：{log_types(log_path)}")
        time.sleep(0.6)
    tick_before = (work / "tick.txt").stat().st_size if (work / "tick.txt").exists() else 0

    t0 = time.monotonic()
    process.send_signal(signal.SIGKILL if args.hard_kill else signal.SIGINT)
    if args.repeat > 0:
        for _ in range(args.repeat):
            time.sleep(0.4)
            process.send_signal(signal.SIGINT)
    # 观察子进程是否还在长
    grew_after = 0
    prompt_back = None
    turn_end_at = None
    end = time.monotonic() + 40
    last_size = tick_before
    while time.monotonic() < end:
        time.sleep(0.05)
        size = (work / "tick.txt").stat().st_size if (work / "tick.txt").exists() else last_size
        if size > last_size:
            grew_after = size - tick_before
            last_size = size
        if prompt_back is None and out.snapshot().count("> ") >= 2:
            prompt_back = time.monotonic() - t0
        if turn_end_at is None and "turn/end" in log_types(log_path):
            turn_end_at = time.monotonic() - t0
        if prompt_back is not None and turn_end_at is not None:
            break
    t_prompt = prompt_back
    # 再等 1.5s 看 tick 是否继续增长（前台已回提示符）
    size_at_prompt = (work / "tick.txt").stat().st_size if (work / "tick.txt").exists() else 0
    time.sleep(1.5)
    size_later = (work / "tick.txt").stat().st_size if (work / "tick.txt").exists() else 0

    process.stdin.write(args.second + "\n")
    process.stdin.flush()
    time.sleep(2.0)
    process.stdin.close()
    try:
        returncode = process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()
        returncode = "TIMEOUT"
    server.terminate()
    time.sleep(0.2)
    server.kill()

    print(f"[driver] SIGINT→提示符回到 {t_prompt if t_prompt is None else round(t_prompt, 2)} s")
    print(f"[driver] SIGINT→turn/end {turn_end_at if turn_end_at is None else round(turn_end_at, 2)} s")
    print(f"[driver] tick 在 SIGINT 之后还长了 {grew_after} 字节")
    print(f"[driver] 提示符回到时 tick={size_at_prompt}，1.5s 之后 tick={size_later}（相等=子进程已死）")
    print(f"[driver] 退出码 {returncode}")
    print("[driver] 日志类型序列：")
    print("  " + " ".join(log_types(log_path)))
    print("[driver] stdout:", repr(out.snapshot()))
    print("[driver] stderr:", repr(err.snapshot()))
    records = []
    if reqs.is_file():
        records = [json.loads(line) for line in reqs.read_text(encoding="utf-8").splitlines() if line]
    print(f"[driver] 端点共收到 {len(records)} 次请求")
    for record in records:
        print(f"  --- 请求 {record['n']} stream={record['stream']} 校验错误={record['errors']}")
        for role in record["roles"]:
            print(
                f"      {role['role']:9s} tool_calls={role['tool_calls']} tool_call_id={role['tool_call_id']} content={role['content_head']!r}"
            )
    if records:
        Path("/tmp/repro-last-body.json").write_text(
            json.dumps(records[-1]["body"], ensure_ascii=False, indent=2), encoding="utf-8"
        )
    Path("/tmp/repro-log-copy.jsonl").write_text(log_path.read_text(encoding="utf-8"), encoding="utf-8")


if __name__ == "__main__":
    main()
