"""seam ⑥：配置层黑盒（子进程）。"""

from __future__ import annotations

import json
import os
from pathlib import Path

from cli_blackbox import _cli
from mini_harness.tools.schedule_tools import SCHEDULE_TOOL_NAMES
from paths import HELLO_SCENARIO

_NO_KEY_ENV = "MINIHNS_CONFIG_TEST_KEY"


def _session_records(cwd: Path) -> list[dict[str, object]]:
    """读 cwd/sessions 下唯一那份日志的全部记录。"""
    path = next(iter(sorted((cwd / "sessions").glob("*.jsonl"))))
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _start_payload(cwd: Path) -> dict[str, object]:
    records = _session_records(cwd)
    start = next(record for record in records if record["type"] == "session/start")
    payload = start["payload"]
    assert isinstance(payload, dict)
    return payload


def test_an_explicit_config_file_sets_the_settings(tmp_path: Path) -> None:
    root_config = tmp_path / "mini.config.toml"
    root_config.write_text("max_steps = 9\n", encoding="utf-8")
    explicit = tmp_path / "elsewhere" / "other.toml"
    explicit.parent.mkdir(parents=True)
    explicit.write_text("max_steps = 3\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--config",
        str(explicit),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert _start_payload(tmp_path)["max_steps"] == 3


def test_no_config_file_means_builtin_defaults(tmp_path: Path) -> None:
    """守卫判据：没有配置文件时，有效参数就是内置默认，形状与 M5 之后逐字相同。"""
    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    payload = _start_payload(tmp_path)
    assert payload["provider"] == "mock"
    assert payload["max_steps"] == 8
    assert payload["window"] == 128000
    assert payload["reserve"] == 8192
    assert payload["sandbox"] == "workspace-write"
    assert payload["approval"] == "auto"
    assert payload["append_system_prompt"] == ""
    assert "base_url" not in payload
    assert "model" not in payload
    assert "api_key_env" not in payload
    assert payload["tools"] == [
        "read",
        "write",
        "edit",
        "glob",
        "grep",
        "bash",
        "subagent",
        "skill",
        "exit_plan_mode",
        "todo",
        "get_todos",
        "get_goal",
        "create_goal",
        "update_goal",
        "memory",
        "memory_write_topic",
        *SCHEDULE_TOOL_NAMES,
    ]


def test_the_workspace_root_config_file_is_picked_up(tmp_path: Path) -> None:
    (tmp_path / "mini.config.toml").write_text("max_steps = 3\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert _start_payload(tmp_path)["max_steps"] == 3


def test_a_missing_explicit_config_file_is_an_argument_error(tmp_path: Path) -> None:
    missing = tmp_path / "absent.toml"

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--config",
        str(missing),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert str(missing) in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_a_malformed_config_file_is_an_argument_error(tmp_path: Path) -> None:
    config = tmp_path / "mini.config.toml"
    config.write_text("max_steps = = 3\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "line 1" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_an_unknown_key_is_an_argument_error(tmp_path: Path) -> None:
    config = tmp_path / "mini.config.toml"
    config.write_text('mode = "yolo"\n', encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "mode" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_the_goal_policy_is_not_a_config_key(tmp_path: Path) -> None:
    """政策版本由内置常量决定，配置关不掉也改不了（goal-round-pacing / cli 规格）。"""
    config = tmp_path / "mini.config.toml"
    config.write_text('goal_policy = "off"\n', encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "goal_policy" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_a_wrong_typed_value_is_an_argument_error(tmp_path: Path) -> None:
    config = tmp_path / "mini.config.toml"
    config.write_text('max_steps = "three"\n', encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "max_steps" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_prompt_in_the_config_file_is_an_argument_error(tmp_path: Path) -> None:
    config = tmp_path / "mini.config.toml"
    config.write_text('prompt = "任务"\n', encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "另一个任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "prompt" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_a_literal_api_key_in_the_config_file_is_an_argument_error(tmp_path: Path) -> None:
    config = tmp_path / "mini.config.toml"
    config.write_text('api_key = "sk-secret"\n', encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "api_key" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_an_empty_config_file_equals_no_config_file(tmp_path: Path) -> None:
    (tmp_path / "mini.config.toml").write_text("", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert _start_payload(tmp_path)["max_steps"] == 8


def test_the_config_file_overrides_builtin_defaults(tmp_path: Path) -> None:
    (tmp_path / "mini.config.toml").write_text("max_steps = 3\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert _start_payload(tmp_path)["max_steps"] == 3


def test_the_cli_flag_overrides_the_config_file(tmp_path: Path) -> None:
    (tmp_path / "mini.config.toml").write_text("max_steps = 3\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--max-steps",
        "5",
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert _start_payload(tmp_path)["max_steps"] == 5


def test_a_flag_equal_to_the_builtin_default_is_still_explicit(tmp_path: Path) -> None:
    """`--max-steps 8` 与「没给 flag 而内置默认也是 8」是两层不同的事实：显式给的那层赢。"""
    (tmp_path / "mini.config.toml").write_text("max_steps = 3\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--max-steps",
        "8",
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert _start_payload(tmp_path)["max_steps"] == 8


def test_a_config_value_below_a_bound_is_an_argument_error(tmp_path: Path) -> None:
    (tmp_path / "mini.config.toml").write_text("window = 0\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "window" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_a_config_file_setting_a_provider_selects_that_provider(tmp_path: Path) -> None:
    """配置写 `provider = "openai"` 且命令行没给 `--provider`：走的是 openai 那一支。

    判据用「openai 与 `--fixture` 互斥」这条错误来观察走了哪一支——它不需要真发请求。
    """
    (tmp_path / "mini.config.toml").write_text('provider = "openai"\n', encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "fixture" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_the_configured_tool_whitelist_reaches_payload_and_model_request(tmp_path: Path) -> None:
    (tmp_path / "mini.config.toml").write_text('tools = ["read", "grep"]\n', encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    records = _session_records(tmp_path)
    start = next(record for record in records if record["type"] == "session/start")
    request = next(record for record in records if record["type"] == "model/request")
    assert start["payload"]["tools"] == ["read", "grep"]
    assert request["payload"]["tools"] == ["read", "grep"]


def test_an_unknown_tool_name_in_the_config_is_an_argument_error(tmp_path: Path) -> None:
    (tmp_path / "mini.config.toml").write_text('tools = ["read", "web_search"]\n', encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "web_search" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_a_boolean_where_a_number_is_expected_is_an_argument_error(tmp_path: Path) -> None:
    config = tmp_path / "mini.config.toml"
    config.write_text("max_steps = true\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "max_steps" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_the_same_cli_under_two_config_files_yields_different_payloads(tmp_path: Path) -> None:
    """完成判据：命令行一字不差，配置文件换一份，payload 就跟着换。"""
    with_config = tmp_path / "with-config"
    without_config = tmp_path / "no-config"
    with_config.mkdir()
    without_config.mkdir()
    (with_config / "mini.config.toml").write_text(
        'max_steps = 2\ntools = ["read"]\n', encoding="utf-8"
    )

    argv = (
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
    )
    configured = _cli(*argv, cwd=with_config)
    plain = _cli(*argv, cwd=without_config)

    assert configured.returncode == 0, configured.stderr
    assert plain.returncode == 0, plain.stderr
    assert _start_payload(with_config)["max_steps"] == 2
    assert _start_payload(without_config)["max_steps"] == 8
    assert _start_payload(with_config)["tools"] == ["read"]
    assert _start_payload(without_config)["tools"] == [
        "read",
        "write",
        "edit",
        "glob",
        "grep",
        "bash",
        "subagent",
        "skill",
        "exit_plan_mode",
        "todo",
        "get_todos",
        "get_goal",
        "create_goal",
        "update_goal",
        "memory",
        "memory_write_topic",
        *SCHEDULE_TOOL_NAMES,
    ]


def test_a_missing_required_item_leaves_no_log_file(tmp_path: Path) -> None:
    """完成判据：缺必需项时目录里一个文件都不多——既有的日志也不动。"""
    key_case = tmp_path / "key"
    toml_case = tmp_path / "toml"
    for directory in (key_case, toml_case):
        (directory / "sessions").mkdir(parents=True)
        (directory / "sessions" / "existing.jsonl").write_text(
            '{"type":"session/start"}\n', encoding="utf-8"
        )
    (toml_case / "mini.config.toml").write_text("max_steps = [1, 2", encoding="utf-8")

    before = sorted(path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*"))

    env = dict(os.environ)
    env.pop(_NO_KEY_ENV, None)
    missing_key = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "openai",
        "--base-url",
        "http://127.0.0.1:9/v1",
        "--api-key-env",
        _NO_KEY_ENV,
        "--yes",
        cwd=key_case,
        env=env,
    )
    broken_toml = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=toml_case,
    )

    after = sorted(path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*"))
    assert missing_key.returncode == 2
    assert "INVALID_ARGUMENT" in missing_key.stderr
    assert _NO_KEY_ENV in missing_key.stderr
    assert broken_toml.returncode == 2
    assert "INVALID_ARGUMENT" in broken_toml.stderr
    assert after == before


def test_a_config_path_that_is_not_a_file_is_an_argument_error(tmp_path: Path) -> None:
    """`--config` 指向目录：也是参数错误，不是 traceback 与退出码 1。"""
    directory = tmp_path / "configs"
    directory.mkdir()

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--config",
        str(directory),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2, result.stderr
    assert "INVALID_ARGUMENT" in result.stderr
    assert str(directory) in result.stderr
    assert not list((tmp_path / "sessions").glob("*.jsonl"))


def test_a_fence_level_outside_the_vocabulary_is_an_argument_error(tmp_path: Path) -> None:
    """档位与审批的词表由围栏规定：配置文件不能往词表外面写。"""
    cases: dict[str, str] = {"sandbox": 'sandbox = "banana"', "approval": 'approval = "yolo"'}
    for name, line in cases.items():
        case = tmp_path / name
        case.mkdir()
        (case / "mini.config.toml").write_text(f"{line}\n", encoding="utf-8")

        result = _cli(
            "run",
            "-p",
            "任务",
            "--provider",
            "mock",
            "--fixture",
            str(HELLO_SCENARIO),
            "--yes",
            cwd=case,
        )

        assert result.returncode == 2, f"{name}: {result.stderr}"
        assert "INVALID_ARGUMENT" in result.stderr
        assert name in result.stderr

    assert not list(tmp_path.rglob("*.jsonl"))


def test_zero_goal_rounds_is_an_argument_error(tmp_path: Path) -> None:
    config = tmp_path / "mini.config.toml"
    config.write_text("[goal]\nmax_rounds = 0\n", encoding="utf-8")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--config",
        str(config),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_threshold_above_the_cap_is_an_argument_error(tmp_path: Path) -> None:
    config = tmp_path / "mini.config.toml"
    config.write_text(
        "[goal]\nmax_rounds = 2\nblocked_after_consecutive_rounds = 3\n", encoding="utf-8"
    )

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--config",
        str(config),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "blocked_after_consecutive_rounds" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def _run_with_config(tmp_path: Path, body: str) -> object:
    (tmp_path / "mini.config.toml").write_text(body, encoding="utf-8")
    return _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )


def test_memory_recall_is_off_by_default(tmp_path: Path) -> None:
    """默认关闭：模型面与 session/start.tools 都不含 recall。"""
    result = _run_with_config(tmp_path, "")

    assert result.returncode == 0, result.stderr
    tools = _start_payload(tmp_path)["tools"]
    assert isinstance(tools, list)
    assert "recall" not in tools


def test_memory_recall_can_be_enabled(tmp_path: Path) -> None:
    result = _run_with_config(tmp_path, "[memory]\nrecall = true\n")

    assert result.returncode == 0, result.stderr
    tools = _start_payload(tmp_path)["tools"]
    assert isinstance(tools, list)
    assert "recall" in tools


def test_memory_unknown_key_is_an_argument_error(tmp_path: Path) -> None:
    result = _run_with_config(tmp_path, "[memory]\nrecall = true\nsearch = true\n")

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "search" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_memory_recall_wrong_type_is_an_argument_error(tmp_path: Path) -> None:
    result = _run_with_config(tmp_path, '[memory]\nrecall = "yes"\n')

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "recall" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_recall_in_the_whitelist_requires_the_switch(tmp_path: Path) -> None:
    """关闭时 recall 不在目录里，白名单写它就是未注册工具名。"""
    result = _run_with_config(tmp_path, 'tools = ["read", "recall"]\n')

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "recall" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_recall_in_a_preset_requires_the_switch(tmp_path: Path) -> None:
    result = _run_with_config(
        tmp_path,
        '[subagent.presets.worker]\ntools = ["read", "recall"]\n',
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "recall" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_the_legacy_preset_table_warns_on_stderr(tmp_path: Path) -> None:
    """seam ⑥：v1 preset 表照常能跑（退出码 0），但 stderr 两行告警：deprecated 与 conflict。"""
    result = _run_with_config(
        tmp_path,
        """
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]

[subagent]
allowed_presets = ["explorer", "legacy"]

[subagent.presets.explorer]
tools = ["read", "glob"]

[subagent.presets.legacy]
tools = ["read"]
""",
    )

    assert result.returncode == 0, result.stderr
    assert "config.preset_deprecated" in result.stderr
    assert "config.preset_conflict" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) != []


def test_schedule_integration_defaults_keep_the_six_tools(tmp_path: Path) -> None:
    """缺省（不写该段）：六个 `schedule_*` 工具与加本配置段之前逐项相同（已裁 P-1）。"""
    result = _run_with_config(tmp_path, "")

    assert result.returncode == 0, result.stderr
    tools = _start_payload(tmp_path)["tools"]
    assert isinstance(tools, list)
    assert [name for name in tools if name.startswith("schedule_")] == list(SCHEDULE_TOOL_NAMES)


def test_schedule_integration_valid_section_is_accepted(tmp_path: Path) -> None:
    result = _run_with_config(
        tmp_path,
        '[integrations.schedule]\nenabled = true\nurl = "http://127.0.0.1:3210"\ntimeout = 5\n',
    )

    assert result.returncode == 0, result.stderr
    tools = _start_payload(tmp_path)["tools"]
    assert isinstance(tools, list)
    assert [name for name in tools if name.startswith("schedule_")] == list(SCHEDULE_TOOL_NAMES)


def test_schedule_integration_disabled_drops_the_six_tools(tmp_path: Path) -> None:
    """`enabled = false`：`session/start.payload.tools` 一个都不含（已裁 P-2 的工具面一半）。"""
    result = _run_with_config(tmp_path, "[integrations.schedule]\nenabled = false\n")

    assert result.returncode == 0, result.stderr
    tools = _start_payload(tmp_path)["tools"]
    assert isinstance(tools, list)
    assert [name for name in tools if name.startswith("schedule_")] == []


def test_schedule_integration_bad_shapes_are_argument_errors(tmp_path: Path) -> None:
    """未知键/子段 → `CONFIG_UNKNOWN_KEY`；类型与形状不对 → `CONFIG_INVALID_VALUE`；都不建日志。"""
    cases: tuple[tuple[str, str, str | None], ...] = (
        ("[integrations.schedule]\nretries = 3\n", "retries", "CONFIG_UNKNOWN_KEY"),
        ("[integrations.calendar]\nenabled = true\n", "calendar", "CONFIG_UNKNOWN_KEY"),
        ("[integrations]\nschedule = 1\n", "integrations.schedule", "CONFIG_INVALID_VALUE"),
        ('[integrations.schedule]\nurl = "http://10.0.0.5:3210"\n', "url", "CONFIG_INVALID_VALUE"),
        (
            '[integrations.schedule]\nurl = "http://127.0.0.1:3210/api"\n',
            "url",
            "CONFIG_INVALID_VALUE",
        ),
        # url 只接受 scheme://host[:port]：带 userinfo / query / fragment 一律拒（变异 M7 补判据）。
        (
            '[integrations.schedule]\nurl = "http://user:pw@127.0.0.1:3210"\n',
            "url",
            "CONFIG_INVALID_VALUE",
        ),
        (
            '[integrations.schedule]\nurl = "http://127.0.0.1:3210?x=1"\n',
            "url",
            "CONFIG_INVALID_VALUE",
        ),
        (
            '[integrations.schedule]\nurl = "http://127.0.0.1:3210#frag"\n',
            "url",
            "CONFIG_INVALID_VALUE",
        ),
        ("[integrations.schedule]\ntimeout = true\n", "timeout", "CONFIG_INVALID_VALUE"),
        ("[integrations.schedule]\ntimeout = 0\n", "timeout", "CONFIG_INVALID_VALUE"),
        ("[integrations.schedule]\ntimeout = -1\n", "timeout", "CONFIG_INVALID_VALUE"),
        ('[integrations.schedule]\nenabled = "yes"\n', "enabled", "CONFIG_INVALID_VALUE"),
        # 关闭时仍校验 url / timeout：不是静默忽略（任务 1.3）。
        (
            "[integrations.schedule]\nenabled = false\ntimeout = 0\n",
            "timeout",
            "CONFIG_INVALID_VALUE",
        ),
    )
    for index, (body, needle, code) in enumerate(cases):
        case = tmp_path / f"case-{index}"
        case.mkdir()
        result = _run_with_config(case, body)

        assert result.returncode == 2, body
        assert "INVALID_ARGUMENT" in result.stderr, body
        assert needle in result.stderr, body
        assert code is None or code in result.stderr, body
        assert list((case / "sessions").glob("*.jsonl")) == [], body


def test_schedule_integration_top_level_type_is_an_argument_error(tmp_path: Path) -> None:
    """`integrations = true`：顶层不是表，配置读取期就拒（退出码 2、不建日志）。"""
    result = _run_with_config(tmp_path, "integrations = true\n")

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "integrations" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_schedule_tools_in_the_whitelist_require_the_switch(tmp_path: Path) -> None:
    """关闭时六个工具不在目录里，白名单写它就是未注册工具名。"""
    result = _run_with_config(
        tmp_path,
        'tools = ["read", "schedule_get_state"]\n[integrations.schedule]\nenabled = false\n',
    )

    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "schedule_get_state" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []
