"""seam ⑥：`minihns replay` 黑盒。"""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Any

from cli_blackbox import _cli
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.fold import (
    _FOLD_CACHE,
    GOAL_POLICY_VERSIONS,
    PLAN_POLICY_SECTIONS,
    PLAN_POLICY_VERSION,
    assembled_payload,
    fold,
)
from mini_harness.provider import FixtureProvider, load_fixture_provider
from paths import (
    COMPACTION_SCENARIO,
    HELLO_SCENARIO,
    READ_THEN_WRITE_SCENARIO,
    TOOL_THEN_DONE_SCENARIO,
    copy_repo_to,
)
from tool_harness import (
    DONE,
    Intervals,
    cancel_after,
    file_registry,
    run_session_fixture,
    sink_stream,
    timed_registry,
    tool_call,
    turn_entry,
)

_PREFIX = "final_context: "


def _run_once(tmp_path: Path, fixture: str = str(HELLO_SCENARIO)) -> tuple[str, Path]:
    result = _cli("run", "-p", "任务", "--provider", "mock", "--fixture", fixture, cwd=tmp_path)
    session_id = result.stdout.strip()
    return session_id, tmp_path / "sessions" / f"{session_id}.jsonl"


def _recorded_contexts(log_path: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)["payload"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["type"] == "context/assembled"
    ]


def _printed_context(stdout: str) -> dict[str, object]:
    lines = [line for line in stdout.splitlines() if line.startswith(_PREFIX)]
    assert lines
    return json.loads(lines[-1][len(_PREFIX) :])


async def test_replay_is_equal_with_and_without_streaming(tmp_path: Path) -> None:
    entries = [{"content": "你好", "deltas": ["你", "好"], "finish_reason": "stop"}]
    plain_log, _ = await run_session_fixture(
        tmp_path,
        "s-plain",
        FixtureProvider(entries=entries),
        session_dir=tmp_path / "plain-sessions",
        max_steps=8,
    )
    seen: list[str] = []

    async def sink(step_id: str, text: str) -> None:
        seen.append(text)

    stream_log, _ = await run_session_fixture(
        tmp_path,
        "s-stream",
        FixtureProvider(entries=entries),
        session_dir=tmp_path / "stream-sessions",
        stream=sink_stream(text=sink),
        max_steps=8,
    )

    # 流式只改变观测字段：`model/response` 的 `streamed` / `first_token_ms` 随是否装 sink
    # 而变，不属于 replay 语义；其余 payload 逐点相等。
    observation_keys = {"streamed", "first_token_ms"}

    def normalized(log_path: Path) -> list[tuple[str, dict[str, object]]]:
        normalized_records: list[tuple[str, dict[str, object]]] = []
        for record in read_events(log_path):
            payload = dict(record.payload)
            if record.type == "model/response":
                for key in observation_keys:
                    payload.pop(key, None)
            normalized_records.append((record.type, payload))
        return normalized_records

    def streamed(path: Path) -> object:
        return next(
            record.payload["streamed"]
            for record in read_events(path)
            if record.type == "model/response"
        )

    assert normalized(stream_log.path) == normalized(plain_log.path)
    assert streamed(plain_log.path) is False
    assert streamed(stream_log.path) is True
    assert seen == ["你", "好"]

    for session_id, log_path in (("s-plain", plain_log.path), ("s-stream", stream_log.path)):
        replay = _cli(
            "replay",
            session_id,
            "--session-dir",
            str(log_path.parent),
            cwd=tmp_path,
        )
        assert replay.returncode == 0, replay.stderr
        assert "REPLAY_MISMATCH" not in replay.stderr


def test_replay_and_fold_ignore_assistant_chunks(tmp_path: Path) -> None:
    """chunk 是过程事实：`replay` 与 `fold` 不把它当消息，去掉后结果逐点相同。"""
    entries = [{"content": "你好", "deltas": ["你", "好"], "finish_reason": "stop"}]
    fixture = tmp_path / "chunks.json"
    fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")

    run = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--stream",
        "--events",
        "jsonl",
        "--fixture",
        str(fixture),
        cwd=tmp_path,
    )
    assert run.returncode == 0, run.stderr
    log_path = next((tmp_path / "sessions").glob("*.jsonl"))
    session_id = log_path.stem
    records = read_events(log_path)
    assert any(record.type == "assistant/chunk" for record in records)

    without_chunks = [record for record in records if record.type != "assistant/chunk"]
    assert fold(records).messages == fold(without_chunks).messages

    replay = _cli("replay", session_id, cwd=tmp_path)
    assert replay.returncode == 0, replay.stderr
    assert "REPLAY_MISMATCH" not in replay.stderr


def test_replay_final_context_matches_the_recorded_context_assembled(tmp_path: Path) -> None:
    session_id, log_path = _run_once(tmp_path)
    recorded = _recorded_contexts(log_path)[-1]

    replay = _cli("replay", session_id, cwd=tmp_path)

    assert replay.returncode == 0
    assert _printed_context(replay.stdout) == recorded
    assert "model/request" not in replay.stdout


def test_replay_verifies_every_assembly_point_of_a_log_that_carries_the_platform_facts(
    tmp_path: Path,
) -> None:
    """带 `platform` 的新日志逐点重放一致：运行环境块只由日志前缀派生（ADR-0029）。"""
    session_id, log_path = _run_once(tmp_path)

    replay = _cli("replay", session_id, cwd=tmp_path)

    assert '"platform"' in log_path.read_text(encoding="utf-8")
    assert replay.returncode == 0
    assert "verified seq=" in replay.stdout
    assert "REPLAY_MISMATCH" not in replay.stdout
    assert "REPLAY_MISMATCH" not in replay.stderr


def _chat_with_fixture(
    tmp_path: Path, name: str, entries: list[dict[str, Any]], *, stdin_text: str, resume: str = ""
) -> Any:
    fixture = tmp_path / name
    fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    args = ["chat", "--provider", "mock", "--fixture", str(fixture)]
    if resume:
        args += ["--resume", resume]
    return _cli(*args, cwd=tmp_path, stdin_text=stdin_text)


def _systems(log_path: Path) -> list[str]:
    return [context["messages"][0]["content"] for context in _recorded_contexts(log_path)]


def test_replay_verifies_a_session_that_entered_and_left_plan_mode(tmp_path: Path) -> None:
    """含 `/plan` 进出的会话：逐点重放相等，且真的验过至少一个装配点（防空日志假绿）。"""
    chat = _chat_with_fixture(
        tmp_path,
        "plan.json",
        [
            {"content": "第一轮", "finish_reason": "stop"},
            {"content": "第二轮", "finish_reason": "stop"},
        ],
        stdin_text="/plan\n先看看工作区\n/plan off\n动手\n",
    )
    assert chat.returncode == 0
    logs = sorted((tmp_path / "sessions").glob("*.jsonl"))
    assert len(logs) == 1
    session_id = logs[0].stem

    section = PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION]
    systems = _systems(logs[0])
    assert len(systems) == 2
    assert section in systems[0]
    assert section not in systems[1]
    plan_payloads = [
        json.loads(line)["payload"]
        for line in logs[0].read_text(encoding="utf-8").splitlines()
        if json.loads(line)["type"] == "plan/mode"
    ]
    assert plan_payloads == [{"active": True, "policy": PLAN_POLICY_VERSION}, {"active": False}]

    replay = _cli("replay", session_id, cwd=tmp_path)

    assert replay.returncode == 0
    assert "REPLAY_MISMATCH" not in replay.stdout
    assert "REPLAY_MISMATCH" not in replay.stderr
    assert "verified seq=" in replay.stdout


def test_resume_keeps_the_plan_section_and_the_header_fingerprint(tmp_path: Path) -> None:
    """`--resume` 不重写 `session/start`：下一次装配的段与指纹与中断前相同（spec 恢复一条）。"""
    first = _chat_with_fixture(
        tmp_path,
        "plan-first.json",
        [{"content": "第一轮", "finish_reason": "stop"}],
        stdin_text="/plan\n先看看工作区\n",
    )
    assert first.returncode == 0
    log_path = sorted((tmp_path / "sessions").glob("*.jsonl"))[0]
    before = _recorded_contexts(log_path)[-1]

    second = _chat_with_fixture(
        tmp_path,
        "plan-second.json",
        [{"content": "接着做", "finish_reason": "stop"}],
        stdin_text="接着做\n",
        resume=log_path.stem,
    )
    assert second.returncode == 0

    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert sum(1 for record in records if record["type"] == "session/start") == 1
    after = _recorded_contexts(log_path)[-1]
    assert after["header_fingerprint"] == before["header_fingerprint"]
    assert PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION] in after["messages"][0]["content"]


