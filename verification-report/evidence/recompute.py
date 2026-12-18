"""验收侧独立复算：每步 model/request → 该步首个 assistant/chunk 的墙钟差，
只对已定稿步（有 model/response 或 step/end）取样求均值。

不 import 仓库任何代码，只读 jsonl 事件日志。
"""
import json
import pathlib
import sys


def iso_ms(text: str) -> float:
    # 夹具时间都是 ...Z 的固定形状，这里按 ISO8601 UTC 解析成毫秒
    from datetime import datetime, timezone

    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(
        tzinfo=timezone.utc
    ).timestamp() * 1000 if "." in text else datetime.strptime(
        text, "%Y-%m-%dT%H:%M:%SZ"
    ).replace(tzinfo=timezone.utc).timestamp() * 1000


def recompute(path: pathlib.Path) -> dict:
    steps: dict[str, dict] = {}
    order: list[str] = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        payload = event.get("payload") or {}
        step_id = payload.get("step_id")
        if not isinstance(step_id, str):
            continue
        entry = steps.get(step_id)
        if entry is None:
            entry = {"request": None, "chunk": None, "final": False}
            steps[step_id] = entry
            order.append(step_id)
        kind = event["type"]
        if kind == "model/request":
            if entry["request"] is None:
                entry["request"] = iso_ms(event["ts"])
        elif kind == "assistant/chunk":
            if entry["chunk"] is None:
                entry["chunk"] = iso_ms(event["ts"])
        elif kind in ("model/response", "step/end"):
            entry["final"] = True

    samples = []
    excluded: list[tuple[str, str]] = []
    running = False
    for step_id in order:
        entry = steps[step_id]
        if not entry["final"]:
            running = True
            excluded.append((step_id, "未定稿"))
            continue
        if entry["request"] is None or entry["chunk"] is None:
            excluded.append((step_id, "缺一端"))
            continue
        diff = entry["chunk"] - entry["request"]
        if diff < 0:
            excluded.append((step_id, f"时钟回拨 {diff:.0f}ms"))
            continue
        samples.append(diff)
        excluded.append((step_id, f"计入 {diff:.0f}ms"))

    mean = sum(samples) / len(samples) if samples else None
    return {
        "file": path.name,
        "samples": samples,
        "mean_ms": round(mean) if mean is not None else None,
        "running": running,
        "steps": excluded,
    }


if __name__ == "__main__":
    root = pathlib.Path("/tmp/verify/synth/sessions")
    targets = sys.argv[1:] or sorted(p.name for p in root.glob("*.jsonl"))
    for name in targets:
        result = recompute(root / name)
        print(json.dumps(result, ensure_ascii=False))
