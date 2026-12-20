"""解析 1.3 回执证据：按 session/start 的 parent_session_id 分出父/子日志。"""

from __future__ import annotations

import glob
import json
import os
import sys

EXPECTED = {
    "receipt",
    "child_session_id",
    "status",
    "stop_reason",
    "turns",
    "steps",
    "duration_ms",
    "failure_code",
}


def load(path: str) -> list[dict]:
    return [json.loads(line) for line in open(path) if line.strip()]


def analyse(scene_dir: str) -> dict[str, object]:
    paths = sorted(glob.glob(os.path.join(scene_dir, "sessions", "*.jsonl")))
    out: dict[str, object] = {"scene_dir": scene_dir, "logs": []}
    for path in paths:
        records = load(path)
        start = next(r for r in records if r["type"] == "session/start")["payload"]
        role = "child" if start.get("parent_session_id") else "parent"
        tool_results = []
        for record in records:
            payload = record.get("payload", {})
            if record["type"] == "tool/result" and "subagent" in payload:
                receipt = payload["subagent"]
                content = str(payload.get("content") or "")
                tool_results.append(
                    {
                        "outcome": payload.get("outcome"),
                        "content": content,
                        "content_lines": content.split("\n"),
                        "receipt": receipt,
                        "receipt_keys": sorted(receipt) if isinstance(receipt, dict) else None,
                        "keys_exact": isinstance(receipt, dict) and set(receipt) == EXPECTED,
                    }
                )
            if record["type"] == "tool/call" and payload.get("name") == "subagent":
                tool_results.append({"call": payload.get("arguments")})
        out["logs"].append(
            {
                "path": path,
                "session_id": os.path.basename(path)[:-6],
                "role": role,
                "parent_session_id": start.get("parent_session_id"),
                "depth": start.get("depth"),
                "provider": start.get("provider"),
                "model": start.get("model"),
                "base_url": start.get("base_url"),
                "turn_starts": sum(1 for r in records if r["type"] == "turn/start"),
                "step_starts": sum(1 for r in records if r["type"] == "step/start"),
                "model_responses": sum(1 for r in records if r["type"] == "model/response"),
                "subagent": tool_results,
                "end": next(
                    (r["payload"] for r in reversed(records) if r["type"] == "session/end"), None
                ),
                "types": [r["type"] for r in records],
            }
        )
    parents = [log for log in out["logs"] if log["role"] == "parent"]  # type: ignore[index]
    children = [log for log in out["logs"] if log["role"] == "child"]  # type: ignore[index]
    out["parent"] = parents[0] if parents else None
    out["children"] = children
    return out


if __name__ == "__main__":
    print(json.dumps([analyse(path) for path in sys.argv[1:]], ensure_ascii=False, indent=2))
