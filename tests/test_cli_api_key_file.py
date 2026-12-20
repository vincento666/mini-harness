"""seam ⑥：`--api-key-file` 的黑盒判据——优先级、显式缺失失败、值不漏进输出与日志。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cli_blackbox import _cli, _FakeEndpoint

_KEY_ENV = "MINIHNS_TEST_KEY"
_FILE_VALUE = "sk-file-0123456789abcdef"
_ENV_VALUE = "sk-env-0123456789abcdef"

_STOP_BODY: dict[str, Any] = {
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


def _run(tmp_path: Path, base_url: str, *extra: str, env: dict[str, str] | None = None) -> Any:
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
        _KEY_ENV,
        "--session-dir",
        str(tmp_path),
        "--yes",
        *extra,
        cwd=tmp_path,
        env=env,
    )


def test_explicit_key_file_is_used_and_never_printed(tmp_path: Path) -> None:
    keys = tmp_path / "keys.env"
    keys.write_text(f"# 注释\nexport {_KEY_ENV}={_FILE_VALUE}\n", encoding="utf-8")
    with _FakeEndpoint(status=200, body=_STOP_BODY) as endpoint:
        result = _run(tmp_path, endpoint.base_url, "--api-key-file", str(keys), env={_KEY_ENV: ""})

        assert result.returncode == 0, result.stderr
        assert endpoint.requests[0]["authorization"] == f"Bearer {_FILE_VALUE}"
    logs = list(tmp_path.glob("*.jsonl"))
    assert len(logs) == 1
    for surface in (result.stdout, result.stderr, logs[0].read_text(encoding="utf-8")):
        assert _FILE_VALUE not in surface


def test_inherited_env_beats_the_key_file(tmp_path: Path) -> None:
    keys = tmp_path / "keys.env"
    keys.write_text(f"{_KEY_ENV}={_FILE_VALUE}\n", encoding="utf-8")
    with _FakeEndpoint(status=200, body=_STOP_BODY) as endpoint:
        result = _run(
            tmp_path, endpoint.base_url, "--api-key-file", str(keys), env={_KEY_ENV: _ENV_VALUE}
        )

        assert result.returncode == 0, result.stderr
        assert endpoint.requests[0]["authorization"] == f"Bearer {_ENV_VALUE}"
    assert _ENV_VALUE not in result.stdout + result.stderr


def test_missing_explicit_file_is_exit_2_and_creates_no_log(tmp_path: Path) -> None:
    with _FakeEndpoint(status=200, body=_STOP_BODY) as endpoint:
        result = _run(
            tmp_path, endpoint.base_url, "--api-key-file", str(tmp_path / "missing.env"), env={}
        )

        assert endpoint.requests == []
    assert result.returncode == 2
    assert "CREDENTIALS_UNAVAILABLE" in result.stderr
    assert list(tmp_path.glob("*.jsonl")) == []


def test_default_env_under_the_user_home_is_the_last_layer(tmp_path: Path) -> None:
    home = tmp_path / ".minihns-home"
    home.mkdir()
    (home / ".env").write_text(f"{_KEY_ENV}={_FILE_VALUE}\n", encoding="utf-8")
    with _FakeEndpoint(status=200, body=_STOP_BODY) as endpoint:
        result = _run(tmp_path, endpoint.base_url, env={})

        assert result.returncode == 0, result.stderr
        assert endpoint.requests[0]["authorization"] == f"Bearer {_FILE_VALUE}"
