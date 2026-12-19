import json
import pathlib
import shutil

OUT = pathlib.Path("/tmp/uat-collapse/sessions")
OUT.mkdir(parents=True, exist_ok=True)
WS = "/tmp/uat-collapse/ws"


def start(sid):
    return {
        "schema_version": 2,
        "type": "session/start",
        "session_id": sid,
        "seq": 0,
        "ts": "2026-12-19T00:00:00Z",
        "payload": {
            "entry": "chat",
            "workspace": WS,
            "provider": "mock",
            "model": "mock",
            "window": 128000,
            "reserve": 8192,
            "sandbox": "workspace-write",
            "approval": "auto",
            "tools": [],
            "goal_policy": "v2",
        },
    }


def rec(sid, seq, typ, ts, payload):
    return {
        "schema_version": 2,
        "type": typ,
        "session_id": sid,
        "seq": seq,
        "ts": ts,
        "payload": payload,
    }


def write(name, records):
    path = OUT / f"{name}.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n")
    print(path)


# 1) 已停止：ABORTED 收口，轮内本来有思考与工具行，收起后应当一条都不渲染。
sid = "ababababababababababababababab01"
write(
    sid,
    [
        start(sid),
        rec(sid, 1, "user/message", "2026-12-19T00:00:01Z", {"blocks": [{"type": "text", "text": "跑一个会取消的任务"}], "source": "user"}),
        rec(sid, 2, "turn/start", "2026-12-19T00:00:02Z", {"turn_id": "t1"}),
        rec(sid, 3, "model/request", "2026-12-19T00:00:03Z", {"step_id": "s1"}),
        rec(sid, 4, "assistant/chunk", "2026-12-19T00:00:04Z", {"step_id": "s1", "block_index": 0, "type": "block-start", "kind": "reasoning"}),
        rec(sid, 5, "assistant/chunk", "2026-12-19T00:00:04Z", {"step_id": "s1", "block_index": 0, "type": "reasoning-delta", "text": "先分析，再动手。"}),
        rec(sid, 6, "assistant/chunk", "2026-12-19T00:00:05Z", {"step_id": "s1", "block_index": 0, "type": "block-end"}),
        rec(sid, 7, "model/response", "2026-12-19T00:00:05Z", {"step_id": "s1", "blocks": [{"type": "reasoning", "text": "先分析，再动手。"}, {"type": "text", "text": "开始处理。"}]}),
        rec(sid, 8, "tool/call", "2026-12-19T00:00:06Z", {"step_id": "s1", "tool_call_id": "call-read", "name": "read", "arguments": {"file_path": "notes.txt"}}),
        rec(sid, 9, "tool/result", "2026-12-19T00:00:07Z", {"tool_call_id": "call-read", "outcome": "OK", "content": "alpha\nbeta\ngamma"}),
        rec(sid, 10, "turn/end", "2026-12-19T00:00:12Z", {"steps": 1, "tool_calls": 1, "stop_reason": "ABORTED"}),
        rec(sid, 11, "session/end", "2026-12-19T00:00:13Z", {}),
    ],
)

