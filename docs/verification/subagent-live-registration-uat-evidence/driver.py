"""独立 UAT 驱动：只经真实 CLI 子进程 + 真 HTTP 驱动 host，不 import 产品代码、不跑仓库测试。

用法：python driver.py S1|S2|S3|S4 <out.json>
每场自己起一台 host、一个干净 session-dir / workspace，跑完收掉进程。
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

REPO = Path("/workspace/uat-24040a3d")
PY = REPO / ".venv" / "bin" / "python"
TOKEN = "uat-evidence-token-" + "y" * 32
NINE = {
    "session_id",
    "title",
    "status",
    "workspace",
    "created_at",
    "last_seq",
    "turns",
    "parent_session_id",
    "depth",
}


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def write_fixture(path: Path, sleep_seconds: int, task: str) -> Path:
    path.write_text(
        json.dumps(
            [
                {
                    "content": "派一个子代理",
                    "finish_reason": "tool_calls",
                    "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": task}}],
                },
                {
                    "content": "先跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c2",
                            "name": "bash",
                            "arguments": {
                                "command": f"sleep {sleep_seconds}",
                                "timeout_seconds": sleep_seconds + 15,
                            },
                        }
                    ],
                },
                {"content": "子会话的答案", "finish_reason": "stop"},
                {"content": "父结束", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return path


class Host:
    def __init__(self, root: Path, fixture: Path) -> None:
        self.root = root
        self.session_dir = root / "sessions"
        self.workspace = root / "ws"
        self.home = root / "home"
        for path in (self.session_dir, self.workspace, self.home):
            path.mkdir(parents=True, exist_ok=True)
        self.port = free_port()
        self.fixture = fixture
        env = dict(os.environ)
        env["MINIHNS_HOST_TOKEN"] = TOKEN
        env["MINIHNS_HOME"] = str(self.home)
        self.env = env
        self.cmd = [
            str(PY), "-m", "mini_harness.cli.main",
            "host", "--http", "--host", "127.0.0.1", "--port", str(self.port),
            "--provider", "mock", "--fixture", str(fixture),
            "--session-dir", str(self.session_dir), "--workspace", str(self.workspace),
            "--allow-auto-approval",
        ]
        self.proc: subprocess.Popen[str] | None = None
        self.stderr_path = root / "host.stderr.log"

    def start(self) -> None:
        self.err = self.stderr_path.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(
            self.cmd, cwd=str(self.root), stdout=subprocess.PIPE, env=self.env,
            stderr=self.err, text=True, encoding="utf-8", stdin=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 40
        with httpx.Client(trust_env=False, timeout=0.5) as probe:
            while time.monotonic() < deadline:
                try:
                    probe.get(f"http://127.0.0.1:{self.port}/health")
                    return
                except httpx.HTTPError:
                    time.sleep(0.05)
        raise RuntimeError("host 未在超时内响应 /health")

    def stop(self) -> int:
        if self.proc is None:
            return -1
        if self.proc.poll() is None:
            self.proc.terminate()
        try:
            code = self.proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            code = self.proc.wait(timeout=10)
        self.err.close()
        return code

    def client(self) -> httpx.Client:
        return httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{self.port}", timeout=20.0)


def hdr() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


def create_session(c: httpx.Client, ws: Path, fixture: Path) -> tuple[int, dict[str, Any]]:
    r = c.post(
        "/sessions",
        headers=hdr(),
        json={"workspace": str(ws), "provider": "mock", "fixture": str(fixture), "approval": "auto"},
    )
    return r.status_code, r.json()


def list_sessions(c: httpx.Client) -> list[dict[str, Any]]:
    return list(c.get("/sessions", headers=hdr()).json()["sessions"])


def detail(c: httpx.Client, sid: str) -> tuple[int, dict[str, Any]]:
    r = c.get(f"/sessions/{sid}", headers=hdr())
    return r.status_code, r.json()


def post_message(c: httpx.Client, sid: str, text: str) -> tuple[int, dict[str, Any]]:
    r = c.post(f"/sessions/{sid}/messages", headers=hdr(), json={"content": text})
    return r.status_code, r.json()


def wait_child(
    c: httpx.Client, parent: str, status: str = "running", timeout: float = 40.0
) -> tuple[dict[str, Any] | None, float]:
    started = time.monotonic()
    deadline = started + timeout
    while time.monotonic() < deadline:
        for item in list_sessions(c):
            if item.get("parent_session_id") == parent and item.get("status") == status:
                return item, time.monotonic() - started
        time.sleep(0.02)
    return None, time.monotonic() - started


def wait_idle(c: httpx.Client, sid: str, timeout: float = 60.0) -> str:
    deadline = time.monotonic() + timeout
    last = "?"
    while time.monotonic() < deadline:
        _, body = detail(c, sid)
        last = str(body.get("status"))
        if last == "idle":
            return last
        time.sleep(0.05)
    return last


def child_log_tail(host: Host, sid: str) -> list[dict[str, Any]]:
    path = host.session_dir / f"{sid}.jsonl"
    if not path.is_file():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            records.append({"__unparsable__": line})
    return records


def run_s1(out: Path) -> dict[str, Any]:
    root = out / "s1"
    fixture = write_fixture(out / "fixture-s1.json", 8, "把仓库里的慢接口重命名")
    host = Host(root, fixture)
    ev: dict[str, Any] = {"session": "S1", "commands": {"host": host.cmd}}
    try:
        host.start()
        with host.client() as c:
            ev["health"] = c.get("/health").json()
            code, created = create_session(c, host.workspace, fixture)
            ev["create"] = {"status": code, "body": created}
            parent = created["session_id"]
            ev["list_before"] = list_sessions(c)
            ev["post_message"] = post_message(c, parent, "任务")[0]
            child, delay = wait_child(c, parent)
            ev["child_first_seen"] = child
            ev["child_first_seen_after_seconds"] = round(delay, 3)
            ev["parent_status_at_first_seen"] = detail(c, parent)[1].get("status")
            ev["list_at_first_seen"] = list_sessions(c)
            if child:
                cid = child["session_id"]
                ev["detail_while_running"] = detail(c, cid)[1]
                ev["child_log_existed_at_first_seen"] = (
                    host.session_dir / f"{cid}.jsonl"
                ).is_file()
                ev["child_log_records_at_first_seen"] = [
                    rec.get("type") for rec in child_log_tail(host, cid)
                ]
                # 收尾后再采一次，供 S2 的判据（S1 只判运行中可见）
                ev["parent_final_status"] = wait_idle(c, parent)
                ev["list_after"] = list_sessions(c)
                ev["detail_after"] = detail(c, cid)[1]
            ev["stdout_head"] = host.proc.stdout.read(0) if host.proc and host.proc.stdout else ""
    finally:
        ev["host_exit"] = host.stop()
        ev["host_stderr"] = host.stderr_path.read_text(encoding="utf-8")[-4000:]
    return ev


def run_s2(out: Path) -> dict[str, Any]:
    root = out / "s2"
    fixture = write_fixture(out / "fixture-s2.json", 5, "第二个子任务：整理日志")
    host = Host(root, fixture)
    ev: dict[str, Any] = {"session": "S2", "commands": {"host": host.cmd}}
    try:
        host.start()
        with host.client() as c:
            code, created = create_session(c, host.workspace, fixture)
            ev["create"] = {"status": code, "body": created}
            parent = created["session_id"]
            ev["post_message"] = post_message(c, parent, "任务")[0]
            child, _ = wait_child(c, parent)
            ev["child_seen_running"] = child
            ev["parent_final_status"] = wait_idle(c, parent)
            listed = list_sessions(c)
            ev["list_after"] = listed
            if child:
                cid = child["session_id"]
                matches = [item for item in listed if item["session_id"] == cid]
                ev["same_id_count_after"] = len(matches)
                ev["entry_after"] = matches[0] if matches else None
                status, det = detail(c, cid)
                ev["detail_status"] = status
                ev["detail_after"] = det
                if matches:
                    ev["field_diff_list_vs_detail"] = {
                        key: [matches[0].get(key), det.get(key)]
                        for key in set(matches[0]) | set(det)
                        if matches[0].get(key) != det.get(key)
                    }
                    ev["list_keys"] = sorted(matches[0])
                    ev["detail_keys"] = sorted(det)
                first = det.get("last_seq")
                time.sleep(1.5)
                second = detail(c, cid)[1].get("last_seq")
                ev["last_seq_samples"] = [first, second]
                ev["last_seq_and_1s_later_equal"] = first == second
                ev["log_tail"] = [
                    {"type": rec.get("type"), "payload": rec.get("payload")}
                    for rec in child_log_tail(host, cid)[-3:]
                ]
                ev["nine_key_shape_detail"] = sorted(det) == sorted(NINE)
                ev["nine_key_shape_list"] = sorted(matches[0]) == sorted(NINE) if matches else None
    finally:
        ev["host_exit"] = host.stop()
        ev["host_stderr"] = host.stderr_path.read_text(encoding="utf-8")[-4000:]
    return ev


def run_s3(out: Path) -> dict[str, Any]:
    root = out / "s3"
    fixture = write_fixture(out / "fixture-s3.json", 20, "四个并发的慢子任务")
    host = Host(root, fixture)
    ev: dict[str, Any] = {"session": "S3", "commands": {"host": host.cmd}}
    try:
        host.start()
        with host.client() as c:
            ev["health_before"] = c.get("/health").json()
            roots = []
            for index in range(4):
                code, created = create_session(c, host.workspace, fixture)
                roots.append({"index": index, "status": code, "session_id": created.get("session_id")})
            ev["roots"] = roots
            ev["post_messages"] = [
                {"session_id": item["session_id"], "status": post_message(c, str(item["session_id"]), "任务")[0]}
                for item in roots
            ]
            deadline = time.monotonic() + 60
            running: list[dict[str, Any]] = []
            while time.monotonic() < deadline:
                entries = list_sessions(c)
                running = [e for e in entries if e.get("status") == "running" and e.get("depth") == 1]
                if len({e["parent_session_id"] for e in running}) >= 4:
                    break
                time.sleep(0.05)
            ev["running_children"] = running
            ev["distinct_parents_with_running_child"] = len(
                {e.get("parent_session_id") for e in running}
            )
            entries = list_sessions(c)
            ev["list_count"] = len(entries)
            ev["list_entries_compact"] = [
                {
                    "session_id": e["session_id"],
                    "status": e["status"],
                    "depth": e["depth"],
                    "parent_session_id": e["parent_session_id"],
                    "title": e["title"],
                    "last_seq": e["last_seq"],
                    "turns": e["turns"],
                }
                for e in entries
            ]
            ev["health_during"] = c.get("/health").json()
            fifth = c.post(
                "/sessions",
                headers=hdr(),
                json={
                    "workspace": str(host.workspace),
                    "provider": "mock",
                    "fixture": str(fixture),
                    "approval": "auto",
                },
            )
            ev["fifth_create"] = {"status": fifth.status_code, "body": fifth.json()}
            ev["health_after"] = c.get("/health").json()
            ev["parent_final_status"] = [wait_idle(c, str(item["session_id"]), 90) for item in roots]
    finally:
        ev["host_exit"] = host.stop()
        ev["host_stderr"] = host.stderr_path.read_text(encoding="utf-8")[-4000:]
    return ev


def run_s4(out: Path) -> dict[str, Any]:
    root = out / "s4"
    fixture = write_fixture(out / "fixture-s4.json", 30, "会被父取消的子任务")
    host = Host(root, fixture)
    ev: dict[str, Any] = {"session": "S4", "commands": {"host": host.cmd}}
    try:
        host.start()
        with host.client() as c:
            code, created = create_session(c, host.workspace, fixture)
            ev["create"] = {"status": code, "body": created}
            parent = created["session_id"]
            ev["post_message"] = post_message(c, parent, "任务")[0]
            child, delay = wait_child(c, parent, timeout=40)
            ev["child_while_running"] = child
            ev["child_first_seen_after_seconds"] = round(delay, 3)
            if child:
                cid = child["session_id"]
                ev["child_last_seq_before_cancel"] = detail(c, cid)[1].get("last_seq")
                cancel = c.post(f"/sessions/{parent}/cancel", headers=hdr())
                ev["cancel"] = {"status": cancel.status_code, "body": cancel.json()}
                ev["parent_final_status"] = wait_idle(c, parent)
                entries = list_sessions(c)
                ev["list_after_cancel"] = entries
                matches = [e for e in entries if e["session_id"] == cid]
                ev["same_id_count"] = len(matches)
                ev["child_entry_after_cancel"] = matches[0] if matches else None
                ev["running_entries_after_cancel"] = [
                    e for e in entries if e.get("status") == "running"
                ]
                records = child_log_tail(host, cid)
                ev["child_log_types"] = [rec.get("type") for rec in records]
                ev["child_log_tail_record"] = records[-1] if records else None
                ev["detail_after_cancel"] = detail(c, cid)[1]
    finally:
        ev["host_exit"] = host.stop()
        ev["host_stderr"] = host.stderr_path.read_text(encoding="utf-8")[-4000:]
    return ev


def main() -> int:
    which = sys.argv[1]
    out = Path(sys.argv[2]).parent
    out.mkdir(parents=True, exist_ok=True)
    runner = {"S1": run_s1, "S2": run_s2, "S3": run_s3, "S4": run_s4}[which]
    evidence = runner(out)
    Path(sys.argv[2]).write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "wrote": sys.argv[2]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
