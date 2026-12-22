"""BL-08 独立验收：真实端点（Lead 派生成员 → 成员收尾 → 读 Lead 收到的通知正文）。

场景 A：Lead 经 `team_spawn` 真派生成员；成员跑真轮后按 `[team] idle_timeout_seconds=6`
        被空闲回收（末轮 MODEL_COMPLETED）→ 通知应为 `status=ok`。
场景 B：一个真成员被取消（cancel 置位）→ `session/end(ABORTED)` → 通知应为 `status=io_failed`。

不进 CI。用法：cd <worktree> && uv run --frozen python /tmp/bl08-real/main.py /tmp/bl08-real/ws
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

from mini_harness.components import subagent_status_of, with_team
from mini_harness.events import read_events
from mini_harness.loop import ENTRY_SUBAGENT, SessionEnv, run_session_env
from mini_harness.session.assembly import AssemblyRequest, Prepared, assemble
from mini_harness.session.host import (
    HostSession,
    HostState,
    child_finished,
    create_session,
    register_child_started,
    submit_message,
)


def records(log: Any) -> list[Any]:
    got = read_events(log.path)
    assert isinstance(got, list), got
    return got


def messages(log: Any) -> list[dict[str, Any]]:
    return [record.payload for record in records(log) if record.type == "user/message"]


def agent_notices(log: Any) -> list[dict[str, Any]]:
    return [item for item in messages(log) if item.get("source", {}).get("kind") == "agent"]


def parse_body(body: str) -> tuple[str, str, str, str]:
    head, reason_segment, text = body.split("；", 2)
    assert head.startswith("成员 ") and " 收尾：status=" in head, head
    name = head.removeprefix("成员 ").split(" 收尾：status=")[0]
    status = head.split("status=")[1]
    assert reason_segment.startswith("stop_reason="), reason_segment
    return name, status, reason_segment.removeprefix("stop_reason="), text


async def drain(handle: HostSession, *, timeout: float = 240.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while handle.status == "running":
        task = handle.task
        if task is None:
            await asyncio.sleep(0.05)
            continue
        await asyncio.wait_for(asyncio.shield(task), timeout=max(1.0, deadline - loop.time()))


async def wait_notice(lead: HostSession, *, count: int, timeout: float = 300.0) -> bool:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if len(agent_notices(lead.log)) >= count:
            await drain(lead)
            return True
        await asyncio.sleep(0.5)
    return False


def stop_reason_of(log: Any) -> str:
    ends = [record for record in records(log) if record.type == "session/end"]
    return "" if not ends else str(ends[-1].payload.get("stop_reason", ""))


def subagent_ends(session_dir: Path) -> list[dict[str, str]]:
    """独立核对：子会话日志里的 `session/end` 原词（不依赖宿主内存条目）。"""
    got: list[dict[str, str]] = []
    for path in sorted(session_dir.glob("*.jsonl")):
        items = read_events(path)
        if not isinstance(items, list):
            continue
        starts = [item for item in items if item.type == "session/start"]
        if not starts or starts[0].payload.get("entry") != "subagent":
            continue
        got.append({"session": path.stem, "stop_reason": stop_reason_of_path(items)})
    return got


def stop_reason_of_path(items: list[Any]) -> str:
    ends = [item for item in items if item.type == "session/end"]
    return "" if not ends else str(ends[-1].payload.get("stop_reason", ""))


async def main() -> int:
    workspace = Path(sys.argv[1]).resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    session_dir = workspace / "sessions"
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    config = Path("/tmp/bl08-real/config.toml")

    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(workspace),
            config=str(config),
            provider="deepseek",
            model="deepseek-flash",
            session_dir=str(session_dir),
            approval="auto",
            sandbox="workspace-write",
            max_steps=8,
            team_enabled=True,
            proxy=proxy,
        ),
        allow_auto_approval=True,
    )
    lead = create_session(state, state.defaults, os.environ)
    assert isinstance(lead, HostSession), lead
    report: dict[str, Any] = {
        "lead_id": lead.log.session_id,
        "proxy": bool(proxy),
        "team_idle_seconds": lead.settings.team_idle_seconds,
    }

    # 场景 A：真派生 + 空闲回收（末轮 MODEL_COMPLETED）
    submit_message(
        lead,
        "请只做一件事：调用一次 team_spawn 工具，name 填 builder，"
        "task 填「你是团队成员。不要调用任何工具，直接用一句话说明你是成员，然后结束这一轮。」"
        "工具返回后你立刻停止，不要再调用任何工具，也不要等它。",
    )
    await drain(lead)
    report["lead_tool_calls"] = [
        record.payload.get("name") for record in records(lead.log) if record.type == "tool/call"
    ]
    report["lead_tool_outcomes"] = [
        record.payload.get("outcome") for record in records(lead.log) if record.type == "tool/result"
    ]
    got_a = await wait_notice(lead, count=1)
    notices = agent_notices(lead.log)
    if got_a and notices:
        body = str(notices[0]["content"])
        name, status, reason, text = parse_body(body)
        report["scenario_a"] = {
            "body": body,
            "name": name,
            "status": status,
            "stop_reason": reason,
            "expect_status": subagent_status_of(reason),
            "text": text,
            "from_name": notices[0]["source"].get("from_name"),
            "subagent_logs": subagent_ends(session_dir),
        }
    else:
        report["scenario_a"] = "NO_NOTICE"

    # 场景 B：真成员、真取消 → ABORTED 的通知口径
    prepared = assemble(
        replace(state.defaults, session_dir=str(session_dir)), os.environ, entry=ENTRY_SUBAGENT
    )
    assert isinstance(prepared, Prepared), prepared
    member = SessionEnv(
        provider=prepared.provider,
        log=prepared.log,
        settings=replace(prepared.settings, parent_session_id=lead.log.session_id, depth=1),
        components=with_team(prepared.components, state.team),
    )
    cancel = asyncio.Event()
    assert register_child_started(state, member, None, "成员任务", cancel, name="cancelled") is True
    before_b = len(agent_notices(lead.log))
    task = asyncio.create_task(
        run_session_env(
            prompt="请用 bash 工具执行 sleep 5，然后一句话收尾。",
            entry=ENTRY_SUBAGENT,
            env=member,
            cancel=cancel,
        )
    )
    await asyncio.sleep(2.0)
    cancel.set()
    outcome = await task
    child_finished(state, member)
    await drain(lead)
    new_b = agent_notices(lead.log)[before_b:]
    report["scenario_b_member_stop_reason"] = outcome.stop_reason
    if new_b:
        body = str(new_b[-1]["content"])
        name, status, reason, text = parse_body(body)
        report["scenario_b"] = {
            "body": body,
            "status": status,
            "stop_reason": reason,
            "expect_status": subagent_status_of(reason),
            "text": text,
        }
    else:
        report["scenario_b"] = "NO_NOTICE"

    ends = [record for record in records(member.log) if record.type == "session/end"]
    report["member_session_end_keys"] = sorted({key for end in ends for key in end.payload})
    out = Path("/tmp/bl08-real/report.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)

    ok_a = (
        isinstance(report.get("scenario_a"), dict)
        and report["scenario_a"]["status"] == "ok"
        and report["scenario_a"]["stop_reason"] == "MODEL_COMPLETED"
    )
    ok_b = (
        isinstance(report.get("scenario_b"), dict)
        and report["scenario_b"]["status"] == "io_failed"
        and report["scenario_b"]["stop_reason"] == "ABORTED"
    )
    print(f"[verdict] A={'PASS' if ok_a else 'FAIL'} B={'PASS' if ok_b else 'FAIL'}", flush=True)
    return 0 if ok_a and ok_b else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
