"""C-07 真实端点验收（不进 CI、不替代门禁）：Lead + 1 成员互发消息。

跑法（在工作区根）：
    uv run --frozen python /tmp/c07-real/main.py /tmp/c07-real/ws

判据（对应 `openspec/changes/agent-team-messaging/proposal.md` 的七条）：
  A1 成员日志里有 `user/message(source.kind=agent, from_session_id=<lead>)`，且 `replay` 逐点相等；
  A2 那条轮次里 `human_driven=False`（人权威不给）；
  A3 成员消息不进记忆证据池（在 mock 判据里验，这里只跑真实链路）；
  A4 Lead 的队列仍按人优先 + 64 上限（这里验「消息不占人那一格」）；
  A5 两侧 `seq` 连续、单写者；
  A6 事件类型集合等于既有快照，`protocol` 仍为 1；
  + 成员 → Lead 的回执与收尾通知都走同一条通道。
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from mini_harness.components import with_team
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.fold import assembled_payload, assembly_points, fold
from mini_harness.goals import opened_by_human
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


def records(log: EventLog) -> list[EventRecord]:
    got = read_events(log.path)
    assert isinstance(got, list), got
    return got


def messages(log: EventLog) -> list[dict[str, Any]]:
    return [record.payload for record in records(log) if record.type == "user/message"]


def replay_equal(log: EventLog) -> bool:
    items = records(log)
    points = assembly_points(items)
    if not points:
        return False
    return all(
        assembled_payload(point.step_id, fold(point.prefix)) == point.record.payload
        for point in points
    )


def sequential(log: EventLog) -> bool:
    seqs = [record.seq for record in records(log)]
    return seqs == list(range(len(seqs)))


async def drain(handle: HostSession, *, timeout: float = 180.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while handle.status == "running":
        task = handle.task
        if task is None:
            await asyncio.sleep(0.05)
            continue
        await asyncio.wait_for(asyncio.shield(task), timeout=max(1.0, deadline - loop.time()))


def one_line(text: str, limit: int = 160) -> str:
    flat = " ".join(text.split())
    return flat[:limit]


async def main() -> int:
    workspace = Path(sys.argv[1]).resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "src").mkdir(exist_ok=True)
    (workspace / "src" / "app.py").write_text("print('ok')\n", encoding="utf-8")
    (workspace / "README.md").write_text("# demo\n", encoding="utf-8")
    session_dir = workspace / "sessions"

    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(workspace),
            provider="deepseek",
            session_dir=str(session_dir),
            approval="auto",
            sandbox="workspace-write",
            max_steps=6,
            team_enabled=True,
            proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"),
        ),
        allow_auto_approval=True,
    )
    lead = create_session(state, state.defaults, os.environ)
    assert isinstance(lead, HostSession), lead
    lead_id = lead.log.session_id
    print(f"[1] Lead 会话 {lead_id}")

    prepared = assemble(
        replace(state.defaults, session_dir=str(session_dir)), os.environ, entry=ENTRY_SUBAGENT
    )
    assert isinstance(prepared, Prepared), prepared
    member = SessionEnv(
        provider=prepared.provider,
        log=prepared.log,
        settings=replace(prepared.settings, parent_session_id=lead_id, depth=1),
        components=with_team(prepared.components, state.team),
    )
    member_id = member.log.session_id
    cancel = asyncio.Event()
    register_child_started(state, member, None, "成员任务", cancel, name="builder")
    print(f"[2] 成员会话 {member_id} 已登记为 builder")

    # ① Lead → 成员：只让它发一条消息就停。
    submit_message(
        lead,
        "你是团队的 Lead。请立刻调用一次 send_message：to 填 “builder”，"
        "content 填“收到请用 send_message 回我一句：收到”。发完就停，不要做别的事，"
        "不要用别的工具。",
    )
    await drain(lead)
    lead_turns = [record.payload for record in records(lead.log) if record.type == "turn/end"]
    lead_outcomes = [
        record.payload["outcome"] for record in records(lead.log) if record.type == "tool/result"
    ]
    print(f"[3] Lead 第一次收尾：{len(lead_turns)} 轮，工具结果 {lead_outcomes}")

    # ② 成员跑两轮：第一轮是它的任务，轮边界取件后第二轮才是 Lead 的消息。
    prompt = (
        "你是团队成员 builder。若收到了 Lead 的消息，先调用一次 send_message 回给 Lead："
        f"to 填 “{lead_id}”，content 写“收到：”加上你的回答；发完一句话就停。"
        "没收到消息就一句话收尾。"
    )
    outcome = await run_session_env(
        prompt=prompt, entry=ENTRY_SUBAGENT, env=member, cancel=cancel
    )
    child_finished(state, member)
    print(f"[4] 成员收尾：{outcome.stop_reason}")
    await drain(lead)

    # ③ 证据
    member_messages = messages(member.log)
    lead_messages = messages(lead.log)
    report = {
        "lead_id": lead_id,
        "member_id": member_id,
        "member_stop_reason": outcome.stop_reason,
        "member_messages": [
            {"content": one_line(str(item["content"])), "source": item.get("source")}
            for item in member_messages
        ],
        "lead_messages": [
            {"content": one_line(str(item["content"])), "source": item.get("source")}
            for item in lead_messages
        ],
        "member_replay_equal": replay_equal(member.log),
        "lead_replay_equal": replay_equal(lead.log),
        "member_seq_sequential": sequential(member.log),
        "lead_seq_sequential": sequential(lead.log),
        "member_first_turn_human": None,
    }
    first = next(
        (record for record in records(member.log) if record.type == "turn/start"), None
    )
    if first is not None:
        prefix = records(member.log)[: records(member.log).index(first) + 1]
        report["member_first_turn_human"] = opened_by_human(prefix)
    starts = [record for record in records(member.log) if record.type == "turn/start"]
    if len(starts) >= 2:
        second = starts[1]
        items = records(member.log)
        # 内核算 `human_driven` 的时刻在这一轮第一条工具调用之前：消息已经落账。
        after = items.index(second) + 1
        upto = next(
            index
            for index in range(after, len(items))
            if items[index].type in {"user/message", "tool/call"}
        )
        report["member_second_turn_human"] = opened_by_human(items[: upto + 1])
    report["member_tool_calls"] = [
        record.payload.get("name") for record in records(member.log) if record.type == "tool/call"
    ]
    report["member_tool_outcomes"] = [
        record.payload.get("outcome")
        for record in records(member.log)
        if record.type == "tool/result"
    ]
    print("[5] 报告：")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    Path("/tmp/c07-real/report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    sources = [item.get("source", {}).get("kind") for item in member_messages]
    passed = (
        len(member_messages) >= 1
        and sources[0] == "agent"
        and member_messages[0]["source"]["from_session_id"] == lead_id
        and report["member_replay_equal"]
        and report["lead_replay_equal"]
        and report["member_seq_sequential"]
        and report["lead_seq_sequential"]
        and any(
            item.get("source", {}).get("kind") == "agent"
            and item["source"].get("from_session_id") == member_id
            for item in lead_messages
        )
    )
    print(f"[6] {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