# 2) 工具增删计数 + 长 URL / 长无空格串：write 有 read 基线，应产出 +2 −1。
sid = "d00d0000000000000000000000000002"
long_url = "https://example.com/" + "b" * 220
long_token = "X" * 320
write(
    sid,
    [
        start(sid),
        rec(sid, 1, "user/message", "2026-12-19T00:01:01Z", {"blocks": [{"type": "text", "text": "读一下再改"}], "source": "user"}),
        rec(sid, 2, "turn/start", "2026-12-19T00:01:02Z", {"turn_id": "t1"}),
        rec(sid, 3, "model/request", "2026-12-19T00:01:03Z", {"step_id": "s1"}),
        rec(sid, 4, "assistant/chunk", "2026-12-19T00:01:04Z", {"step_id": "s1", "block_index": 0, "type": "block-start", "kind": "reasoning"}),
        rec(sid, 5, "assistant/chunk", "2026-12-19T00:01:04Z", {"step_id": "s1", "block_index": 0, "type": "reasoning-delta", "text": "先看 " + long_url + " 再改。"}),
        rec(sid, 6, "assistant/chunk", "2026-12-19T00:01:05Z", {"step_id": "s1", "block_index": 0, "type": "block-end"}),
        rec(sid, 7, "model/response", "2026-12-19T00:01:05Z", {"step_id": "s1", "blocks": [{"type": "reasoning", "text": "先看 " + long_url + " 再改。"}, {"type": "text", "text": "我先读再写。"}]}),
        rec(sid, 8, "tool/call", "2026-12-19T00:01:06Z", {"step_id": "s1", "tool_call_id": "call-read", "name": "read", "arguments": {"file_path": "notes.txt"}}),
        rec(sid, 9, "tool/result", "2026-12-19T00:01:07Z", {"tool_call_id": "call-read", "outcome": "OK", "content": "alpha\nbeta\ngamma"}),
        rec(sid, 10, "tool/call", "2026-12-19T00:01:08Z", {"step_id": "s1", "tool_call_id": "call-write", "name": "write", "arguments": {"file_path": "notes.txt", "content": "alpha\nBETA\ngamma\ndelta\n" + long_url + "\n"}}),
        rec(sid, 11, "tool/result", "2026-12-19T00:01:09Z", {"tool_call_id": "call-write", "outcome": "OK", "content": long_token}),
        rec(sid, 12, "model/response", "2026-12-19T00:01:10Z", {"step_id": "s1", "blocks": [{"type": "text", "text": "改好了。"}], "usage": {"input_tokens": 100, "cache_read_tokens": 0, "cache_write_tokens": 0, "output_tokens": 20}}),
        rec(sid, 13, "turn/end", "2026-12-19T00:01:15Z", {"steps": 1, "tool_calls": 2, "stop_reason": "MODEL_COMPLETED"}),
        rec(sid, 14, "session/end", "2026-12-19T00:01:16Z", {}),
    ],
)

# 3) 压缩行：沿用既有 012345 夹具（含 compaction/summary 与 error/context），只换 session id/workspace。
src = pathlib.Path("/tmp/verify-collapse/shell/e2e/fixtures/0123456789abcdef0123456789abcdef.jsonl")
sid_old = "0123456789abcdef0123456789abcdef"
sid = "c0c0c0c0c0c0c0c0c0c0c0c0c0c00003"
lines = []
for line in src.read_text().splitlines():
    obj = json.loads(line)
    obj["session_id"] = sid
    if obj["type"] == "session/start":
        obj["payload"]["workspace"] = WS
    lines.append(json.dumps(obj, ensure_ascii=False))
(OUT / f"{sid}.jsonl").write_text("\n".join(lines) + "\n")
print(OUT / f"{sid}.jsonl")

# 4) 长摘要：压缩摘要本身也要能在展开体里断行。
sid = "10a910a910a910a910a910a910a91004"
write(
    sid,
    [
        start(sid),
        rec(sid, 1, "user/message", "2026-12-19T00:02:01Z", {"blocks": [{"type": "text", "text": "压缩一下"}], "source": "user"}),
        rec(sid, 2, "turn/start", "2026-12-19T00:02:02Z", {"turn_id": "t1"}),
        rec(sid, 3, "model/request", "2026-12-19T00:02:03Z", {"step_id": "s1"}),
        rec(sid, 4, "compaction/summary", "2026-12-19T00:02:04Z", {"step_id": "cmp", "shadowed_range": {"start": 1, "end": 3}, "tokens_before": 5000, "tokens_after": 300, "summary": "摘要 " + long_url + " " + long_token}),
        rec(sid, 5, "model/response", "2026-12-19T00:02:05Z", {"step_id": "s1", "blocks": [{"type": "text", "text": "压缩完成。"}]}),
        rec(sid, 6, "turn/end", "2026-12-19T00:02:09Z", {"steps": 1, "tool_calls": 0, "stop_reason": "MODEL_COMPLETED"}),
        rec(sid, 7, "session/end", "2026-12-19T00:02:10Z", {}),
    ],
)
