"""N1 取证：把「迟到取消落进无处理器窗口」量出来（windows 专属）。

两个模式，每个 ref 各跑一遍：

- ``spray``：照抄 1.6 判据的动作（提示符上送一次取消 → 关 stdin → 最多再连发 40 次，
  ``session/end`` 一落盘就停手），同时用 ``sitecustomize`` 给 CLI 的 SIGINT 处理器套一层，
  记下**每一次真正送达**的时间戳。据此数「``session/end`` 之后才送达的取消」有几发、晚了多少。
  这一模式按 CPU 数起几个忙循环，复现整跑时那种「收尾被拉长」的机器状态。
- ``window``：不靠连发赌时序——等 ``session/end`` 落盘，再等注入的慢 ``__del__`` 写下标记
  （那一刻在 ``_PySignal_Fini`` 之后），只送一次。用来证明「一发就够」。

用法：``python scripts/probe/ctrl_c_window.py <leg 树根> <spray|window> <轮数>``
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LEG = Path(sys.argv[1]).resolve()
MODE = sys.argv[2]
ROUNDS = int(sys.argv[3]) if len(sys.argv) > 3 else 10
NAME = os.environ.get("LEG_NAME", LEG.name)

sys.path.insert(0, str(LEG / "tests"))
os.environ["PYTHONPATH"] = os.pathsep.join(
    filter(None, [str(LEG / "src"), os.environ.get("PYTHONPATH")])
)

import cli_blackbox as bb  # noqa: E402

# sitecustomize：给 SIGINT 处理器套一层记时间戳；`SLEEP>0` 时再挂一个慢 `__del__`。
SITECUSTOMIZE = '''\
import os
import signal as _signal
import time as _time

_LOG = os.environ.get("MINIHNS_TEST_SIGNAL_LOG")
_orig = _signal.signal


def _wrap(handler):
    def inner(signum, frame):
        try:
            if _LOG:
                with open(_LOG, "a", encoding="utf-8") as sink:
                    sink.write("%.6f\\n" % _time.time())
        except Exception:
            pass
        return handler(signum, frame)

    return inner


def signal(signum, handler):
    if signum == getattr(_signal, "SIGINT", None) and callable(handler):
        return _orig(signum, _wrap(handler))
    return _orig(signum, handler)


_signal.signal = signal

_SLEEP = float(os.environ.get("MINIHNS_TEST_TEARDOWN_SLEEP") or 0)

if _SLEEP > 0:
    class _SlowTeardown:
        def __init__(self):
            self._open = open
            self._sleep = _time.sleep
            self._name = os.environ.get("MINIHNS_TEST_TEARDOWN_MARK")

        def __del__(self):
            try:
                with self._open(self._name, "w", encoding="utf-8") as sink:
                    sink.write("teardown")
                self._sleep(_SLEEP)
            except Exception:
                pass

    _KEEP = _SlowTeardown()
'''


def _logs(root: Path) -> list[Path]:
    folder = root / "sessions"
    return sorted(folder.glob("*.jsonl")) if folder.is_dir() else []


def _has_end(root: Path) -> bool:
    return any('"session/end"' in item.read_text(encoding="utf-8") for item in _logs(root))


def _receipts(path: Path) -> list[float]:
    if not path.exists():
        return []
    return [float(line) for line in path.read_text(encoding="utf-8").split() if line.strip()]


def _wait(until, process: subprocess.Popen[str], seconds: float) -> float | None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if until():
            return time.time()
        if process.poll() is not None:
            return time.time() if until() else None
        time.sleep(0.005)
    return None


def one_round(index: int) -> dict[str, object]:
    root = Path(tempfile.mkdtemp(prefix=f"n1-{MODE}-{index}-"))
    site = root / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
    receipt_log = root / "sigint.log"
    mark = root / "teardown.mark"
    os.environ["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(site), str(LEG / "src"), os.environ.get("PYTHONPATH")])
    )
    os.environ["MINIHNS_TEST_SIGNAL_LOG"] = str(receipt_log)
    os.environ["MINIHNS_TEST_TEARDOWN_MARK"] = str(mark)
    os.environ["MINIHNS_TEST_TEARDOWN_SLEEP"] = "1.0" if MODE == "window" else "0"

    fixture = root / "unused.json"
    fixture.write_text(
        json.dumps([{"content": "不该出现", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    process = bb._cli_console_process(
        "chat", "--fixture", str(fixture), cwd=root, keep_stdin_open=True
    )
    streams = bb._LiveStreams(process).start()
    streams.wait_for_stdout("> ", "提示符没打到管道里")

    sends = 1
    started = time.time()
    bb._send_ctrl_c(process.pid)
    assert process.stdin is not None
    process.stdin.close()
    ended_at: float | None = None
    mark_at: float | None = None
    last_send = started

    if MODE == "spray":
        for _ in range(40):
            if process.poll() is not None:
                break
            if _has_end(root):
                ended_at = time.time()
                break
            try:
                bb._send_ctrl_c(process.pid)
            except RuntimeError:
                break
            sends += 1
            last_send = time.time()
        if ended_at is None and _has_end(root):
            ended_at = time.time()
    else:
        ended_at = _wait(lambda: _has_end(root), process, 15.0)
        if ended_at is not None:
            mark_at = _wait(lambda: mark.exists(), process, 15.0)
        if mark_at is not None:
            bb._send_ctrl_c(process.pid)
            sends += 1
            last_send = time.time()

    returncode, out, err = streams.finish()
    died_at = time.time()
    receipts = _receipts(receipt_log)
    late = [item for item in receipts if ended_at is not None and item > ended_at]
    return {
        "rc": returncode,
        "sends": sends,
        "end": ended_at is not None,
        "mark": mark_at is not None,
        "receipts": receipts,
        "late": late,
        "max_late_ms": max((item - ended_at) * 1000.0 for item in late) if late else 0.0,
        "end_to_mark_ms": (mark_at - ended_at) * 1000.0 if ended_at and mark_at else None,
        "send_to_death_ms": (died_at - last_send) * 1000.0,
        "stderr": err[-200:],
        "stdout": out[-100:],
    }


def main() -> None:
    burners: list[subprocess.Popen[bytes]] = []
    if MODE == "spray":
        for _ in range(4):
            burners.append(
                subprocess.Popen([sys.executable, "-c", "while True: pass"])
            )
    rows = []
    time.sleep(0.5)
    try:
        for index in range(1, ROUNDS + 1):
            row = one_round(index)
            rows.append(row)
            print(
                f"[{NAME} {MODE} r{index}] rc={row['rc']} sends={row['sends']}"
                f" end={row['end']} mark={row['mark']} receipts={len(row['receipts'])}"
                f" late={len(row['late'])} max_late_ms={row['max_late_ms']:.1f}"
                f" end_to_mark_ms={row['end_to_mark_ms']}"
                f" send_to_death_ms={row['send_to_death_ms']:.1f}",
                flush=True,
            )
    finally:
        for burner in burners:
            burner.kill()
    reds = [row for row in rows if row["rc"] != 0]
    late_total = sum(len(row["late"]) for row in rows)
    deltas = [row["max_late_ms"] for row in rows if row["max_late_ms"]]
    print(
        f"RESULT {NAME} {MODE} rounds={len(rows)} reds={len(reds)}"
        f" late_events={late_total} rounds_with_late="
        f"{sum(1 for row in rows if row['late'])}"
        f" max_late_ms={max(deltas) if deltas else 0.0:.1f}"
        f" median_late_ms={statistics.median(deltas) if deltas else 0.0:.1f}"
        f" rc_values={sorted({row['rc'] for row in rows})}",
        flush=True,
    )
    for row in rows:
        if row["rc"] != 0:
            # windows 的管道默认 cp1252：只打转义后的 ASCII，别让取证脚本自己死在打印上。
            tail = row["stderr"].encode("unicode_escape").decode("ascii")
            print(f"  red-example rc={row['rc']} stderr={tail!r}", flush=True)
            break


if __name__ == "__main__":
    main()