def test_replay_of_a_log_without_the_platform_facts_still_verifies(tmp_path: Path) -> None:
    """没有 `platform` 的旧日志：头部不产出运行环境块，逐点重放照旧 OK（ADR-0029）。"""
    session_dir = tmp_path / "sessions"
    session_dir.mkdir()
    log = EventLog.create(session_dir, session_id="old-no-platform")
    assert isinstance(log, EventLog), log
    records: list[EventRecord] = []

    def emit(event_type: str, payload: dict[str, Any]) -> None:
        record = log.append(event_type, payload)
        assert isinstance(record, EventRecord), record
        records.append(record)

    emit(
        "session/start",
        {
            "entry": "run",
            "workspace": str(tmp_path),
            "provider": "mock",
            "max_steps": 1,
            "append_system_prompt": "",
            "prompt": "任务",
            "sandbox": "workspace-write",
            "approval": "ask",
            "window": 128000,
            "reserve": 8192,
            "tools": ["read"],
        },
    )
    emit("step/start", {"step_id": "t1"})
    assembled = assembled_payload("t1", fold(records))
    emit("context/assembled", assembled)
    emit(
        "model/response",
        {"step_id": "t1", "content": "hi", "tool_calls": [], "finish_reason": "stop"},
    )
    emit("step/end", {"step_id": "t1", "stop_reason": "MODEL_COMPLETED"})
    emit("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 1})

    header = assembled["messages"][0]["content"]
    replay = _cli("replay", "old-no-platform", "--session-dir", str(session_dir), cwd=tmp_path)

    assert "运行环境" not in header
    assert replay.returncode == 0, replay.stderr
    assert "verified seq=" in replay.stdout
    assert "REPLAY_MISMATCH" not in replay.stdout


def test_replay_of_an_unknown_session_id_names_the_path_it_looked_for(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"

    replay = _cli("replay", "does-not-exist", "--session-dir", str(session_dir), cwd=tmp_path)

    assert replay.returncode == 2
    assert "SESSION_NOT_FOUND" in replay.stderr
    assert str(session_dir) in replay.stderr


def test_replay_twice_leaves_the_log_bytes_untouched(tmp_path: Path) -> None:
    session_id, log_path = _run_once(tmp_path)
    before = log_path.read_bytes()

    _cli("replay", session_id, cwd=tmp_path)
    _cli("replay", session_id, cwd=tmp_path)

    assert log_path.read_bytes() == before


def test_replay_recomputes_and_verifies_every_assembly_point(tmp_path: Path) -> None:
    session_id, log_path = _run_once(tmp_path, str(TOOL_THEN_DONE_SCENARIO))
    recorded_seqs = [
        json.loads(line)["seq"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["type"] == "context/assembled"
    ]
    assert len(recorded_seqs) == 2

    replay = _cli("replay", session_id, cwd=tmp_path)

    verified = [
        int(line.split("seq=")[1].split(":")[0])
        for line in replay.stdout.splitlines()
        if line.startswith("verified seq=")
    ]
    assert replay.returncode == 0
    assert verified == recorded_seqs


def test_replay_reports_a_mismatched_assembly_point_and_leaves_the_log_alone(
    tmp_path: Path,
) -> None:
    session_id, log_path = _run_once(tmp_path, str(TOOL_THEN_DONE_SCENARIO))
    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    target = next(record for record in records if record["type"] == "context/assembled")
    tampered_seq = target["seq"]
    target["payload"]["messages"] = [{"role": "user", "content": "被篡改"}]
    log_path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )
    before = log_path.read_bytes()

    replay = _cli("replay", session_id, cwd=tmp_path)

    assert replay.returncode == 1
    assert "error/replay" in replay.stderr
    assert "REPLAY_MISMATCH" in replay.stderr
    assert str(tampered_seq) in replay.stderr
    assert log_path.read_bytes() == before


def test_replay_does_not_use_events_after_the_assembly_point(tmp_path: Path) -> None:
    session_id, log_path = _run_once(tmp_path, str(TOOL_THEN_DONE_SCENARIO))
    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    request = next(record for record in records if record["type"] == "model/request")
    request["payload"]["tools"] = ["read", "write"]
    log_path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )

    replay = _cli("replay", session_id, cwd=tmp_path)

    assert replay.returncode == 0
    assert "REPLAY_MISMATCH" not in replay.stderr


def test_replay_of_a_corrupt_log_is_an_internal_error(tmp_path: Path) -> None:
    session_id, log_path = _run_once(tmp_path)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write("{not json}\n")

    replay = _cli("replay", session_id, cwd=tmp_path)

    assert replay.returncode == 1
    assert "LOG_UNREADABLE" in replay.stderr


def _run_in_workspace(tmp_path: Path, fixture: Path, *extra: str) -> tuple[str, Path, Path]:
    """在复制出来的 fixture 仓库里跑一次 run，返回 (session_id, 日志路径, 工作区)。"""
    workspace = tmp_path / "ws"
    copy_repo_to(workspace)
    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        "--workspace",
        str(workspace),
        *extra,
        cwd=tmp_path,
    )
    session_id = result.stdout.strip()
    return session_id, tmp_path / "sessions" / f"{session_id}.jsonl", workspace


