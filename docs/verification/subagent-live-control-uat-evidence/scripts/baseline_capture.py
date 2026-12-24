#!/usr/bin/env python3
"""U5 基线对照：在基线 worktree（4212ba8）上跑同一次普通委派，采集父 SSE 帧。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, "/tmp/c02-uat")

import uat_host as U  # noqa: E402


def main() -> int:
    host = U.Host("u5-baseline")
    try:
        fixture = U.f_normal(host.root / "normal.json")
        root = host.create(fixture)
        posted = host.post(root, "任务")
        records = host.wait_records(
            root,
            lambda items: any(item.get("type") == "turn/end" for item in items),
            timeout=90.0,
            what="基线正常委派收尾",
        )
        frames = host.frames(root)
        outcome = U.subagent_tool_result(records)
        payload = {
            "repo": str(U.REPO),
            "posted": posted.status_code,
            "health": host.wait_health(),
            "entry_keys": [sorted(item) for item in host.entries()],
            "frames": frames,
            "tool_result": outcome,
            "parent_types": U.types_of(records),
        }
        U.OUT.mkdir(parents=True, exist_ok=True)
        (U.OUT / "baseline.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (U.OUT / "baseline_frames.json").write_text(
            json.dumps(frames, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"基线帧 {len(frames)} 条，tool/result 键 {sorted(outcome or {})}")
        print("帧事件序列:", [frame["event"] for frame in frames])
        return 0
    finally:
        host.close()


if __name__ == "__main__":
    raise SystemExit(main())
