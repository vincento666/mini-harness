"""seam ⑥：`--api-key-file` 与受管凭据在真实 CLI 子进程里的行为。

判据钉「值」：请求头里的密钥、退出码、日志里没有密钥、bash 子进程环境里没有密钥。
端点用只监听 loopback 的假 server，不需要真实密钥，也不联网。
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from cli_blackbox import _cli, _FakeEndpoint
from test_cli_host import _free_port

KEY_NAME = "MINIHNS_CREDENTIALS_TEST_KEY"
SECRET = "sk-explicit-file-0123456789"
ENV_SECRET = "sk-inherited-env-0123456789"

_STOP_BODY = {
    "id": "chatcmpl-1",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "完成", "tool_calls": []},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
}

_BASH_BODY = {
    "id": "chatcmpl-2",
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "call-1",
                        "type": "function",
                        "function": {"name": "bash", "arguments": json.dumps({"command": "env"})},
                    }
                ],
            },
            "finish_reason": "tool_calls",
        }
    ],
    "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
}


def _run(
    tmp_path: Path,
    base_url: str,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    child_env = {k: v for k, v in os.environ.items() if k != KEY_NAME}
    child_env.update(env or {})
    return _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "openai",
        "--base-url",
        base_url,
        "--model",
        "test-model",
        "--api-key-env",
        KEY_NAME,
        "--max-steps",
        "2",
        "--session-dir",
        str(tmp_path),
        "--yes",
        *args,
        cwd=tmp_path,
        env=child_env,
    )


def _log_text(tmp_path: Path) -> str:
    logs = list(tmp_path.glob("*.jsonl"))
    assert len(logs) == 1, "应当只有一份 session 日志"
    return logs[0].read_text(encoding="utf-8")


def test_explicit_key_file_supplies_the_key(tmp_path: Path) -> None:
    key_file = tmp_path / "keys.env"
    key_file.write_text(f'# 注释\nexport {KEY_NAME}="{SECRET}"\n', encoding="utf-8")

    with _FakeEndpoint(status=200, body=_STOP_BODY) as endpoint:
        result = _run(tmp_path, endpoint.base_url, "--api-key-file", str(key_file))

    assert result.returncode == 0, result.stderr
    assert endpoint.requests[0]["authorization"] == f"Bearer {SECRET}"
    assert SECRET not in result.stdout
    assert SECRET not in result.stderr
    assert SECRET not in _log_text(tmp_path)


def test_explicit_key_file_missing_exits_2_without_log(tmp_path: Path) -> None:
    missing = tmp_path / "nope.env"

    with _FakeEndpoint(status=200, body=_STOP_BODY) as endpoint:
        result = _run(tmp_path, endpoint.base_url, "--api-key-file", str(missing))

    assert result.returncode == 2
    assert "CREDENTIALS_UNAVAILABLE" in result.stderr
    assert endpoint.requests == []
    assert list(tmp_path.glob("*.jsonl")) == []


def test_explicit_key_file_bad_format_exits_2_without_log(tmp_path: Path) -> None:
    key_file = tmp_path / "keys.env"
    key_file.write_text(f"{KEY_NAME}={SECRET}\n这不是键值对\n", encoding="utf-8")

    with _FakeEndpoint(status=200, body=_STOP_BODY) as endpoint:
        result = _run(tmp_path, endpoint.base_url, "--api-key-file", str(key_file))

    assert result.returncode == 2
    assert "CREDENTIALS_UNAVAILABLE" in result.stderr
    assert SECRET not in result.stderr
    assert endpoint.requests == []
    assert list(tmp_path.glob("*.jsonl")) == []


def test_inherited_env_wins_over_key_file(tmp_path: Path) -> None:
    key_file = tmp_path / "keys.env"
    key_file.write_text(f"{KEY_NAME}={SECRET}\n", encoding="utf-8")

    with _FakeEndpoint(status=200, body=_STOP_BODY) as endpoint:
        result = _run(
            tmp_path,
            endpoint.base_url,
            "--api-key-file",
            str(key_file),
            env={KEY_NAME: ENV_SECRET},
        )

    assert result.returncode == 0, result.stderr
    assert endpoint.requests[0]["authorization"] == f"Bearer {ENV_SECRET}"


def test_host_rejects_a_missing_key_file_at_startup(tmp_path: Path) -> None:
    missing = tmp_path / "nope.env"

    result = _cli(
        "host",
        "--http",
        "--port",
        str(_free_port()),
        "--api-key-file",
        str(missing),
        cwd=tmp_path,
        env={"MINIHNS_HOST_TOKEN": "t" * 40},
    )

    assert result.returncode == 2
    assert "CREDENTIALS_UNAVAILABLE" in result.stderr
    assert str(missing) in result.stderr


def test_managed_key_never_reaches_bash_subprocess_env(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (home / ".credentials.yaml").write_text(
        f'version: 1\nrefs:\n  {KEY_NAME}: "{SECRET}"\n', encoding="utf-8"
    )
    os.chmod(home / ".credentials.yaml", 0o600)

    with _FakeEndpoint(status=200, body=_BASH_BODY) as endpoint:
        result = _run(tmp_path, endpoint.base_url, env={"MINIHNS_HOME": str(home)})

    assert result.returncode == 0, result.stderr
    # 密钥用于请求头，且只出现在请求头里：日志（含 bash 的 `env` 输出）里没有它。
    assert endpoint.requests[0]["authorization"] == f"Bearer {SECRET}"
    log = _log_text(tmp_path)
    assert "bash" in log
    assert SECRET not in log
    assert f"{KEY_NAME}=" not in log
    assert SECRET not in result.stdout
    assert SECRET not in result.stderr


def test_inherited_env_key_never_reaches_bash_subprocess_env(tmp_path: Path) -> None:
    # 密钥只在继承环境里（不在受管文件里）：自定义 `--api-key-env` 名同样要从子进程剔除。
    with _FakeEndpoint(status=200, body=_BASH_BODY) as endpoint:
        result = _run(tmp_path, endpoint.base_url, env={KEY_NAME: ENV_SECRET})

    assert result.returncode == 0, result.stderr
    assert endpoint.requests[0]["authorization"] == f"Bearer {ENV_SECRET}"
    log = _log_text(tmp_path)
    assert "bash" in log
    assert f"{KEY_NAME}=" not in log
    assert ENV_SECRET not in log
    assert ENV_SECRET not in result.stdout
    assert ENV_SECRET not in result.stderr
