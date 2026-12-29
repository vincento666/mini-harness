#!/usr/bin/env python3
"""C-02 subagent-live-control 独立 UAT 驱动（真实 host 子进程 + HTTP 黑盒）。

执行者与判决者都不是实现者：本脚本不 import 仓库测试代码，只按
`docs/verification/subagent-live-control-uat.md` 的 U1-U6 观测面取值。
产物：<out>/result.json 与各场景原始日志目录。
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Any

import httpx

REPO = Path(os.environ.get("UAT_REPO", "/workspace/mini-harness-jvxoojg1"))
WORK = Path(os.environ.get("UAT_WORK", "/tmp/c02-uat"))
OUT = WORK / "out"
TOKEN = "uat-" + secrets.token_hex(16)


# ---------------------------------------------------------------- 基础设施


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def host_env() -> dict[str, str]:
    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = TOKEN
    env["UV_LINK_MODE"] = "copy"
    # harness 不读环境代理；清楚掉避免 uv/http 层意外走代理。
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        env.pop(name, None)
    return env


class Host:
    def __init__(self, name: str, extra: tuple[str, ...] = ()) -> None:
        self.name = name
        self.root = WORK / name
        if self.root.exists():
            shutil.rmtree(self.root)
        self.sessions = self.root / "sessions"
        self.workspace = self.root / "ws"
        self.sessions.mkdir(parents=True)
        self.workspace.mkdir(parents=True)
        self.port = free_port()
        self.log = (self.root / "host.log").open("w", encoding="utf-8")
        self.process = subprocess.Popen(
            [
                "uv",
                "run",
                "--frozen",
                "minihns",
                "host",
                "--http",
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
                "--session-dir",
                str(self.sessions),
                "--workspace",
                str(self.workspace),
                "--allow-auto-approval",
                *extra,
            ],
            cwd=REPO,
            env=host_env(),
            stdout=self.log,
            stderr=subprocess.STDOUT,
        )
        self.client = httpx.Client(trust_env=False, base_url=self.base, timeout=30.0)
        self.wait_health()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {TOKEN}"}

    def wait_health(self, timeout: float = 60.0) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                response = httpx.get(f"{self.base}/health", trust_env=False, timeout=0.5)
                if response.status_code == 200:
                    return dict(response.json())
            except httpx.HTTPError:
                pass
            if self.process.poll() is not None:
                raise RuntimeError(f"host 提前退出：{(self.root / 'host.log').read_text()}")
            time.sleep(0.05)
        raise RuntimeError("host 没有在超时内响应 /health")

    def create(self, fixture: Path, **overrides: Any) -> str:
        body = {
            "workspace": str(self.workspace),
            "provider": "mock",
            "fixture": str(fixture),
            "approval": "auto",
            **overrides,
        }
        response = self.client.post("/sessions", headers=self.headers(), json=body)
        if response.status_code != 201:
            raise RuntimeError(f"建会话失败：{response.status_code} {response.text}")
        return str(response.json()["session_id"])

    def entries(self) -> list[dict[str, Any]]:
        response = self.client.get("/sessions", headers=self.headers())
        response.raise_for_status()
        return list(response.json()["sessions"])

    def view(self, session_id: str) -> dict[str, Any]:
        response = self.client.get(f"/sessions/{session_id}", headers=self.headers())
        response.raise_for_status()
        return dict(response.json())

    def records(self, session_id: str) -> list[dict[str, Any]]:
        path = self.sessions / f"{session_id}.jsonl"
        if not path.is_file():
            return []
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def wait_records(
        self, session_id: str, predicate: Any, timeout: float = 40.0, what: str = ""
    ) -> list[dict[str, Any]]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            records = self.records(session_id)
            if predicate(records):
                return records
            time.sleep(0.05)
        raise TimeoutError(f"{what or session_id} 没有在 {timeout}s 内满足条件")

    def wait_child(self, parent: str, timeout: float = 30.0, count: int = 1) -> list[dict[str, Any]]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            found = [
                item
                for item in self.entries()
                if item.get("parent_session_id") == parent and item.get("status") == "running"
            ]
            if len(found) >= count:
                return found
            time.sleep(0.05)
        raise TimeoutError(f"父会话 {parent} 名下没有出现 {count} 个运行中的子会话")

    def post(self, session_id: str, content: str) -> httpx.Response:
        return self.client.post(
            f"/sessions/{session_id}/messages", headers=self.headers(), json={"content": content}
        )

    def cancel(self, session_id: str) -> httpx.Response:
        return self.client.post(f"/sessions/{session_id}/cancel", headers=self.headers())

    def frames(
        self, session_id: str, stop_event: str = "turn/end", timeout: float = 30.0
    ) -> list[dict[str, Any]]:
        """从 seq 0 重放 durable 帧，读到 `stop_event` / `stream/end` 为止。

        会话未结束时服务端会一直挂着这条流（心跳），所以必须按事件收尾而不是等 EOF。
        """
        frames: list[dict[str, Any]] = []
        fields: dict[str, str] = {}
        deadline = time.monotonic() + timeout
        with self.client.stream(
            "GET", f"/sessions/{session_id}/events", headers=self.headers(), timeout=timeout
        ) as response:
            if response.status_code != 200:
                raise RuntimeError(f"SSE 失败：{response.status_code}")
            for line in response.iter_lines():
                if time.monotonic() > deadline:
                    break
                if line == "":
                    if fields:
                        frame = _frame(fields)
                        fields = {}
                        if frame["event"] is None and frame["data"] == "":
                            continue
                        frames.append(frame)
                        if frame["event"] in (stop_event, "stream/end"):
                            return frames
                    continue
                name, _, value = line.partition(":")
                fields[name] = value.removeprefix(" ")
        if fields:
            frames.append(_frame(fields))
        return frames

    def close(self) -> None:
        self.client.close()
        if self.process.poll() is None:
            self.process.terminate()
        try:
            self.process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=10)
        self.log.close()


def _frame(fields: dict[str, str]) -> dict[str, Any]:
    data = fields.get("data", "")
    try:
        parsed = json.loads(data)
    except json.JSONDecodeError:
        parsed = data
    return {"id": fields.get("id"), "event": fields.get("event"), "data": parsed}


def fixture(path: Path, entries: list[dict[str, Any]]) -> Path:
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


class Scenario:
    def __init__(self, name: str) -> None:
        self.name = name
        self.checks: list[dict[str, Any]] = []
        self.notes: dict[str, Any] = {}

    def check(self, item: str, expected: str, actual: Any, ok: bool) -> None:
        self.checks.append(
            {"item": item, "expected": expected, "actual": actual, "ok": bool(ok)}
        )

    def note(self, key: str, value: Any) -> None:
        self.notes[key] = value

    def as_dict(self) -> dict[str, Any]:
        failed = [check for check in self.checks if not check["ok"]]
        return {
            "scenario": self.name,
            "checks": self.checks,
            "notes": self.notes,
            "verdict": "PASS" if not failed else "ISSUES",
            "failed": [check["item"] for check in failed],
        }


def types_of(records: list[dict[str, Any]]) -> list[str]:
    return [str(record.get("type")) for record in records]


def subagent_tool_result(records: list[dict[str, Any]]) -> dict[str, Any] | None:
    calls = {}
    for record in records:
        if record.get("type") == "tool/call":
            calls[str(record["payload"].get("tool_call_id"))] = str(
                record["payload"].get("name")
            )
    for record in records:
        if record.get("type") == "tool/result":
            call_id = str(record["payload"].get("tool_call_id"))
            if calls.get(call_id) == "subagent":
                return dict(record["payload"])
    return None


# ---------------------------------------------------------------- 夹具


def f_single_child(path: Path, sleep_seconds: int = 30) -> Path:
    """U1-U4：父派一个子会话，子跑慢命令；取消有足够窗口。"""
    return fixture(
        path,
        [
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
                        "arguments": {
                            "command": f"sleep {sleep_seconds}",
                            "timeout_seconds": sleep_seconds + 10,
                        },
                    }
                ],
            },
            {"content": "父结束", "finish_reason": "stop"},
            {"content": "父再来一轮", "finish_reason": "stop"},
        ],
    )


def f_normal(path: Path) -> Path:
    """U5：不碰取消，一次正常委派。"""
    return fixture(
        path,
        [
            {
                "content": "派一个子代理",
                "finish_reason": "tool_calls",
                "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "子任务"}}],
            },
            {"content": "子会话的答案", "finish_reason": "stop"},
            {"content": "父结束", "finish_reason": "stop"},
        ],
    )


def f_parallel(path: Path, sleep_seconds: int = 12) -> Path:
    """U6：同批两个 subagent 调用，两个子会话各跑一条慢命令。"""
    return fixture(
        path,
        [
            {
                "content": "派两个子代理",
                "finish_reason": "tool_calls",
                "tool_calls": [
                    {"id": "c1", "name": "subagent", "arguments": {"task": "慢任务甲"}},
                    {"id": "c2", "name": "subagent", "arguments": {"task": "慢任务乙"}},
                ],
            },
            {
                "content": "甲先跑一条慢命令",
                "finish_reason": "tool_calls",
                "tool_calls": [
                    {
                        "id": "a1",
                        "name": "bash",
                        "arguments": {
                            "command": f"sleep {sleep_seconds}",
                            "timeout_seconds": sleep_seconds + 10,
                        },
                    }
                ],
            },
            {
                "content": "乙先跑一条慢命令",
                "finish_reason": "tool_calls",
                "tool_calls": [
                    {
                        "id": "b1",
                        "name": "bash",
                        "arguments": {
                            "command": f"sleep {sleep_seconds}",
                            "timeout_seconds": sleep_seconds + 10,
                        },
                    }
                ],
            },
            {"content": "子会话甲收尾", "finish_reason": "stop"},
            {"content": "子会话乙收尾", "finish_reason": "stop"},
            {"content": "父结束", "finish_reason": "stop"},
        ],
    )


# ---------------------------------------------------------------- 场景


def u1_u2_u3(scenario: Scenario) -> None:
    """U1 取消运行中子 / U2 父轮与父结果 / U3 三态与不写记录（同一宿主串起来）。"""
    host = Host("u1u2u3")
    try:
        fpath = f_single_child(host.root / "single.json")
        root = host.create(fpath)

        # 父会话先做一个空闲根取消（U3 的第一态），必须在派发之前取。
        idle_before = host.view(root)["last_seq"]
        idle = host.cancel(root)
        idle_after = host.view(root)["last_seq"]
        scenario.check(
            "U3 空闲根 cancel",
            "200 + {'cancelled': false}",
            f"{idle.status_code} {idle.text}",
            idle.status_code == 200 and idle.json() == {"cancelled": False},
        )
        scenario.check(
            "U3 空闲根 last_seq", "不变", f"{idle_before} -> {idle_after}", idle_before == idle_after
        )

        posted = host.post(root, "任务")
        scenario.check("父 POST /messages", "202", str(posted.status_code), posted.status_code == 202)
        child = host.wait_child(root)[0]
        child_id = str(child["session_id"])
        child_log = host.sessions / f"{child_id}.jsonl"
        scenario.note("parent", root)
        scenario.note("child", child_id)
        scenario.note("child_entry_keys", sorted(child))

        # U1：运行中取消。
        first = host.cancel(child_id)
        scenario.check(
            "U1 cancel 响应",
            "202 + 恰为 {'cancelled': true}",
            f"{first.status_code} {first.text}",
            first.status_code == 202 and first.json() == {"cancelled": True},
        )
        immediate = host.records(child_id)
        scenario.note("child_log_at_202", types_of(immediate))
        scenario.check(
            "U1 接受即返回（202 时子日志未闭合）",
            "最后一条不是 session/end",
            types_of(immediate)[-3:],
            bool(immediate) and immediate[-1].get("type") != "session/end",
        )

        closed = host.wait_records(
            child_id,
            lambda records: bool(records) and records[-1].get("type") == "session/end",
            timeout=60.0,
            what="子日志闭合",
        )
        kinds = types_of(closed)
        scenario.note("child_log_tail", kinds[-6:])
        scenario.check(
            "U1 子日志尾四类",
            "error/abort→step/end→turn/end→session/end",
            kinds[-4:],
            kinds[-4:] == ["error/abort", "step/end", "turn/end", "session/end"],
        )
        scenario.check(
            "U1 子 session/end.stop_reason",
            "ABORTED",
            closed[-1]["payload"].get("stop_reason"),
            closed[-1]["payload"].get("stop_reason") == "ABORTED",
        )

        # U2：父轮跑完。
        parent_turn_ends = host.wait_records(
            root,
            lambda records: len([r for r in records if r.get("type") == "turn/end"]) >= 1,
            timeout=90.0,
            what="父第一轮 turn/end",
        )
        ends = [r for r in parent_turn_ends if r.get("type") == "turn/end"]
        parent_kinds = types_of(parent_turn_ends)
        scenario.check(
            "U2 父 turn/end",
            "MODEL_COMPLETED 且父日志无 error/abort",
            f"{ends[0]['payload'].get('stop_reason')} / abort={parent_kinds.count('error/abort')}",
            ends[0]["payload"].get("stop_reason") == "MODEL_COMPLETED"
            and "error/abort" not in parent_kinds,
        )
        outcome = subagent_tool_result(parent_turn_ends)
        scenario.note("parent_tool_result", outcome)
        content = "" if outcome is None else str(outcome.get("content", ""))
        scenario.check(
            "U2 父 tool/result",
            "outcome=OK、无 subagent 键、content 含子 id 与（ABORTED）",
            (
                f"outcome={None if outcome is None else outcome.get('outcome')} "
                f"keys={None if outcome is None else sorted(outcome)} "
                f"content={content!r}"
            ),
            outcome is not None
            and outcome.get("outcome") == "OK"
            and "subagent" not in outcome
            and child_id in content
            and "（ABORTED）" in content,
        )

        again = host.post(root, "再来")
        second = host.wait_records(
            root,
            lambda records: len([r for r in records if r.get("type") == "turn/end"]) >= 2,
            timeout=60.0,
            what="父第二轮 turn/end",
        )
        second_ends = [r for r in second if r.get("type") == "turn/end"]
        scenario.check(
            "U2 父会话可继续",
            "202 且第二轮 MODEL_COMPLETED",
            f"{again.status_code} / {[r['payload'].get('stop_reason') for r in second_ends]}",
            again.status_code == 202
            and [r["payload"].get("stop_reason") for r in second_ends]
            == ["MODEL_COMPLETED", "MODEL_COMPLETED"],
        )

        # U1 列表收敛（父轮收尾之后再看）。
        listed = [item for item in host.entries() if item["session_id"] == child_id]
        scenario.note("child_listed", listed)
        scenario.check(
            "U1 列表收敛",
            "一条 ended、无 running、parent/depth 不变",
            f"{len(listed)} 条 / {[i['status'] for i in listed]}",
            len(listed) == 1
            and listed[0]["status"] == "ended"
            and listed[0]["parent_session_id"] == root
            and listed[0]["depth"] == 1,
        )

        # U3：已收尾子 + 未知 id。
        child_seq_before = host.view(child_id)["last_seq"]
        child_bytes = child_log.read_bytes()
        ended = host.cancel(child_id)
        child_seq_after = host.view(child_id)["last_seq"]
        scenario.check(
            "U3 已收尾子 cancel",
            "200 + {'cancelled': false} 且日志字节不变",
            f"{ended.status_code} {ended.text} bytes_equal={child_log.read_bytes() == child_bytes}",
            ended.status_code == 200
            and ended.json() == {"cancelled": False}
            and child_log.read_bytes() == child_bytes,
        )
        child_seq_mid = host.view(child_id)["last_seq"]
        root_seq_before_unknown = host.view(root)["last_seq"]
        unknown = host.cancel("0" * 32)
        scenario.check(
            "U3 未知 id",
            "404 SESSION_NOT_FOUND",
            f"{unknown.status_code} {unknown.text}",
            unknown.status_code == 404
            and unknown.json().get("error", {}).get("code") == "SESSION_NOT_FOUND",
        )
        root_seq = host.view(root)["last_seq"]
        child_seq_final = host.view(child_id)["last_seq"]
        scenario.check(
            "U3 不写记录",
            "三次取消前后相关会话 last_seq 不变",
            (
                f"child {child_seq_before}->{child_seq_after}->{child_seq_mid}->{child_seq_final}; "
                f"root(unknown 前后) {root_seq_before_unknown}->{root_seq}"
            ),
            child_seq_before == child_seq_after == child_seq_mid == child_seq_final
            and root_seq_before_unknown == root_seq,
        )
    finally:
        host.close()


def u4(scenario: Scenario) -> None:
    """U4 重复取消与收尾赛跑。"""
    host = Host("u4")
    try:
        fpath = f_single_child(host.root / "single.json")
        root = host.create(fpath)
        host.post(root, "任务")
        child_id = str(host.wait_child(root)[0]["session_id"])
        child_log = host.sessions / f"{child_id}.jsonl"

        first = host.cancel(child_id)
        second = host.cancel(child_id)
        scenario.check(
            "U4 首答",
            "202 + {'cancelled': true}",
            f"{first.status_code} {first.text}",
            first.status_code == 202 and first.json() == {"cancelled": True},
        )
        legal = (
            second.status_code == 202
            and second.json() == {"cancelled": True}
        ) or (
            second.status_code == 200 and second.json() == {"cancelled": False}
        )
        scenario.check(
            "U4 第二个请求",
            "202 {'cancelled': true} 或 200 {'cancelled': false}",
            f"{second.status_code} {second.text}",
            legal,
        )

        host.wait_records(
            child_id,
            lambda records: bool(records) and records[-1].get("type") == "session/end",
            timeout=60.0,
            what="子日志闭合",
        )
        host.wait_records(
            root,
            lambda records: any(r.get("type") == "turn/end" for r in records),
            timeout=90.0,
            what="父轮收尾",
        )
        kinds = types_of(host.records(child_id))
        scenario.note("child_log_types", kinds)
        scenario.check(
            "U4 记录数",
            "error/abort 与 session/end 各恰一条",
            f"error/abort={kinds.count('error/abort')} session/end={kinds.count('session/end')}",
            kinds.count("error/abort") == 1 and kinds.count("session/end") == 1,
        )

        before_bytes = child_log.read_bytes()
        third = host.cancel(child_id)
        scenario.check(
            "U4 收尾后再取消",
            "200 {'cancelled': false} 且日志不再增长",
            f"{third.status_code} {third.text} bytes_equal={child_log.read_bytes() == before_bytes}",
            third.status_code == 200
            and third.json() == {"cancelled": False}
            and child_log.read_bytes() == before_bytes,
        )
    finally:
        host.close()


def u5(scenario: Scenario, baseline_frames: list[dict[str, Any]] | None) -> None:
    """U5 冻结面与普通委派零回归。"""
    host = Host("u5")
    try:
        health = host.wait_health()
        scenario.note("health", health)
        caps = health.get("capabilities") or {}
        scenario.check(
            "U5 冻结面 /health",
            "protocol=1、features=['delta','chunks']、capabilities 五键",
            (
                f"protocol={health.get('protocol')} features={health.get('features')} "
                f"capabilities={sorted(caps)}"
            ),
            health.get("protocol") == 1
            and health.get("features") == ["delta", "chunks"]
            and sorted(caps)
            == [
                "allow_auto_approval",
                "allow_danger_full_access",
                "approval_timeout_seconds",
                "max_sessions",
                "queue_depth",
            ],
        )

        fpath = f_normal(host.root / "normal.json")
        root = host.create(fpath)
        host.post(root, "任务")
        parent = host.wait_records(
            root,
            lambda records: any(r.get("type") == "turn/end" for r in records),
            timeout=90.0,
            what="正常委派收尾",
        )
        entries = host.entries()
        key_sets = {tuple(sorted(item)) for item in entries}
        scenario.note("session_entry_keys", [sorted(item) for item in entries])
        scenario.check(
            "U5 GET /sessions 九键",
            "每条恰九键",
            sorted(key_sets),
            key_sets
            == {
                (
                    "created_at",
                    "depth",
                    "last_seq",
                    "parent_session_id",
                    "session_id",
                    "status",
                    "title",
                    "turns",
                    "workspace",
                )
            },
        )

        outcome = subagent_tool_result(parent)
        receipt = {} if outcome is None else dict(outcome.get("subagent") or {})
        child_id = str(receipt.get("child_session_id", ""))
        listed_child = [item for item in entries if item["session_id"] == child_id]
        scenario.note("receipt", receipt)
        scenario.check(
            "U5 成功委派回执",
            "八键、receipt==1、child_session_id 与列表一致",
            f"keys={sorted(receipt)} receipt={receipt.get('receipt')} child={child_id}",
            len(receipt) == 8
            and receipt.get("receipt") == 1
            and bool(listed_child)
            and listed_child[0]["parent_session_id"] == root,
        )

        frames = host.frames(root)
        scenario.note("parent_frames", [frame["event"] for frame in frames])
        if baseline_frames is not None:
            mine = _shape(frames)
            base = _shape(baseline_frames)
            scenario.check(
                "U5 父 SSE 帧序列",
                "与基线逐帧一致（event 序列 + payload 键集合）",
                f"本分支 {len(mine)} 帧 / 基线 {len(base)} 帧 / equal={mine == base}",
                mine == base,
            )
        else:
            scenario.check("U5 父 SSE 帧序列", "需要基线对照", "基线未采集", False)
    finally:
        host.close()


def _shape(frames: list[dict[str, Any]]) -> list[tuple[str, tuple[str, ...]]]:
    """帧的结构指纹：event 名 + data 的键集合（值随 id/时间变化，不比字面）。"""
    shape: list[tuple[str, tuple[str, ...]]] = []
    for frame in frames:
        data = frame.get("data")
        keys = tuple(sorted(data)) if isinstance(data, dict) else (type(data).__name__,)
        shape.append((str(frame.get("event")), keys))
    return shape


def u6(scenario: Scenario) -> None:
    """U6 并行两子，只取消一个。"""
    host = Host("u6")
    try:
        fpath = f_parallel(host.root / "parallel.json")
        root = host.create(fpath)
        host.post(root, "任务")
        children = host.wait_child(root, count=2)
        ids = [str(item["session_id"]) for item in children]
        scenario.note("children", ids)
        scenario.check(
            "U6 两个并行子会话",
            "同批两个 subagent 调用各起一个 running 子会话",
            ids,
            len(ids) == 2,
        )

        target = ids[0]
        other = ids[1]
        cancelled = host.cancel(target)
        scenario.check(
            "U6 取消其中一个",
            "202 {'cancelled': true}",
            f"{cancelled.status_code} {cancelled.text}",
            cancelled.status_code == 202 and cancelled.json() == {"cancelled": True},
        )

        target_records = host.wait_records(
            target,
            lambda records: bool(records) and records[-1].get("type") == "session/end",
            timeout=60.0,
            what="被取消子会话收尾",
        )
        other_records = host.wait_records(
            other,
            lambda records: bool(records) and records[-1].get("type") == "session/end",
            timeout=90.0,
            what="另一个子会话收尾",
        )
        parent = host.wait_records(
            root,
            lambda records: any(r.get("type") == "turn/end" for r in records),
            timeout=120.0,
            what="父轮收尾",
        )
        target_end = target_records[-1]["payload"].get("stop_reason")
        other_end = other_records[-1]["payload"].get("stop_reason")
        parent_ends = [r["payload"].get("stop_reason") for r in parent if r["type"] == "turn/end"]
        parent_aborts = types_of(parent).count("error/abort")
        scenario.check(
            "U6 只动一个",
            "被取消子 ABORTED、另一子 MODEL_COMPLETED、父 MODEL_COMPLETED 且无 error/abort",
            (
                f"cancelled={target_end} other={other_end} parent={parent_ends} "
                f"parent_aborts={parent_aborts}"
            ),
            target_end == "ABORTED"
            and other_end == "MODEL_COMPLETED"
            and parent_ends[-1] == "MODEL_COMPLETED"
            and parent_aborts == 0,
        )

        ended = [
            item
            for item in host.entries()
            if item["session_id"] in (target, other) and item["status"] == "ended"
        ]
        scenario.check(
            "U6 列表两条 ended",
            "两条子会话各一条 ended",
            [(item["session_id"][:8], item["status"]) for item in ended],
            len(ended) == 2,
        )
    finally:
        host.close()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    only = set(sys.argv[1:])
    scenarios = [
        ("U1-U3", lambda s: u1_u2_u3(s)),
        ("U4", lambda s: u4(s)),
        ("U5", lambda s: u5(s, _load_baseline())),
        ("U6", lambda s: u6(s)),
    ]
    for name, run in scenarios:
        if only and name not in only:
            continue
        scenario = Scenario(name)
        started = time.monotonic()
        try:
            run(scenario)
        except Exception as exc:  # noqa: BLE001：UAT 驱动要把失败也记成证据
            scenario.note("exception", f"{type(exc).__name__}: {exc}")
            scenario.note("traceback", traceback.format_exc())
            scenario.check("场景执行", "无异常", f"{type(exc).__name__}: {exc}", False)
        result = scenario.as_dict()
        result["seconds"] = round(time.monotonic() - started, 1)
        results.append(result)
        (OUT / f"{name}.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"[{name}] {result['verdict']} {result['seconds']}s 失败项={result['failed']}")
        for check in result["checks"]:
            print(f"   {'OK ' if check['ok'] else 'RED'} {check['item']}: {check['actual']}")

    (OUT / "result.json").write_text(
        json.dumps(
            {"token_host": "hidden", "results": results}, ensure_ascii=False, indent=2
        ),
        encoding="utf-8",
    )
    return 0 if all(result["verdict"] == "PASS" for result in results) else 1


def _load_baseline() -> list[dict[str, Any]] | None:
    path = OUT / "baseline_frames.json"
    if not path.is_file():
        return None
    return list(json.loads(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    raise SystemExit(main())
