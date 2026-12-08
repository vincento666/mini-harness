"""seam ②：`recall` 的项目过滤、当前会话排除、脱敏、片段与只读语义。"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from mini_harness.loop import SessionEnv
from mini_harness.loop.settings import SandboxLevel
from mini_harness.provider import FixtureProvider
from mini_harness.recall import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    MAX_QUERY_CHARS,
    MAX_QUERY_TOKENS,
    normalize_query,
    query_pattern,
    redact,
    search,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.dispatch import DispatchOutcome
from mini_harness.tools.recall import recall_tool_definitions
from tool_harness import build_session_env, dispatch_call

_TS = "2026-12-01T09:00:00+00:00"
_TS_OLD = "2026-11-01T09:00:00+00:00"


def _write_log(
    directory: Path, session_id: str, records: list[tuple[str, dict[str, object]]]
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{session_id}.jsonl"
    lines = [
        json.dumps(
            {
                "schema_version": 1,
                "session_id": session_id,
                "seq": index,
                "ts": _TS,
                "type": record_type,
                "payload": payload,
            },
            ensure_ascii=False,
        )
        for index, (record_type, payload) in enumerate(records)
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _anchor(project_root: str) -> tuple[str, dict[str, object]]:
    return "session/start", {"workspace": "/w", "project_root": project_root}


def test_hits_only_the_current_project(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    other = tmp_path / "other"
    similar = tmp_path / "p2"
    for path in (project, other, similar):
        path.mkdir()
    _write_log(
        sessions,
        "same",
        [
            _anchor(str(project)),
            ("user/message", {"content": "上次发布用 tag 触发"}),
            ("tool/result", {"content": "make release 发布用 tag"}),
            ("model/response", {"content": "总结：发布用 tag 触发"}),
        ],
    )
    _write_log(
        sessions,
        "other",
        [_anchor(str(other)), ("user/message", {"content": "发布用 tag 触发 独有别的项目"})],
    )
    _write_log(
        sessions,
        "similar",
        [_anchor(str(similar)), ("user/message", {"content": "发布用 tag 触发 相似前缀"})],
    )
    _write_log(
        sessions,
        "old",
        [
            ("session/start", {"workspace": "/w"}),
            ("user/message", {"content": "发布用 tag 触发 旧日志"}),
        ],
    )
    _write_log(
        sessions,
        "current",
        [_anchor(str(project)), ("user/message", {"content": "发布用 tag 触发 当前会话"})],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="发布用 tag",
        limit=10,
    )

    assert {hit.session_id for hit in result.hits} == {"same"}
    assert len(result.hits) == 3
    assert result.searched == 1
    assert result.skipped_other_project == 2
    assert result.skipped_no_anchor == 1
    assert result.skipped_current == 1
    assert all("独有别的项目" not in hit.snippet for hit in result.hits)
    assert all("相似前缀" not in hit.snippet for hit in result.hits)
    assert all("旧日志" not in hit.snippet for hit in result.hits)
    assert all("当前会话" not in hit.snippet for hit in result.hits)


def test_hits_are_newest_first_and_respect_the_limit(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        sessions,
        "older",
        [_anchor(str(project)), ("user/message", {"content": "排序词"})],
    )
    older = sessions / "older.jsonl"
    older.write_text(
        older.read_text(encoding="utf-8").replace(_TS, _TS_OLD),
        encoding="utf-8",
    )
    _write_log(
        sessions,
        "newer",
        [_anchor(str(project)), ("user/message", {"content": "排序词"})],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="排序词",
        limit=1,
    )

    assert [hit.session_id for hit in result.hits] == ["newer"]


def test_snippet_is_capped_and_redacted(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    content = "发布 " + "前缀" * 40 + " sk-abcdefghijklmnop1234 " + "后缀" * 40
    _write_log(
        sessions,
        "same",
        [_anchor(str(project)), ("user/message", {"content": content})],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="发布",
        limit=5,
    )

    snippet = result.hits[0].snippet
    assert len(snippet) <= 200
    assert "[REDACTED]" in snippet
    assert "sk-abcdefghijklmnop1234" not in snippet
    assert "abcdefghij" not in snippet


def test_a_secret_only_query_returns_nothing(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        sessions,
        "same",
        [_anchor(str(project)), ("user/message", {"content": "发布 sk-abcdefghijklmnop1234"})],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="sk-abcdefghijklmnop1234",
        limit=5,
    )

    assert result.hits == ()


def test_a_secret_crossing_the_window_is_still_redacted(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    content = "发布" + "A" * 98 + "sk-" + "C" * 40 + "尾部"
    _write_log(
        sessions,
        "same",
        [_anchor(str(project)), ("user/message", {"content": content})],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="发布",
        limit=5,
    )

    snippet = result.hits[0].snippet
    assert "sk-" not in snippet
    assert "CCC" not in snippet
    assert "[REDACTED]" in snippet


def test_a_long_pem_block_is_redacted_before_windowing(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    content = "发布" + "-----BEGIN PRIVATE KEY-----" + "D" * 300 + "-----END PRIVATE KEY-----"
    _write_log(
        sessions,
        "same",
        [_anchor(str(project)), ("user/message", {"content": content})],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="发布",
        limit=5,
    )

    snippet = result.hits[0].snippet
    assert "BEGIN" not in snippet
    assert "DDD" not in snippet
    assert "[REDACTED]" in snippet


def test_truncation_does_not_cut_the_redaction_marker(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    content = "x" * 60 + "发布" + "y" * 128 + "[REDACTED]" + "z" * 50
    _write_log(
        sessions,
        "same",
        [_anchor(str(project)), ("user/message", {"content": content})],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="发布",
        limit=5,
    )

    snippet = result.hits[0].snippet
    assert len(snippet) <= 200
    assert "[REDACT" not in snippet


def test_a_bad_log_is_skipped_but_others_still_return(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        sessions,
        "good",
        [_anchor(str(project)), ("user/message", {"content": "坏日志保留正常"})],
    )
    bad = sessions / "bad.jsonl"
    bad.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "session_id": "bad",
                "seq": 0,
                "ts": _TS,
                "type": "session/start",
                "payload": {"project_root": str(project)},
            },
            ensure_ascii=False,
        )
        + "\n{坏行\n",
        encoding="utf-8",
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="坏日志保留",
        limit=5,
    )

    assert [hit.session_id for hit in result.hits] == ["good"]
    assert result.skipped_unreadable == 1
    assert result.searched == 1


def test_an_old_schema_with_the_needed_fields_is_still_searchable(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    path = _write_log(
        sessions,
        "old-schema",
        [_anchor(str(project)), ("user/message", {"content": "旧结构仍可召回"})],
    )
    path.write_text(
        path.read_text(encoding="utf-8").replace('"schema_version": 1', '"schema_version": 999'),
        encoding="utf-8",
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="旧结构",
        limit=5,
    )

    assert [hit.session_id for hit in result.hits] == ["old-schema"]


def test_only_the_three_record_types_are_searchable(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        sessions,
        "same",
        [
            _anchor(str(project)),
            ("user/message", {"content": "类型词 user"}),
            ("tool/result", {"content": "类型词 tool"}),
            ("model/response", {"content": "类型词 model"}),
            ("tool/call", {"name": "read", "arguments": {"content": "类型词 call"}}),
            ("compaction/summary", {"summary": "类型词 summary"}),
        ],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="类型词",
        limit=10,
    )

    assert {hit.record_type for hit in result.hits} == {
        "user/message",
        "tool/result",
        "model/response",
    }


def test_a_missing_session_dir_is_an_empty_result(tmp_path: Path) -> None:
    result = search(
        session_dir=tmp_path / "nope",
        project_root=str(tmp_path),
        current_session_id="current",
        query="任意",
        limit=5,
    )

    assert result.hits == ()
    assert result.searched == 0


def test_query_boundaries() -> None:
    assert normalize_query("  发布  ") == "发布"
    assert len(normalize_query("x" * MAX_QUERY_CHARS)) == MAX_QUERY_CHARS
    with pytest.raises(ValueError):
        normalize_query(" ")
    with pytest.raises(ValueError):
        normalize_query("x" * (MAX_QUERY_CHARS + 1))
    with pytest.raises(ValueError):
        normalize_query("\x00")
    assert query_pattern("a  b").search("a\nb") is not None
    with pytest.raises(ValueError):
        normalize_query(" ".join(["x"] * (MAX_QUERY_TOKENS + 1)))
    with pytest.raises(ValueError):
        search(
            session_dir=Path("/nonexistent"),
            project_root="/p",
            current_session_id="c",
            query="x",
            limit=0,
        )
    with pytest.raises(ValueError):
        search(
            session_dir=Path("/nonexistent"),
            project_root="/p",
            current_session_id="c",
            query="x",
            limit=MAX_LIMIT + 1,
        )


def test_redaction_does_not_touch_plain_text() -> None:
    assert redact("发布用 tag 触发，没有密钥") == "发布用 tag 触发，没有密钥"


async def _dispatch(
    tmp_path: Path,
    arguments: dict[str, object],
    *,
    session: SessionEnv | None = None,
    sandbox: SandboxLevel = "workspace-write",
    plan_active: bool = False,
) -> DispatchOutcome:
    return await dispatch_call(
        tmp_path,
        "recall",
        arguments,
        registry=ToolRegistry(recall_tool_definitions()),
        session=session,
        sandbox=sandbox,
        plan_active=plan_active,
    )


async def test_tool_returns_hits_and_is_read_only_parallel(tmp_path: Path) -> None:
    project = tmp_path
    _write_log(
        tmp_path,
        "old",
        [_anchor(str(project)), ("user/message", {"content": "上次发布用 tag 触发"})],
    )
    _, env = build_session_env(tmp_path, "current", FixtureProvider(entries=[]))
    definition = recall_tool_definitions()[0]

    outcome = await _dispatch(tmp_path, {"query": "发布用 tag"}, session=env)

    assert outcome.result.outcome == "OK"
    assert "old#" in outcome.result.content
    assert "上次发布用 tag" in outcome.result.content
    assert definition.mutates is False
    assert definition.concurrency == "parallel"
    assert "尽量" in definition.description
    assert "保证移除全部" not in definition.description


async def test_tool_is_allowed_in_read_only_and_plan_mode(tmp_path: Path) -> None:
    _write_log(
        tmp_path,
        "old",
        [_anchor(str(tmp_path)), ("user/message", {"content": "只读也能召回"})],
    )
    _, env = build_session_env(tmp_path, "current", FixtureProvider(entries=[]))

    outcome = await _dispatch(
        tmp_path,
        {"query": "只读也能召回"},
        session=env,
        sandbox="read-only",
        plan_active=True,
    )

    assert outcome.result.outcome == "OK"


async def test_tool_without_a_session_context_fails(tmp_path: Path) -> None:
    outcome = await _dispatch(tmp_path, {"query": "任意"})

    assert outcome.result.outcome == "TOOL_IO_FAILED"


async def test_tool_without_a_discovery_root_returns_zero_hits(tmp_path: Path) -> None:
    _, env = build_session_env(tmp_path, "current", FixtureProvider(entries=[]))
    without_root = replace(env, settings=replace(env.settings, discovery_workspace=None))

    outcome = await _dispatch(tmp_path, {"query": "任意"}, session=without_root)

    assert outcome.result.outcome == "OK"
    assert outcome.result.content == "OK 没有命中（扫描 0 份会话）"


async def test_tool_rejects_invalid_arguments(tmp_path: Path) -> None:
    _, env = build_session_env(tmp_path, "current", FixtureProvider(entries=[]))

    empty = await _dispatch(tmp_path, {"query": ""}, session=env)
    too_many = await _dispatch(tmp_path, {"query": "x", "limit": MAX_LIMIT + 1}, session=env)

    assert empty.result.outcome == "TOOL_ARGS_INVALID"
    assert too_many.result.outcome == "TOOL_ARGS_INVALID"


def test_default_limit_is_five() -> None:
    assert DEFAULT_LIMIT == 5


def test_scan_cap_skips_the_oldest_logs(tmp_path: Path) -> None:
    import os

    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    for index in range(201):
        _write_log(
            sessions,
            f"s{index:03d}",
            [_anchor(str(project)), ("user/message", {"content": "上限词"})],
        )
    os.utime(sessions / "s000.jsonl", (1, 1))

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="上限词",
        limit=20,
    )

    assert result.skipped_over_cap == 1
    assert "s000" not in {hit.session_id for hit in result.hits}


def test_bad_timestamps_do_not_break_the_hit(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        sessions,
        "weird-ts",
        [_anchor(str(project)), ("user/message", {"content": "时间词"})],
    )
    path = sessions / "weird-ts.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    last = json.loads(lines[-1])
    last["ts"] = 123
    lines[-1] = json.dumps(last, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="时间词",
        limit=5,
    )

    assert [hit.session_id for hit in result.hits] == ["weird-ts"]


def test_a_bad_first_line_is_unreadable(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    (sessions / "bad.jsonl").write_text("{坏行\n", encoding="utf-8")

    result = search(
        session_dir=sessions,
        project_root=str(tmp_path),
        current_session_id="current",
        query="任意",
        limit=5,
    )

    assert result.skipped_unreadable == 1


def test_a_start_payload_that_is_not_a_table_has_no_anchor(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    _write_log(sessions, "bad-payload", [("session/start", {"project_root": 1})])

    result = search(
        session_dir=sessions,
        project_root=str(tmp_path),
        current_session_id="current",
        query="任意",
        limit=5,
    )

    assert result.skipped_no_anchor == 1


def test_invalid_utf8_is_unreadable(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    (sessions / "latin.jsonl").write_bytes(b"\xff\xfe\n")

    result = search(
        session_dir=sessions,
        project_root=str(tmp_path),
        current_session_id="current",
        query="任意",
        limit=5,
    )

    assert result.skipped_unreadable == 1


@pytest.mark.parametrize(
    "arguments",
    [
        {"query": "x" * (MAX_QUERY_CHARS + 1)},
        {"query": "\x00"},
        {"query": " ".join(["x"] * (MAX_QUERY_TOKENS + 1))},
        {"query": "x", "limit": 0},
    ],
)
async def test_tool_rejects_each_boundary(tmp_path: Path, arguments: dict[str, object]) -> None:
    _, env = build_session_env(tmp_path, "current", FixtureProvider(entries=[]))

    outcome = await _dispatch(tmp_path, arguments, session=env)

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"


async def test_tool_renders_every_skip_reason(tmp_path: Path) -> None:
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        tmp_path,
        "same",
        [_anchor(str(project)), ("user/message", {"content": "计数词"})],
    )
    _write_log(
        tmp_path,
        "other",
        [_anchor(str(tmp_path / "other")), ("user/message", {"content": "计数词"})],
    )
    _write_log(
        tmp_path,
        "no-anchor",
        [("session/start", {"workspace": "/w"}), ("user/message", {"content": "计数词"})],
    )
    (tmp_path / "bad.jsonl").write_text("{坏行\n", encoding="utf-8")
    _, env = build_session_env(
        tmp_path,
        "current",
        FixtureProvider(entries=[]),
        workspace=project,
    )

    outcome = await _dispatch(tmp_path, {"query": "计数词"}, session=env)

    assert outcome.result.outcome == "OK"
    assert "跳过 1 份其它项目" in outcome.result.content
    assert "跳过 1 份无项目锚" in outcome.result.content
    assert "跳过 1 份不可读" in outcome.result.content
    assert "跳过 1 份当前会话" in outcome.result.content


async def test_tool_maps_a_directory_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import mini_harness.tools.recall as recall_tool
    from mini_harness.recall import RecallIOError

    _, env = build_session_env(tmp_path, "current", FixtureProvider(entries=[]))

    def _fail(**_kwargs: object) -> object:
        raise RecallIOError("boom")

    monkeypatch.setattr(recall_tool, "search", _fail)
    outcome = await _dispatch(tmp_path, {"query": "任意"}, session=env)

    assert outcome.result.outcome == "TOOL_IO_FAILED"


def test_arguments_are_read_only() -> None:
    from mini_harness.tools.recall import RecallArgs

    assert RecallArgs(query="x").mutates() is False


def test_a_bad_timestamp_string_does_not_break_the_hit(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        sessions,
        "bad-ts",
        [_anchor(str(project)), ("user/message", {"content": "坏时间词"})],
    )
    path = sessions / "bad-ts.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    last = json.loads(lines[-1])
    last["ts"] = "not-a-date"
    lines[-1] = json.dumps(last, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="坏时间词",
        limit=5,
    )

    assert [hit.session_id for hit in result.hits] == ["bad-ts"]


def test_anchor_scan_skips_leading_non_start_records(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        sessions,
        "anchor-later",
        [
            ("tool/call", {"name": "read", "arguments": {}}),
            _anchor(str(project)),
            ("user/message", {"content": "锚在后面也能召回"}),
        ],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="锚在后面",
        limit=5,
    )

    assert [hit.session_id for hit in result.hits] == ["anchor-later"]


def test_a_non_table_start_payload_has_no_anchor(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    _write_log(sessions, "bad-payload", [("session/start", "oops")])

    result = search(
        session_dir=sessions,
        project_root=str(tmp_path),
        current_session_id="current",
        query="任意",
        limit=5,
    )

    assert result.skipped_no_anchor == 1


def test_a_log_without_session_start_has_no_anchor(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    _write_log(sessions, "no-start", [("user/message", {"content": "没有锚"})])

    result = search(
        session_dir=sessions,
        project_root=str(tmp_path),
        current_session_id="current",
        query="没有锚",
        limit=5,
    )

    assert result.skipped_no_anchor == 1


def test_window_boundaries_do_not_leave_a_partial_marker(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    project = tmp_path / "p"
    project.mkdir()
    _write_log(
        sessions,
        "start-cut",
        [
            _anchor(str(project)),
            ("user/message", {"content": "x" * 105 + "[REDACTED]" + "y" * 55 + "发布" + "tail"}),
        ],
    )
    _write_log(
        sessions,
        "end-cut",
        [
            _anchor(str(project)),
            ("user/message", {"content": "发布" + "y" * 133 + "[REDACTED]" + "z" * 50}),
        ],
    )

    result = search(
        session_dir=sessions,
        project_root=str(project),
        current_session_id="current",
        query="发布",
        limit=5,
    )

    snippets = {hit.session_id: hit.snippet for hit in result.hits}
    assert "CTED]" not in snippets["start-cut"]
    assert "[REDACT" not in snippets["end-cut"]
    assert "[REDACTED]" not in snippets["start-cut"]
