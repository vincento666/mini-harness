"""真实端点宿主场景：父会话派子会话，观察运行中可见性、直播面、收尾收敛。

用法（在某个分支 worktree 内，用该 worktree 的 .venv/bin/python 跑）：
  python host_scene.py --out <evidence.json> --run-dir <dir> --mode {reg,vis} [--port N]

只读观察：不改产品代码、不写仓库；所有产物落在 --run-dir。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
TOKEN = "qa-host-token-" + "0" * 30


def now() -> float:
    return time.time()


class Runner:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.root = Path(args.root)
        self.run_dir = Path(args.run_dir)
        self.sessions = self.run_dir / "sessions"
        self.ws = self.run_dir / "ws"
        self.raw = self.run_dir / "raw"
        self.base = f"http://127.0.0.1:{args.port}"
        self.token = TOKEN
        self.log: list[str] = []
        self.evidence: dict[str, object] = {
            "mode": args.mode,
            "branch": args.branch,
            "commit": args.commit,
            "base_url": self.base,
            "provider": "openrouter",
            "model": args.model,
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
        self.host: subprocess.Popen[bytes] | None = None

    # ---------- 基础设施 ----------
    def say(self, message: str) -> None:
        line = f"[{time.strftime('%H:%M:%S')}] {message}"
        print(line, flush=True)
        self.log.append(line)

    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def curl(self, name: str, path: str, extra: list[str] | None = None) -> dict[str, object]:
        """一次性请求：返回 status / body（截断后）与落盘原文。"""
        url = f"{self.base}{path}"
        out = self.raw / f"{name}.out"
        args = [
            "curl",
            "-sS",
            "--max-time",
            "30",
            "-o",
            str(out),
            "-w",
            "%{http_code}",
            "-H",
            f"Authorization: Bearer {self.token}",
            *([] if extra is None else extra),
            url,
        ]
        done = subprocess.run(args, capture_output=True, text=True, timeout=60)
        status = int(done.stdout.strip() or 0)
        method = "POST" if extra and "-X" in extra else "GET"
        body = out.read_text(errors="replace") if out.exists() else ""
        parsed: object
        try:
            parsed = json.loads(body)
        except ValueError:
            parsed = body[:2000]
        if path != "/sessions" or status != 200:
            self.say(f"{method} {path} -> {status}")
        return {"status": status, "body": parsed}

    def start_stream(self, name: str, path: str) -> tuple[subprocess.Popen[bytes], Path, Path]:
        out = self.raw / f"{name}.sse"
        code = self.raw / f"{name}.code"
        proc = subprocess.Popen(
            [
                "curl",
                "-sS",
                "-N",
                "--max-time",
                str(self.args.stream_timeout),
                "-o",
                str(out),
                "-w",
                "%{http_code}",
                "-H",
                f"Authorization: Bearer {self.token}",
                f"{self.base}{path}",
            ],
            stdout=code.open("wb"),
            stderr=subprocess.DEVNULL,
        )
        return proc, out, code

    # ---------- 宿主 ----------
    def start_host(self, proxy: str) -> None:
        env = dict(os.environ)
        env["MINIHNS_HOST_TOKEN"] = self.token
        command = [
            str(self.root / ".venv/bin/minihns"),
            "host",
            "--port",
            str(self.args.port),
            "--session-dir",
            str(self.sessions),
            "--workspace",
            str(self.ws),
            "--allow-auto-approval",
            "--provider",
            "openrouter",
            "--model",
            self.args.model,
            "--proxy",
            proxy,
        ]
        self.evidence["host_command"] = " ".join(
            part if "proxy" not in part else "<proxy-url>" for part in command
        )
        self.host_log = (self.run_dir / "host.log").open("wb")
        self.host = subprocess.Popen(command, cwd=self.root, env=env,
                                     stdout=self.host_log, stderr=subprocess.STDOUT)
        deadline = now() + 60
        while now() < deadline:
            try:
                response = httpx.get(f"{self.base}/health", headers=self.headers(), timeout=2)
                if response.status_code == 200:
                    self.evidence["health"] = response.json()
                    self.say(f"host 就绪：{response.json()}")
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.3)
        raise RuntimeError("host 未在 60s 内就绪")

    # ---------- 观测 ----------
    def probe(self, session_id: str, name: str) -> dict[str, object]:
        return self.curl(name, f"/sessions/{session_id}")

    def read_child_log(self, child_id: str) -> dict[str, object]:
        path = self.sessions / f"{child_id}.jsonl"
        if not path.exists():
            return {"exists": False}
        records = []
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
        types = [record.get("type") for record in records]
        return {
            "exists": True,
            "lines": len(records),
            "last_seq": records[-1].get("seq") if records else -1,
            "turns": types.count("turn/start"),
            "steps": types.count("step/start"),
            "responses": types.count("model/response"),
            "types": types,
            "bytes": path.stat().st_size,
        }

    def run(self, proxy: str) -> None:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.raw.mkdir(parents=True, exist_ok=True)
        self.ws.mkdir(parents=True, exist_ok=True)
        self.sessions.mkdir(parents=True, exist_ok=True)
        for name in ("a.txt", "b.txt", "c.txt"):
            (self.ws / name).write_text(f"{name} 的内容：这是给子代理读的第 {name[0]} 个文件。\n")

        self.start_host(proxy)
        created = self.curl("create", "/sessions", ["-X", "POST", "-H",
                                                   "Content-Type: application/json",
                                                   "-d", "{}"])
        session_id = (created["body"] or {}).get("session_id")  # type: ignore[union-attr]
        if not session_id:
            raise RuntimeError(f"建会话失败：{created}")
        self.say(f"父会话 {session_id}")
        self.evidence["parent_session_id"] = session_id

        parent_proc, parent_sse, parent_code = self.start_stream(
            "parent", f"/sessions/{session_id}/events?from=0"
        )
        message = {
            "content": (
                "请必须调用 subagent 工具（不要自己直接读文件，也不要自己回答）：把任务"
                "「依次用 read 工具读取 a.txt、b.txt、c.txt 三个文件，每读完一个就用一句话"
                "写要点；最后用一句中文总结这三个文件」交给一个子会话执行。等子会话返回后，"
                "用一句话告诉我它说了什么。"
            )
        }
        posted = self.curl(
            "message",
            f"/sessions/{session_id}/messages",
            ["-X", "POST", "-H", "Content-Type: application/json",
             "-d", json.dumps(message, ensure_ascii=False)],
        )
        self.evidence["post_message_status"] = posted["status"]

        timeline: list[dict[str, object]] = []
        child_id: str | None = None
        child_streams: list[dict[str, object]] = []
        live_probes: list[dict[str, object]] = []
        turn_pairs: list[dict[str, object]] = []
        deadline = now() + self.args.scene_timeout
        last_key: object = None
        child_ended_at: float | None = None
        while now() < deadline:
            listing = self.curl("sessions", "/sessions")["body"]
            entries = listing.get("sessions", []) if isinstance(listing, dict) else []
            mine = [entry for entry in entries if entry.get("parent_session_id") == session_id]
            parents = [entry for entry in entries if entry.get("session_id") == session_id]
            key = (
                tuple(sorted((entry["session_id"], entry["status"], entry["turns"],
                              entry["last_seq"]) for entry in mine)),
                tuple((entry["status"], entry["turns"]) for entry in parents),
            )
            if key != last_key:
                snapshot = {
                    "at": round(now() - self.evidence.get("t0", now()), 2)
                    if isinstance(self.evidence.get("t0"), float) else None,
                    "children": mine,
                    "parent": parents,
                }
                timeline.append(snapshot)
                last_key = key
                self.say(f"列表变化：children={[ (c['session_id'], c['status'], c['turns'], c['last_seq']) for c in mine]}")

            if mine and child_id is None:
                child_id = mine[0]["session_id"]
                self.evidence["child_session_id"] = child_id
                self.say(f"发现运行中子会话 {child_id}")
                live = self.probe(child_id, "child_detail_running")
                live_probes.append({"kind": "detail_running", **live})
                # 运行中 /history/events 与 /projections 必须仍 404（边界）
                live_probes.append(
                    {"kind": "history_running",
                     **self.curl("child_history_running",
                                 f"/sessions/{child_id}/history/events?from=0")}
                )
                first, first_out, first_code = self.start_stream(
                    "child_live", f"/sessions/{child_id}/events?from=0"
                )
                child_streams.append({"name": "child_live", "proc": first,
                                      "out": first_out, "code": first_code})
                second, second_out, second_code = self.start_stream(
                    "child_snapshot", f"/sessions/{child_id}/events?snapshot=1&from=0"
                )
                child_streams.append({"name": "child_snapshot", "proc": second,
                                      "out": second_out, "code": second_code})
                self.evidence["t_child_seen"] = now()

            if child_id is not None and child_ended_at is None:
                current = next(
                    (entry for entry in mine if entry["session_id"] == child_id), None
                )
                if current is not None and current["status"] != "running":
                    child_ended_at = now()
                    self.say(f"子会话状态收敛为 {current['status']}（活登记表已移除）")
                    self.evidence["child_left_live_at_s"] = round(
                        child_ended_at - float(self.evidence["t_child_seen"]), 2
                    )
                    self.evidence["child_final_entry"] = current

            if mine:
                entry = mine[0]
                log_state = self.read_child_log(child_id or entry["session_id"])
                turn_pairs.append(
                    {"reported_turns": entry["turns"], "reported_last_seq": entry["last_seq"],
                     "log_turns": log_state.get("turns"),
                     "log_last_seq": log_state.get("last_seq"),
                     "child_status": entry["status"]}
                )
            if parents and parents[0]["status"] in ("ended", "idle") and (
                child_id is None or child_ended_at is not None
            ):
                self.say(f"父会话本轮回合结束（status={parents[0]['status']}）")
                break
            time.sleep(0.25)

        self.evidence["timeline"] = timeline
        self.evidence["live_probes"] = live_probes
        self.evidence["turn_pairs"] = turn_pairs

        # 等两条子流自然收口
        for stream in child_streams:
            try:
                stream["proc"].wait(timeout=90)  # type: ignore[union-attr]
            except subprocess.TimeoutExpired:
                stream["proc"].kill()  # type: ignore[union-attr]
                stream["killed"] = True
        for stream in child_streams:
            stream.pop("proc", None)
        # 父流是活流，只有会话本身收尾才会自然结束；观察点拿到后即可断开。
        try:
            parent_proc.wait(timeout=3)
            parent_natural = parent_proc.returncode == 0
        except subprocess.TimeoutExpired:
            parent_proc.terminate()
            try:
                parent_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                parent_proc.kill()
            parent_natural = False
        time.sleep(0.5)

        # 收尾之后的读面
        final: dict[str, object] = {}
        final["list"] = self.curl("sessions_final", "/sessions")["body"]
        if child_id:
            final["child_detail"] = self.probe(child_id, "child_detail_ended")
            final["child_events_after_end"] = self.curl(
                "child_events_after_end", f"/sessions/{child_id}/events?from=0"
            )
            final["child_history_after_end"] = self.curl(
                "child_history_after_end", f"/sessions/{child_id}/history/events?from=0"
            )
            final["child_log"] = self.read_child_log(child_id)
        self.evidence["final"] = final
        self.evidence["child_streams"] = child_streams
        self.evidence["parent_stream"] = {"out": str(parent_sse), "code_file": str(parent_code),
                                          "ended_naturally": parent_natural,
                                          "code": parent_code.read_text().strip()
                                          if parent_code.exists() else None}
        self.evidence["parent_session_files"] = sorted(
            path.name for path in self.sessions.glob("*.jsonl")
        )
        self.evidence["parent_log"] = self.analyse_parent_log(session_id)
        self.evidence["parent_sse_frames"] = self.analyse_sse(parent_sse)
        for stream in child_streams:
            stream["frames"] = self.analyse_sse(Path(stream["out"]))  # type: ignore[arg-type]
            stream["http_status"] = (
                Path(stream["code"]).read_text().strip()  # type: ignore[arg-type]
                if Path(stream["code"]).exists()  # type: ignore[arg-type]
                else None
            )
            stream.pop("code", None)
        self.evidence["child_log_final"] = (
            self.read_child_log(child_id) if child_id else None
        )

    # ---------- 解析 ----------
    def analyse_parent_log(self, session_id: str) -> dict[str, object]:
        path = self.sessions / f"{session_id}.jsonl"
        records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        results = [
            record for record in records
            if record.get("type") == "tool/result"
            and record.get("payload", {}).get("name") == "subagent"
        ]
        return {
            "records": len(records),
            "types": [record.get("type") for record in records],
            "subagent_results": [
                {
                    "content": record["payload"].get("content"),
                    "meta": record["payload"].get("meta"),
                }
                for record in results
            ],
            "session_end": next(
                (record.get("payload") for record in reversed(records)
                 if record.get("type") == "session/end"), None
            ),
        }

    @staticmethod
    def analyse_sse(path: Path) -> dict[str, object]:
        if not path.exists():
            return {"frames": 0, "missing": True}
        text = path.read_text(errors="replace")
        frames: list[dict[str, object]] = []
        for block in text.split("\n\n"):
            if not block.strip():
                continue
            event = None
            frame_id = None
            data = None
            for line in block.splitlines():
                if line.startswith("event: "):
                    event = line[len("event: "):]
                elif line.startswith("id: "):
                    frame_id = int(line[len("id: "):])
                elif line.startswith("data: "):
                    try:
                        data = json.loads(line[len("data: "):])
                    except ValueError:
                        data = line[len("data: "):]
            frames.append({"event": event, "id": frame_id, "data": data})
        return {
            "frames": len(frames),
            "events": [frame["event"] for frame in frames],
            "ids": [frame["id"] for frame in frames],
            "last": frames[-1] if frames else None,
        }

    def stop(self) -> None:
        if self.host is not None:
            self.host.terminate()
            try:
                self.host.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.host.kill()
        self.host_log.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--mode", choices=("reg", "vis"), required=True)
    parser.add_argument("--branch", default="")
    parser.add_argument("--commit", default="")
    parser.add_argument("--model", default="qwen/qwen4-35b-a3b")
    parser.add_argument("--scene-timeout", type=float, default=600)
    parser.add_argument("--stream-timeout", type=float, default=600)
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()

    if args.fresh and Path(args.run_dir).exists():
        shutil.rmtree(args.run_dir)
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if not proxy:
        print("missing HTTPS_PROXY", file=sys.stderr)
        return 2

    runner = Runner(args)
    runner.evidence["t0"] = now()
    failure = None
    try:
        runner.run(proxy)
    except Exception as error:  # noqa: BLE001 - 证据要留下失败原文
        failure = f"{type(error).__name__}: {error}"
        runner.say(f"场景异常：{failure}")
        runner.evidence["exception"] = failure
    finally:
        runner.stop()
        runner.evidence["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        runner.evidence["log"] = runner.log
        Path(args.out).write_text(
            json.dumps(runner.evidence, ensure_ascii=False, indent=2, default=str)
        )
        print(f"evidence -> {args.out}")
    return 1 if failure else 0


if __name__ == "__main__":
    sys.exit(main())
