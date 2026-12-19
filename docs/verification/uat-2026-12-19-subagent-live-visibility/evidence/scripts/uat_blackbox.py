"""独立 UAT 黑盒驱动：真跑 `minihns host`，自建客户端观测 U2/U3/U4/U6 与三件必查。

不复用实现者的测试文件与断言；只读 API 观测 + 子日志字节比对。
同一次运行里对同一个运行中子会话并发开两条流：
  A `?from=0`（拿整条帧集，判「没有 delta/chunk」）
  B `?snapshot=1`（判首帧 snapshot 与 status/last_seq）
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

ROOT = Path("/tmp/uat-run")
EVID = ROOT / "evidence"
VENV_CLI = Path("/tmp/uat-vis/.venv/bin/minihns")
TOKEN = "uat-vis-token-" + "z" * 24
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
CHILD_SLEEP = 20


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def sha(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def log_records(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def read_frames(response, sink: list[dict]) -> None:
    fields: dict[str, str] = {}
    t0 = time.monotonic()
    for raw in response.iter_lines():
        line = str(raw)
        if line == "":
            if fields:
                fields["t"] = round(time.monotonic() - t0, 3)
                sink.append(fields)
                fields = {}
            continue
        if line.startswith(":"):
            fields["comment"] = line
        elif line.startswith("id: "):
            fields["id"] = line[4:]
        elif line.startswith("event: "):
            fields["event"] = line[7:]
        elif line.startswith("data: "):
            fields["data"] = line[6:]
    if fields:
        fields["t"] = round(time.monotonic() - t0, 3)
        sink.append(fields)


def stream_in_thread(base: str, path: str, timeout: float = 120.0) -> tuple[dict, list[dict]]:
    """在后台线程开一条 SSE，返回（状态字典, 帧列表）；调用方负责在收尾后 join。"""
    status: dict[str, object] = {}
    frames: list[dict] = []

    def run() -> None:
        client = httpx.Client(trust_env=False, base_url=base, timeout=timeout)
        try:
            with client.stream("GET", path, headers=HEADERS) as response:
                status["code"] = response.status_code
                status["opened_at"] = round(time.monotonic(), 3)
                read_frames(response, frames)
                status["closed_at"] = round(time.monotonic(), 3)
        except Exception as error:  # noqa: BLE001 - 主动关流会抛，记下即可
            status["error"] = repr(error)
        finally:
            client.close()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return {"thread": thread, "status": status, "frames": frames}, frames


def main() -> int:
    EVID.mkdir(parents=True, exist_ok=True)
    state = ROOT / "state"
    subprocess.run(["rm", "-rf", str(state)], check=False)
    sessions = state / "sessions"
    workspace = state / "ws"
    sessions.mkdir(parents=True)
    workspace.mkdir(parents=True)

    fixture = state / "slow-child.json"
    entries = [
        {
            "content": "派一个子代理",
            "finish_reason": "tool_calls",
            "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "慢任务"}}],
        },
        {
            "content": "先跑一条慢命令",
            "finish_reason": "tool_calls",
            "tool_calls": [
                {
                    "id": "c2",
                    "name": "bash",
                    "arguments": {"command": f"sleep {CHILD_SLEEP}", "timeout_seconds": 40},
                }
            ],
        },
        {"content": "子会话的答案", "finish_reason": "stop"},
        {"content": "父结束", "finish_reason": "stop"},
    ]
    # 控制组：让 mock 也吐增量。根会话有 SessionStream → 应看到 model/delta 与 assistant/chunk；
    # 子会话没有 → 一条都不该有。否则「子会话没有 delta」是空判据。
    if os.environ.get("UAT_DELTAS") == "1":
        entries[1]["deltas"] = ["先跑", "一条慢命令"]
        entries[2]["deltas"] = ["子会话", "的答案"]
        entries[3]["deltas"] = ["父", "结束"]
    fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")

    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = TOKEN
    env.pop("MINIHNS_API_KEY", None)
    proc = subprocess.Popen(
        [
            str(VENV_CLI),
            "host",
            "--http",
            "--port",
            str(port),
            "--session-dir",
            str(sessions),
            "--workspace",
            str(workspace),
            "--provider",
            "mock",
            "--fixture",
            str(fixture),
            "--allow-auto-approval",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=(EVID / "host.stdout.txt").open("w"),
        stderr=subprocess.STDOUT,
        text=True,
    )
    r: dict[str, object] = {
        "port": port,
        "child_sleep_seconds": CHILD_SLEEP,
        "branch": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd="/tmp/uat-vis", capture_output=True, text=True
        ).stdout.strip(),
    }
    client = httpx.Client(trust_env=False, base_url=base, timeout=25.0)
    try:
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            try:
                health = client.get("/health")
                if health.status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.05)
        else:
            raise SystemExit("host 未就绪")
        r["health"] = health.json()

        created = client.post(
            "/sessions",
            headers=HEADERS,
            json={
                "workspace": str(workspace),
                "provider": "mock",
                "fixture": str(fixture),
                "approval": "auto",
            },
        )
        r["create_status"] = created.status_code
        root_id = created.json()["session_id"]
        r["root_id"] = root_id

        parent, parent_frames = stream_in_thread(base, f"/sessions/{root_id}/events?from=0")
        time.sleep(0.3)

        posted = client.post(
            f"/sessions/{root_id}/messages", headers=HEADERS, json={"content": "任务"}
        )
        r["post_message_status"] = posted.status_code

        # 等子条目出现（含 turns / last_seq 时间线）。
        timeline: list[dict] = []
        child_id: str | None = None
        t_start = time.monotonic()
        while time.monotonic() - t_start < 40:
            listing = client.get("/sessions", headers=HEADERS).json()["sessions"]
            entry = next((i for i in listing if i.get("parent_session_id") == root_id), None)
            if entry is not None:
                if child_id is None:
                    child_id = entry["session_id"]
                timeline.append(
                    {
                        "ms": round((time.monotonic() - t_start) * 1000, 1),
                        "turns": entry["turns"],
                        "last_seq": entry["last_seq"],
                        "status": entry["status"],
                        "created_at": entry["created_at"],
                    }
                )
                if entry["last_seq"] >= 3:
                    break
            time.sleep(0.03)
        r["child_id"] = child_id
        r["discovery_timeline"] = timeline
        if child_id is None:
            raise SystemExit("没有发现子会话")
        child_log = sessions / f"{child_id}.jsonl"

        # 运行中：详情 / 冻结面 / 边界。
        running_view = client.get(f"/sessions/{child_id}", headers=HEADERS)
        r["running_view"] = {"status": running_view.status_code, "body": running_view.json()}
        r["running_keys"] = sorted(running_view.json().keys())
        r["parent_status_while_child_running"] = client.get(
            f"/sessions/{root_id}", headers=HEADERS
        ).json()["status"]
        r["history_events_on_running_child"] = (
            client.get(f"/sessions/{child_id}/history/events?from=0", headers=HEADERS).status_code
        )
        proj = client.get(f"/sessions/{child_id}/projections/todos", headers=HEADERS)
        r["projection_on_running_child"] = {"status": proj.status_code, "body": proj.json()}
        unknown = client.get(f"/sessions/{'0' * 32}/events", headers=HEADERS)
        r["unknown_events"] = {"status": unknown.status_code, "body": unknown.json()}
        r["turn_starts_in_child_log_now"] = sum(
            1 for x in log_records(child_log) if x.get("type") == "turn/start"
        )

        # 两连流「不写」：子会话此刻阻塞在 sleep 里。
        before_hash, before_size = sha(child_log), child_log.stat().st_size
        for _ in range(2):
            with client.stream(
                "GET", f"/sessions/{child_id}/events?from=0", headers=HEADERS
            ) as s:
                code = s.status_code
                head = []
                for line in s.iter_lines():
                    if line == "":
                        if head:
                            break
                        continue
                    head.append(str(line))
            r.setdefault("double_connect", []).append({"status": code, "first_frame": head[:3]})
        after_hash, after_size = sha(child_log), child_log.stat().st_size
        r["log_bytes_unchanged_by_queries"] = {
            "before": before_hash,
            "after": after_hash,
            "before_size": before_size,
            "after_size": after_size,
            "equal": before_hash == after_hash and before_size == after_size,
        }

        # 并发两条流：A 无游标（整条帧集，含 seq 0）、B snapshot=1。
        full, full_frames = stream_in_thread(base, f"/sessions/{child_id}/events")
        snap, snap_frames = stream_in_thread(base, f"/sessions/{child_id}/events?snapshot=1")
        r["child_stream_A_from0_status"] = full["status"].get("code")
        r["child_stream_B_snapshot_status"] = snap["status"].get("code")
        full["thread"].join(timeout=120)
        snap["thread"].join(timeout=120)
        r["child_stream_A_from0"] = {
            "status": full["status"].get("code"),
            "duration_s": round(
                (full["status"].get("closed_at") or 0) - (full["status"].get("opened_at") or 0), 3
            ),
            "frames": full_frames,
        }
        r["child_stream_B_snapshot"] = {
            "status": snap["status"].get("code"),
            "duration_s": round(
                (snap["status"].get("closed_at") or 0) - (snap["status"].get("opened_at") or 0), 3
            ),
            "frames": snap_frames,
        }

        # 收尾后。
        r["t_after_stream_end_ms"] = round((time.monotonic() - t_start) * 1000, 1)
        ended_view = client.get(f"/sessions/{child_id}", headers=HEADERS)
        r["ended_view"] = {"status": ended_view.status_code, "body": ended_view.json()}
        after_events = client.get(f"/sessions/{child_id}/events?from=0", headers=HEADERS)
        r["events_after_end"] = {"status": after_events.status_code, "body": after_events.json()}
        r["t_events_404_ms"] = round((time.monotonic() - t_start) * 1000, 1)
        hist_frames: list[dict] = []
        with client.stream(
            "GET", f"/sessions/{child_id}/history/events?from=0", headers=HEADERS, timeout=30.0
        ) as s:
            r["history_after_end_status"] = s.status_code
            read_frames(s, hist_frames)
        r["history_frames"] = hist_frames
        records = log_records(child_log)
        r["child_log_records"] = len(records)
        r["child_log_types"] = [x.get("type") for x in records]
        r["child_log_turn_starts"] = sum(1 for x in records if x.get("type") == "turn/start")
        listing = client.get("/sessions", headers=HEADERS).json()["sessions"]
        same = [i for i in listing if i.get("session_id") == child_id]
        r["listing_after_end"] = same
        r["listing_duplicate_child_ids"] = len(same)
        r["child_log_sha_after_end"] = sha(child_log)

        # 父流：观测到父轮收尾后主动关（父会话回到 idle，流本身不会自己结束）。
        time.sleep(3.0)
        parent["thread"].join(timeout=20)
        r["parent_stream_status"] = parent["status"].get("code")
        r["parent_stream_error"] = parent["status"].get("error")
        r["parent_frames"] = parent_frames
        forwarded, mentions = [], []
        for frame in parent_frames:
            if "data" not in frame:
                continue
            record = json.loads(frame["data"])
            if record.get("session_id") == child_id:
                forwarded.append({"event": frame.get("event"), "seq": record.get("seq")})
            elif child_id in frame["data"]:
                mentions.append(
                    {"event": frame.get("event"), "type": record.get("type"), "seq": record.get("seq")}
                )
        r["parent_forwarded_child_records"] = forwarded
        r["parent_child_id_inside_payload"] = mentions

        # 机器判据：把三件必查与 U2/U3/U4/U6 逐条落成布尔值，避免事后口算。
        delta_types = {"model/delta", "reasoning/delta", "assistant/chunk"}
        full_events = [f.get("event") for f in full_frames]
        snap_events = [f.get("event") for f in snap_frames]
        durable = [
            json.loads(f["data"])
            for f in full_frames
            if "data" in f and f.get("event") not in (None, "snapshot", "stream/end")
        ]
        snap_first = next((f for f in snap_frames if f.get("event") == "snapshot"), None)
        snap_payload = json.loads(snap_first["data"]) if snap_first is not None else {}
        hist_events = [f.get("event") for f in r["history_frames"]]
        runs = [x for x in timeline if x["status"] == "running"]
        r["checks"] = {
            "A1_child_live_no_delta_or_chunk_frames": not (delta_types & set(full_events)),
            "A2_child_live_all_frames_are_durable": all(
                f.get("event") in (None, "stream/end") or "id" in f for f in full_frames
            ),
            "A3_child_live_id_equals_seq": all(
                int(f["id"]) == rec["seq"] for f in full_frames if "id" in f for rec in [json.loads(f["data"])]
            ),
            "A4_child_live_single_session_id": {rec["session_id"] for rec in durable} == {child_id},
            "A5_child_log_has_no_chunk_record": "assistant/chunk"
            not in [x.get("type") for x in records],
            "B1_snapshot_first_frame_has_no_id": bool(snap_frames)
            and snap_frames[0].get("event") == "snapshot"
            and "id" not in snap_frames[0],
            "B2_snapshot_status_running": snap_payload.get("status") == "running",
            "B3_snapshot_last_seq_matches_view": snap_payload.get("last_seq")
            == r["running_view"]["body"]["last_seq"],
            "B4_stream_end_last_frame": full_events[-1:] == ["stream/end"]
            and json.loads(full_frames[-1]["data"]).get("reason") == "session_ended",
            "B5_events_404_after_end": r["events_after_end"]["status"] == 404,
            "B6_history_reads_whole_log": hist_events[:-1] == [x.get("type") for x in records]
            and hist_events[-1:] == ["stream/end"],
            "B7_listing_ended_not_duplicated": len(same) == 1 and same[0]["status"] == "ended",
            "C1_turns_running_equals_log": r["running_view"]["body"]["turns"] == 1,
            "C2_turns_ended_equals_log": r["ended_view"]["body"]["turns"]
            == r["child_log_turn_starts"] == 1,
            "C3_turns_never_zeroed": r["ended_view"]["body"]["turns"] != 0,
            "C4_turns_grew_while_running": [x["turns"] for x in runs][:2] == [0, 1],
            "C5_created_at_stable": r["running_view"]["body"]["created_at"]
            == r["ended_view"]["body"]["created_at"],
            "C6_nine_keys": len(r["running_keys"]) == 9,
            "D1_query_does_not_write": r["log_bytes_unchanged_by_queries"]["equal"],
            "D2_history_and_projection_404_while_running": r["history_events_on_running_child"]
            == 404
            and r["projection_on_running_child"]["status"] == 404,
            "D3_unknown_id_404": r["unknown_events"]["status"] == 404,
            "E1_parent_forwards_no_child_record": forwarded == [],
            "E2_frozen_surface": r["health"]["protocol"] == 1
            and r["health"]["features"] == ["delta", "chunks"]
            and len(r["health"]["capabilities"]) == 5,
            "F1_protocol_still_1_after_children": client.get("/health").json()["protocol"] == 1,
            "G1_instrument_sees_delta_on_root": bool(
                {"model/delta", "assistant/chunk"} & set(f.get("event") for f in parent_frames)
            ),
            "G2_root_log_has_chunk_records": "assistant/chunk"
            in [json.loads(line).get("type") for line in child_log.parent.joinpath(
                f"{root_id}.jsonl"
            ).read_text(encoding="utf-8").splitlines() if line.strip()],
            "G3_child_log_has_no_chunk_records": "assistant/chunk"
            not in [x.get("type") for x in records],
        }
    finally:
        client.close()
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
        r["host_exit_code"] = proc.returncode

    (EVID / f"blackbox{'-deltas' if os.environ.get('UAT_DELTAS') == '1' else ''}.json").write_text(
        json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    child_id = r.get("child_id")
    summary = {
        key: value
        for key, value in r.items()
        if key not in ("child_stream_A_from0", "child_stream_B_snapshot", "parent_frames", "history_frames")
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2)[:6000])
    if child_id is None:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