def _recorded_seqs(log_path: Path) -> list[int]:
    return [
        json.loads(line)["seq"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["type"] == "context/assembled"
    ]


def _verified_seqs(stdout: str) -> list[int]:
    return [
        int(line.split("seq=")[1].split(":")[0])
        for line in stdout.splitlines()
        if line.startswith("verified seq=")
    ]


def _snapshot(workspace: Path) -> dict[str, tuple[int, bytes]]:
    return {
        str(path.relative_to(workspace)): (path.stat().st_mtime_ns, path.read_bytes())
        for path in sorted(workspace.rglob("*"))
        if path.is_file()
    }


def test_replay_verifies_a_log_that_carries_approval_and_fence_events(tmp_path: Path) -> None:
    session_id, log_path, _workspace = _run_in_workspace(tmp_path, READ_THEN_WRITE_SCENARIO)
    types = [json.loads(line)["type"] for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert "approval/request" in types
    assert "approval/response" in types
    assert "error/fence" in types

    replay = _cli("replay", session_id, cwd=tmp_path)

    assert replay.returncode == 0
    assert _verified_seqs(replay.stdout) == _recorded_seqs(log_path)


def test_replay_touches_no_file_and_loads_no_provider(tmp_path: Path) -> None:
    fixture_copy = tmp_path / "turns.json"
    shutil.copyfile(READ_THEN_WRITE_SCENARIO, fixture_copy)
    session_id, log_path, workspace = _run_in_workspace(tmp_path, fixture_copy, "--yes")
    assert (workspace / "notes" / "plan.md").read_text(encoding="utf-8") == "重写过的计划\n"

    before = _snapshot(workspace)
    log_before = log_path.read_bytes()
    fixture_copy.unlink()

    replay = _cli("replay", session_id, cwd=tmp_path)

    assert replay.returncode == 0
    assert _snapshot(workspace) == before
    assert log_path.read_bytes() == log_before
    assert "model/request" not in replay.stdout


def test_replay_of_a_half_log_derives_the_closer_without_touching_the_log(tmp_path: Path) -> None:
    """规格 scenario「闭合不被重放成事件」：闭合只在折叠结果里，日志一个字节都不变。

    手搓的半截日志：`call-1` 的 `tool/call` 落了盘却没有结果，之后另有一个回合开始并装配过一次
    上下文——那次装配的结果里带着派生闭合，日志里却没有这样一条记录。
    """
    session_dir = tmp_path / "sessions"
    log = EventLog.create(session_dir, session_id="s-half")
    assert isinstance(log, EventLog)

    def emit(event_type: str, payload: dict[str, Any]) -> EventRecord:
        appended = log.append(event_type, payload)
        assert isinstance(appended, EventRecord)
        return appended

    written: list[EventRecord] = []
    written.append(emit("session/start", {"prompt": "任务", "tools": ["read"]}))
    written.append(emit("step/start", {"step_id": "t1"}))
    written.append(emit("context/assembled", assembled_payload("t1", fold(written))))
    written.append(
        emit(
            "model/response",
            {
                "step_id": "t1",
                "content": "读一个文件",
                "tool_calls": [
                    {"id": "call-1", "name": "read", "arguments": {"file_path": "a.md"}}
                ],
                "finish_reason": "tool_calls",
            },
        )
    )
    written.append(emit("tool/call", {"step_id": "t1", "tool_call_id": "call-1", "name": "read"}))
    written.append(emit("step/start", {"step_id": "t2"}))
    emit("context/assembled", assembled_payload("t2", fold(written)))
    log_before = log.path.read_bytes()

    replay = _cli("replay", "s-half", "--session-dir", str(session_dir), cwd=tmp_path)

    assert replay.returncode == 0
    assert log.path.read_bytes() == log_before
    types = [json.loads(line)["type"] for line in log_before.decode("utf-8").splitlines()]
    assert "tool/result" not in types, "闭合不是事件：日志里没有一条结果记录配这个调用"
    assert "TOOL_OUTCOME_UNKNOWN" in replay.stdout


async def test_a_log_that_ends_in_aborted_replays_without_a_derived_closer(tmp_path: Path) -> None:
    """规格 scenario「取消收尾的日志前缀是完整的」的后半句：那份日志可被逐点重放，读方闭合不出现。

    日志由 seam ① 的一次真实取消 run 产出（不是手搓的），再喂给 seam ⑥ 的 `replay` 黑盒。
    与上一条的分别在那儿：半截日志的折叠要补闭合，重放出来的上下文里就有 `TOOL_OUTCOME_UNKNOWN`；
    取消收尾的日志每条声明过的调用都有配对结果，折叠不需要补，重放也不该出现它。
    """
    session_dir = tmp_path / "sessions"
    (tmp_path / "a.md").write_text("甲\n", encoding="utf-8")
    observed: Intervals = []
    cancel = asyncio.Event()
    watcher = asyncio.create_task(cancel_after(cancel, 0.5))

    _, outcome = await run_session_fixture(
        tmp_path,
        "s-aborted-replay",
        FixtureProvider(
            entries=[
                turn_entry(
                    tool_call("read", "c1", file_path="a.md"),
                    tool_call("write", "c2", file_path="new.md", content="新\n"),
                    tool_call("write", "c3", file_path="other.md", content="新\n"),
                ),
                DONE,
            ]
        ),
        session_dir=session_dir,
        registry=timed_registry(observed, delays={"new.md": 2.0}),
        max_steps=4,
        cancel=cancel,
    )
    await watcher
    assert outcome.stop_reason == "ABORTED"

    log_path = session_dir / "s-aborted-replay.jsonl"
    replay = _cli("replay", "s-aborted-replay", "--session-dir", str(session_dir), cwd=tmp_path)

    assert replay.returncode == 0
    assert _verified_seqs(replay.stdout) == _recorded_seqs(log_path)
    assert "REPLAY_MISMATCH" not in replay.stderr
    records = read_events(log_path)
    assert isinstance(records, list)
    contents = [str(message.content) for message in fold(records).messages]
    assert "TOOL_OUTCOME_UNKNOWN" not in contents


async def test_a_log_that_went_through_compaction_replays_pointwise(tmp_path: Path) -> None:
    """发生过压缩的日志逐点重放：每条 `context/assembled` 都等于它自己前缀的重算结果。

    日志由 seam ① 的一次真 run 产出（窗口 70000：触发线 4364、保留预算 11200），
    遮蔽范围写在 `compaction/summary` 里；重放方只从日志读这条记录，不另算一份。
    """
    session_dir = tmp_path / "sessions"
    # 50000 个 ASCII 字符 ≈ 12500 个估算 token：比保留预算大一倍，所以它该被遮蔽。
    # 多行是因为 read 的单行上限是 2000 字符（M10）。
    (tmp_path / "long.md").write_text(("x" * 100 + "\n") * 500, encoding="utf-8")

    _, outcome = await run_session_fixture(
        tmp_path,
        "s-compacted",
        load_fixture_provider(COMPACTION_SCENARIO),
        session_dir=session_dir,
        registry=file_registry(),
        max_steps=4,
        window=70000,
        reserve=100,
    )
    assert outcome.stop_reason == "MODEL_COMPLETED"

    log_path = session_dir / "s-compacted.jsonl"
    records = read_events(log_path)
    assert isinstance(records, list)
    assert "compaction/summary" in [record.type for record in records]

    replay = _cli("replay", "s-compacted", "--session-dir", str(session_dir), cwd=tmp_path)

    assert replay.returncode == 0
    assert _verified_seqs(replay.stdout) == _recorded_seqs(log_path)
    assert "REPLAY_MISMATCH" not in replay.stderr
    assert "长" * 50000 not in replay.stdout


async def test_a_log_that_ended_in_overflow_replays_pointwise(tmp_path: Path) -> None:
    """溢出收尾的日志照样逐点重放、退出码 0：收尾是结果，不是把日志弄坏（不变量 A 与 F）。

    窗口 70000 / 预留 100 的压力预算是 69900 个 token：压缩发生一次，摘要自己 75000 个 token，
    压缩之后仍装不下。
    """
    session_dir = tmp_path / "sessions"

    _, outcome = await run_session_fixture(
        tmp_path,
        "s-overflow-replay",
        FixtureProvider(
            entries=[
                {
                    "content": "x" * 100000,
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}},
                    ],
                },
                {"content": "y" * 300000, "finish_reason": "stop"},
            ],
        ),
        session_dir=session_dir,
        registry=file_registry(),
        max_steps=3,
        window=70000,
        reserve=100,
    )
    assert outcome.stop_reason == "CONTEXT_WINDOW_EXCEEDED"

    log_path = session_dir / "s-overflow-replay.jsonl"
    records = read_events(log_path)
    assert isinstance(records, list)
    assert [record.type for record in records][-4:] == [
        "error/context",
        "step/end",
        "turn/end",
        "session/end",
    ]

    replay = _cli("replay", "s-overflow-replay", "--session-dir", str(session_dir), cwd=tmp_path)

    assert replay.returncode == 0
    assert _verified_seqs(replay.stdout) == _recorded_seqs(log_path)
    assert "REPLAY_MISMATCH" not in replay.stderr


