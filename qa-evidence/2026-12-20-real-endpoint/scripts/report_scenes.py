"""把两个宿主场景的 evidence JSON 压成逐条判决表。"""

from __future__ import annotations

import json
import sys


def frames_summary(stream: dict) -> dict:
    frames = stream.get("frames") or {}
    events = frames.get("events") or []
    ids = frames.get("ids") or []
    return {
        "http_status": stream.get("http_status"),
        "frame_count": frames.get("frames"),
        "durable_ids": [i for i in ids if i is not None],
        "ids_strictly_increasing": all(a < b for a, b in zip(ids, ids[1:]) if a and b),
        "event_types": sorted(set(events)),
        "has_delta": any(e in ("model/delta", "reasoning/delta", "assistant/chunk") for e in events),
        "last_frame": frames.get("last"),
        "killed": stream.get("killed", False),
    }


def load(path: str) -> dict:
    return json.load(open(path))


def report(path: str) -> None:
    data = load(path)
    print("#" * 30, data["branch"], data["commit"])
    print("health:", data.get("health"))
    print("parent:", data.get("parent_session_id"), "child:", data.get("child_session_id"))
    print("child_left_live_at_s:", data.get("child_left_live_at_s"))
    print("timeline:")
    for row in data.get("timeline", []):
        print("   ", row["children"], "parent:", [(p["status"], p["turns"]) for p in row["parent"]])
    print("live probes:")
    for probe in data.get("live_probes", []):
        print("   ", probe["kind"], probe["status"], json.dumps(probe["body"], ensure_ascii=False)[:200])
    pairs = data.get("turn_pairs") or []
    mismatches = [p for p in pairs if p["reported_turns"] != p["log_turns"]]
    print(f"turn pairs: {len(pairs)} 条，turns 不一致 {len(mismatches)} 条")
    for p in mismatches[:5]:
        print("     mismatch:", p)
    final = data.get("final", {})
    print("final child_detail:", json.dumps(final.get("child_detail"), ensure_ascii=False)[:400])
    print("final events_after_end:", json.dumps(final.get("child_events_after_end"), ensure_ascii=False)[:300])
    hist = final.get("child_history_after_end") or {}
    print("final history_after_end status:", hist.get("status"), "body_len:", len(str(hist.get("body"))))
    print("final child_log:", json.dumps(final.get("child_log"), ensure_ascii=False)[:400])
    listing = (final.get("list") or {}).get("sessions", [])
    child_id = data.get("child_session_id")
    occurrences = [entry for entry in listing if entry.get("session_id") == child_id]
    print("child entries in final list:", len(occurrences), occurrences)
    print("parent stream:", data.get("parent_stream"))
    ps = data.get("parent_sse_frames") or {}
    print("parent frames:", ps.get("frames"), "types:", sorted(set(ps.get("events") or [])))
    mixed = [
        frame for frame in (ps.get("raw") or [])
        if isinstance(frame, dict) and child_id and frame.get("data", {}).get("session_id") == child_id
    ]
    print("parent frames carrying child session_id:", len(mixed))
    for stream in data.get("child_streams", []):
        print("child stream", stream.get("name"), frames_summary(stream))
    print("parent log summary:")
    parent_log = data.get("parent_log") or {}
    print("   types:", parent_log.get("types"))
    print("   session_end:", parent_log.get("session_end"))
    for result in parent_log.get("subagent_results", []):
        print("   subagent receipt:", json.dumps(result.get("meta"), ensure_ascii=False)[:400])
        print("   content:", json.dumps(result.get("content"), ensure_ascii=False)[:400])
    print("session files:", data.get("parent_session_files"))
    print()


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        report(arg)
