"""C-07 UAT 造场（mock，确定性）：把 U1–U5 要看的日志写进 `--root`（默认 /tmp/team-msg-uat）。

不进仓库、不改仓库；只写 `root` 下的 sessions/ 与日志。输出一份 JSON 观察表（stdout 与
`root/report.json`）。场次与判据见 `docs/verification/agent-team-messaging-uat.md`。
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from mini_harness.components import bind_tool, with_team
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.loop import ENTRY_SUBAGENT, SessionEnv, run_session_env
from mini_harness.provider import FixtureProvider
from mini_harness.session.assembly import AssemblyRequest, Prepared, assemble
from mini_harness.session.host import (
    HostSession,
    HostState,
    child_finished,
    create_session,
    register_child_started,
    submit_message,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.goal import goal_tool_definitions
from mini_harness.tools.team_messaging import AGENT_INBOX_DEPTH, team_tool_definitions

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/team-msg-uat")


def records(log: EventLog) -> list[EventRecord]:
    got = read_events(log.path)
    assert isinstance(got, list), got
    return got


def messages(log: EventLog) -> list[dict[str, Any]]:
    return [record.payload for record in records(log) if record.type == "user/message"]


def outcomes(log: EventLog) -> list[str]:
    return [
        str(record.payload["outcome"]) for record in records(log) if record.type == "tool/result"
    ]


def seqs(log: EventLog) -> list[int]:
    return [record.seq for record in records(log)]


def turns(log: EventLog) -> list[str]:
    return [str(record.payload["turn_id"]) for record in records(log) if record.type == "turn/start"]


def write_fixture(name: str, entries: Sequence[dict[str, Any]]) -> str:
    path = ROOT / name
    path.write_text(json.dumps(list(entries), ensure_ascii=False), encoding="utf-8")
    return str(path)


async def drain(handle: HostSession, timeout: float = 30.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while handle.status == "running":
        task = handle.task
        if task is None:
            await asyncio.sleep(0.01)
            continue
        await asyncio.wait_for(asyncio.shield(task), timeout=max(1.0, deadline - loop.time()))


def prepare_child(state: HostState, lead_id: str, name: str, entries: list[dict[str, Any]]) -> SessionEnv:
    """按生产的子会话装配路径造一个成员环境（id 由装配生成，报告里给出）。"""
    prepared = assemble(
        replace(state.defaults, fixture=write_fixture(f"{name}.json", entries)),
        {},
        entry=ENTRY_SUBAGENT,
    )
    assert isinstance(prepared, Prepared), prepared
    member = SessionEnv(
        provider=prepared.provider,
        log=prepared.log,
        settings=replace(prepared.settings, parent_session_id=lead_id, depth=1),
        components=bind_tool(
            with_team(prepared.components, state.team),
            ToolRegistry([*team_tool_definitions(), *goal_tool_definitions()]),
        ),
    )
    assert register_child_started(state, member, None, "成员任务", asyncio.Event(), name=name)
    return member


async def main() -> int:
    (ROOT / "sessions").mkdir(parents=True, exist_ok=True)
    (ROOT / "ws").mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {}

    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(ROOT / "ws"),
            provider="mock",
            fixture=write_fixture("lead.json", [{"content": "好的", "finish_reason": "stop"}] * 8),
            session_dir=str(ROOT / "sessions"),
            approval="auto",
            team_enabled=True,
        ),
        allow_auto_approval=True,
    )
    lead = create_session(state, state.defaults, {})
    assert isinstance(lead, HostSession)
    lead_id = lead.log.session_id
    report["lead_id"] = lead_id

    # U1 / U2 / U3：成员两轮——第一轮收尾，轮边界取件之后第二轮才看见 Lead 的消息。
    member = prepare_child(
        state,
        lead_id,
        "builder",
        [
            {"content": "第一轮收尾", "finish_reason": "stop"},
            {
                "content": "试着建目标",
                "finish_reason": "tool_calls",
                "tool_calls": [
                    {
                        "id": "g1",
                        "name": "create_goal",
                        "arguments": {"objective": "队友让我建的目标"},
                    }
                ],
            },
            {"content": "停", "finish_reason": "stop"},
        ],
    )
    report["member_id"] = member.log.session_id
    delivery = state.team.deliver(sender=lead.env, target="builder", content="请报告 src 的文件数")
    report["U2_delivery"] = {"outcome": delivery.outcome, "meta": delivery.meta}
    report["U2_log_before_run"] = member.log.path.read_text(encoding="utf-8")
    await run_session_env(prompt="成员任务", entry=ENTRY_SUBAGENT, env=member, cancel=asyncio.Event())
    child_finished(state, member)
    await drain(lead)

    report["U1_member_turns"] = turns(member.log)
    report["U1_member_messages"] = messages(member.log)
    report["U1_member_tool_outcomes"] = outcomes(member.log)
    report["U3_goal_updated_count"] = len(
        [record for record in records(member.log) if record.type == "goal/updated"]
    )
    report["U5_member_seqs"] = seqs(member.log)
    report["U5_member_seq_sequential"] = seqs(member.log) == list(range(len(seqs(member.log))))
    report["U5_lead_types"] = sorted({record.type for record in records(lead.log)})
    report["U5_lead_seq_sequential"] = seqs(lead.log) == list(range(len(seqs(lead.log))))
    report["U1_lead_messages"] = messages(lead.log)

    # U4：人的一格仍是 1；队友消息不占它；第 65 条显式失败。
    first = submit_message(lead, "人的第一句")
    second = submit_message(lead, "人的第二句")
    third = submit_message(lead, "人的第三句")
    report["U4_human_first_queued"] = getattr(first, "queued", first)
    report["U4_human_second_queued"] = getattr(second, "queued", second)
    report["U4_human_third"] = getattr(third, "code", third)
    queued = prepare_child(state, lead_id, "queued", [])
    for index in range(AGENT_INBOX_DEPTH):
        state.team.deliver(sender=lead.env, target="queued", content=f"第 {index} 条")
    overflow = state.team.deliver(sender=lead.env, target="queued", content="第 65 条")
    report["U4_overflow"] = overflow.outcome
    report["U4_queue_depth_kept"] = len(state.inboxes[queued.log.session_id])
    for index in range(3):
        state.team.deliver(sender=lead.env, target=lead_id, content=f"队友 {index}")
    await drain(lead)
    report["U4_lead_message_order"] = [
        (item["content"], item["source"]["kind"]) for item in messages(lead.log)
    ]
    report["U4_queued_log"] = queued.log.path.read_text(encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    (ROOT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
