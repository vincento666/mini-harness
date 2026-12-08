"""seam ⑥：`--os-write-deny` 的真实 CLI 黑盒（macOS Seatbelt；其余平台跳过）。"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from cli_blackbox import _cli
from mini_harness.events import read_events

MACOS = sys.platform == "darwin"
# 系统临时目录是可写根，所以「工作区之外」要选一个不在临时区的位置。
OUTSIDE_BASE = Path("/private/var/tmp") if MACOS else Path("/var/tmp")


def _fixture(tmp_path: Path, command: str) -> Path:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "",
                    "finish_reason": "tool_calls",
                    "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": command}}],
                },
                {"content": "好", "finish_reason": "stop"},
            ]
        ),
        encoding="utf-8",
    )
    return fixture


@pytest.mark.skipif(not MACOS, reason="Seatbelt 只在 macOS 上可用")
def test_workspace_write_inside_succeeds_and_outside_is_denied(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    outside = OUTSIDE_BASE / f"m15b-cli-{os.getpid()}-{tmp_path.name}.txt"
    outside.unlink(missing_ok=True)
    fixture = _fixture(tmp_path, f"echo inside > inside.txt && echo nope > {outside}")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        "--session-dir",
        str(tmp_path / "sessions"),
        "--sandbox",
        "workspace-write",
        "--os-write-deny",
        "--yes",
        cwd=tmp_path,
        workspace=workspace,
    )

    assert result.returncode == 0, result.stderr
    assert (workspace / "inside.txt").read_text(encoding="utf-8") == "inside\n"
    assert not outside.exists()

    records = read_events(next((tmp_path / "sessions").glob("*.jsonl")))
    assert isinstance(records, list)
    start = next(record for record in records if record.type == "session/start")
    assert start.payload["os_write_deny"] is True
    assert [record for record in records if record.type == "error/fence"] == []


@pytest.mark.skipif(not MACOS, reason="Seatbelt 只在 macOS 上可用")
def test_danger_full_access_bypasses_the_layer(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    outside = OUTSIDE_BASE / f"m15b-cli-{os.getpid()}-{tmp_path.name}.txt"
    outside.unlink(missing_ok=True)
    fixture = _fixture(tmp_path, f"echo nope > {outside}")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        "--session-dir",
        str(tmp_path / "sessions"),
        "--sandbox",
        "danger-full-access",
        "--os-write-deny",
        "--yes",
        cwd=tmp_path,
        workspace=workspace,
    )

    assert result.returncode == 0, result.stderr
    assert outside.exists()


def test_without_the_flag_the_default_is_false(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    fixture = _fixture(tmp_path, "echo hi")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        "--session-dir",
        str(tmp_path / "sessions"),
        "--yes",
        cwd=tmp_path,
        workspace=workspace,
    )

    assert result.returncode == 0, result.stderr
    records = read_events(next((tmp_path / "sessions").glob("*.jsonl")))
    assert isinstance(records, list)
    start = next(record for record in records if record.type == "session/start")
    assert start.payload["os_write_deny"] is False
