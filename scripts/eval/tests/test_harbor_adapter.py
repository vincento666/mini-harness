from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ADAPTER = REPO / "scripts" / "eval" / "harbor_adapter.py"
BOOTSTRAP = "from mini_harness.cli.main import main; raise SystemExit(main())"


def minihns_command() -> str:
    return f'{sys.executable} -c "{BOOTSTRAP}"'


def run_adapter(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    merged.pop("OPENROUTER_API_KEY", None)
    if env:
        merged.update(env)
    return subprocess.run(
        [sys.executable, str(ADAPTER), *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
        env=merged,
    )


def make_layout(tmp_path: Path) -> tuple[Path, Path, Path]:
    workspace = tmp_path / "app"
    workspace.mkdir()
    (workspace / "note.md").write_text("hello\n", encoding="utf-8")
    instruction = workspace / "instruction.md"
    instruction.write_text("Read note.md and stop.\n", encoding="utf-8")
    logs = tmp_path / "logs"
    return workspace, instruction, logs


def write_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "mock.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "done",
                    "finish_reason": "stop",
                    "usage": {"input_tokens": 5, "output_tokens": 2},
                    "deltas": ["do", "ne"],
                }
            ]
        ),
        encoding="utf-8",
    )
    return fixture


def test_missing_instruction_is_rejected(tmp_path: Path) -> None:
    workspace, _instruction, logs = make_layout(tmp_path)
    result = run_adapter(
        "--workspace",
        str(workspace),
        "--instruction-file",
        str(tmp_path / "missing.md"),
        "--logs-dir",
        str(logs),
        "--minihns-command",
        minihns_command(),
    )
    assert result.returncode != 0
    assert "instruction" in result.stderr.lower()


def test_mock_run_writes_logs_and_result(tmp_path: Path) -> None:
    workspace, instruction, logs = make_layout(tmp_path)
    fixture = write_fixture(tmp_path)
    result = run_adapter(
        "--workspace",
        str(workspace),
        "--instruction-file",
        str(instruction),
        "--logs-dir",
        str(logs),
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        "--minihns-command",
        minihns_command(),
    )
    assert result.returncode == 0, result.stderr
    result_path = logs / "agent_result.json"
    assert result_path.is_file()
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["exit_code"] == 0
    assert payload["timed_out"] is False
    assert payload["session_logs"]
    assert list(logs.glob("*.jsonl"))
    assert not (logs / "verifier").exists()
    assert not (logs / "reward.txt").exists()
    assert "success" not in payload
    assert "reward" not in payload
    session_text = next(logs.glob("*.jsonl")).read_text(encoding="utf-8")
    assert '"streamed": true' in session_text


def test_timeout_terminates_and_marks_result(tmp_path: Path) -> None:
    workspace, instruction, logs = make_layout(tmp_path)
    result = run_adapter(
        "--workspace",
        str(workspace),
        "--instruction-file",
        str(instruction),
        "--logs-dir",
        str(logs),
        "--timeout-sec",
        "1",
        "--minihns-command",
        f'{sys.executable} -c "import time; time.sleep(5)"',
    )
    assert result.returncode == 124
    payload = json.loads((logs / "agent_result.json").read_text(encoding="utf-8"))
    assert payload["timed_out"] is True
    assert payload["exit_code"] is None


def test_secret_is_redacted_in_logs(tmp_path: Path) -> None:
    workspace, instruction, logs = make_layout(tmp_path)
    secret = "sk-testsecret12345"
    result = run_adapter(
        "--workspace",
        str(workspace),
        "--instruction-file",
        str(instruction),
        "--logs-dir",
        str(logs),
        "--minihns-command",
        f'{sys.executable} -c "import os,sys; sys.stderr.write(os.environ.get(\'OPENROUTER_API_KEY\',\'\'))"',
        env={"OPENROUTER_API_KEY": secret},
    )
    assert result.returncode == 0
    combined = (logs / "agent.stderr.log").read_text(encoding="utf-8")
    assert secret not in combined
    assert "[REDACTED]" in combined


def test_secret_pattern_is_redacted_even_when_not_in_env(tmp_path: Path) -> None:
    """env 值之外的 `sk-` 形态也要按模式脱敏，不能只靠替换环境变量值。"""

    workspace, instruction, logs = make_layout(tmp_path)
    literal = "sk-not-in-env-123456"
    printer = tmp_path / "print_secret.py"
    printer.write_text(f"import sys; sys.stderr.write({literal!r})\n", encoding="utf-8")
    result = run_adapter(
        "--workspace",
        str(workspace),
        "--instruction-file",
        str(instruction),
        "--logs-dir",
        str(logs),
        "--minihns-command",
        f"{sys.executable} {printer}",
    )
    assert result.returncode == 0
    combined = (logs / "agent.stderr.log").read_text(encoding="utf-8")
    assert literal not in combined
    assert "[REDACTED]" in combined


def test_proxy_is_forwarded_to_minihns(tmp_path: Path) -> None:
    workspace, instruction, logs = make_layout(tmp_path)
    echo_args = tmp_path / "echo_args.py"
    echo_args.write_text("import sys; print(sys.argv[1:])\n", encoding="utf-8")
    result = run_adapter(
        "--workspace",
        str(workspace),
        "--instruction-file",
        str(instruction),
        "--logs-dir",
        str(logs),
        "--proxy",
        "http://host.docker.internal:7890",
        "--minihns-command",
        f"{sys.executable} {echo_args}",
    )
    assert result.returncode == 0
    logged = (logs / "agent.stdout.log").read_text(encoding="utf-8")
    assert "--proxy" in logged
    assert "http://host.docker.internal:7890" in logged


def test_relative_fixture_path_is_resolved_for_the_child(tmp_path: Path) -> None:
    """adapter 的子进程 cwd 是 workspace，相对 fixture 必须先 resolve 成绝对路径。"""

    workspace, instruction, logs = make_layout(tmp_path)
    fixture = write_fixture(tmp_path)
    relative = os.path.relpath(fixture, REPO)
    result = run_adapter(
        "--workspace",
        str(workspace),
        "--instruction-file",
        str(instruction),
        "--logs-dir",
        str(logs),
        "--provider",
        "mock",
        "--fixture",
        relative,
        "--minihns-command",
        minihns_command(),
    )
    assert result.returncode == 0, result.stderr
    assert json.loads((logs / "agent_result.json").read_text(encoding="utf-8"))["exit_code"] == 0