def test_replay_rebuilds_contract_messages_without_touching_disk(tmp_path: Path) -> None:
    """契约在日志里；把磁盘上的 AGENTS.md 改掉再重放，仍逐点相等。"""
    (tmp_path / "AGENTS.md").write_text("项目约定\n", encoding="utf-8")
    session_id, log_path = _run_once(tmp_path)

    first = _cli("replay", session_id, cwd=tmp_path)
    assert first.returncode == 0, first.stderr

    (tmp_path / "AGENTS.md").write_text("改过的约定\n", encoding="utf-8")
    second = _cli("replay", session_id, cwd=tmp_path)
    assert second.returncode == 0, second.stderr
    assert "项目约定" in log_path.read_text(encoding="utf-8")


def test_replay_of_a_log_with_the_goal_policy_still_verifies(tmp_path: Path) -> None:
    """带 `goal_policy` 的日志：政策段由日志里的版本号重算，逐点一致（goal-round-pacing L0）。"""
    session_dir = tmp_path / "sessions"
    session_dir.mkdir()
    log = EventLog.create(session_dir, session_id="with-goal-policy")
    assert isinstance(log, EventLog), log
    records: list[EventRecord] = []

    def emit(event_type: str, payload: dict[str, Any]) -> None:
        record = log.append(event_type, payload)
        assert isinstance(record, EventRecord), record
        records.append(record)

    emit(
        "session/start",
        {
            "entry": "run",
            "workspace": str(tmp_path),
            "provider": "mock",
            "max_steps": 1,
            "append_system_prompt": "",
            "goal_policy": "v1",
            "prompt": "任务",
            "sandbox": "workspace-write",
            "approval": "ask",
            "window": 128000,
            "reserve": 8192,
            "tools": ["read"],
        },
    )
    emit("step/start", {"step_id": "t1"})
    assembled = assembled_payload("t1", fold(records))
    emit("context/assembled", assembled)
    emit(
        "model/response",
        {"step_id": "t1", "content": "hi", "tool_calls": [], "finish_reason": "stop"},
    )
    emit("step/end", {"step_id": "t1", "stop_reason": "MODEL_COMPLETED"})
    emit("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 1})

    header = assembled["messages"][0]["content"]
    assert "写满步数上限" in header

    replay = _cli("replay", "with-goal-policy", "--session-dir", str(session_dir), cwd=tmp_path)
    assert replay.returncode == 0, replay.stderr
    assert "REPLAY_MISMATCH" not in replay.stdout


def test_changing_the_policy_text_without_a_new_version_breaks_replay(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """文本与版本绑定：改 `v1` 的文案但不升版本，同一份日志重算就与记录不一致。"""
    events = [
        EventRecord(
            schema_version=2,
            type="session/start",
            session_id="policy-bound",
            seq=0,
            ts="2026-11-25T00:00:00+00:00",
            payload={"goal_policy": "v1", "tools": []},
        ),
        EventRecord(
            schema_version=2,
            type="step/start",
            session_id="policy-bound",
            seq=1,
            ts="2026-11-25T00:00:01+00:00",
            payload={"step_id": "t1"},
        ),
    ]
    recorded = assembled_payload("t1", fold(events))

    _FOLD_CACHE.clear()
    monkeypatch.setitem(GOAL_POLICY_VERSIONS, "v1", "改写后的政策文本")
    recomputed = assembled_payload("t1", fold(events))

    assert recomputed != recorded
    assert "写满步数上限" not in recomputed["messages"][0]["content"]
