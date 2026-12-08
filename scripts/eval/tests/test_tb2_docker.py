from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TB2 = REPO / "scripts" / "eval" / "tb2_docker.py"


def load_module():
    spec = importlib.util.spec_from_file_location("tb2_docker", TB2)
    module = importlib.util.module_from_spec(spec)
    assert spec.name is not None
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write_task(
    tmp_path: Path,
    name: str = "terminal-bench/demo",
    *,
    cpus: int | None = None,
    memory_mb: int | None = None,
) -> Path:
    task = tmp_path / "demo"
    task.mkdir()
    (task / "instruction.md").write_text("do the thing\n", encoding="utf-8")
    (task / "tests").mkdir()
    environment = ["[environment]", 'docker_image = "example/demo:1"']
    if cpus is not None:
        environment.append(f"cpus = {cpus}")
    if memory_mb is not None:
        environment.append(f"memory_mb = {memory_mb}")
    (task / "task.toml").write_text(
        "\n".join(
            [
                'version = "1.0"',
                "[task]",
                f'name = "{name}"',
                "[metadata]",
                'difficulty = "easy"',
                "[agent]",
                "timeout_sec = 120.0",
                *environment,
            ]
        ),
        encoding="utf-8",
    )
    return task


def test_task_config_reads_image_name_and_timeout(tmp_path: Path) -> None:
    module = load_module()
    config = module.task_config(write_task(tmp_path))

    assert config["task"] == "demo"
    assert config["image"] == "example/demo:1"
    assert config["agent_timeout"] == 120.0


def test_run_args_include_budget_and_session_dir(tmp_path: Path) -> None:
    module = load_module()
    args = argparse.Namespace(
        provider="openrouter",
        model="qwen/qwen3.8-27b",
        api_key_env="OPENROUTER_API_KEY",
        base_url=None,
        proxy="http://host.docker.internal:7890",
        max_steps=40,
        window=128000,
        workspace="/workspace",
    )

    flags = module.run_args(args)

    assert flags[:2] == ["--workspace", "/workspace"]
    assert flags[flags.index("--session-dir") + 1] == "/logs/agent"
    assert "--yes" in flags
    assert flags[flags.index("--max-steps") + 1] == "40"
    assert flags[flags.index("--window") + 1] == "128000"
    assert flags[flags.index("--api-key-env") + 1] == "OPENROUTER_API_KEY"
    assert flags[flags.index("--proxy") + 1] == "http://host.docker.internal:7890"


def test_aggregate_reports_counts_pass_k_and_spread() -> None:
    module = load_module()
    reports = [
        {
            "task": "demo",
            "commit": "abc1234",
            "model": "m",
            "success": True,
            "steps": 10,
            "cost_usd": 0.001,
            "stop_reason": "MODEL_COMPLETED",
        },
        {
            "task": "demo",
            "commit": "abc1234",
            "model": "m",
            "success": False,
            "steps": 20,
            "cost_usd": 0.003,
            "stop_reason": "MAX_STEPS",
        },
        {
            "task": "demo",
            "commit": "abc1234",
            "model": "m",
            "success": True,
            "steps": 30,
            "cost_usd": 0.002,
            "stop_reason": "MODEL_COMPLETED",
        },
    ]

    summary = module.aggregate_reports(reports)

    assert summary["trials"] == 3
    assert summary["successes"] == 2
    assert summary["success_rate"] == 0.667
    assert summary["pass_all"] is False
    assert summary["trial_success"] == [True, False, True]
    assert summary["steps"] == {"mean": 20.0, "std": 8.165, "min": 10.0, "max": 30.0}
    assert summary["cost_usd"]["sum"] == 0.006
    assert summary["stop_reasons"] == {"MODEL_COMPLETED": 2, "MAX_STEPS": 1}


def test_summarize_log_counts_usage_and_ignores_compaction_provider_call(
    tmp_path: Path,
) -> None:
    log = tmp_path / "session.jsonl"
    records = [
        {"type": "step/start", "payload": {"step_id": "t1"}},
        {"type": "tool/call", "payload": {"tool_call_id": "c1", "name": "read"}},
        {
            "type": "model/response",
            "payload": {
                "content": "先读文件",
                "tool_calls": [{"id": "c1"}],
                "usage": {
                    "input_tokens": 10,
                    "cache_read_tokens": 100,
                    "output_tokens": 5,
                    "cost_usd": 0.00001,
                },
            },
        },
        {
            "type": "model/response",
            "payload": {
                "content": "压缩摘要",
                "tool_calls": [],
                "purpose": "compaction",
                "usage": {"input_tokens": 9999, "output_tokens": 50, "cost_usd": 0.1},
            },
        },
        {
            "type": "compaction/summary",
            "payload": {"tokens_before": 500, "tokens_after": 200},
        },
        {"type": "step/start", "payload": {"step_id": "t2"}},
        {
            "type": "model/response",
            "payload": {
                "content": "最终答复：done",
                "tool_calls": [],
                "usage": {"input_tokens": 20, "output_tokens": 8, "cost_usd": 0.00002},
            },
        },
        {"type": "approval/response", "payload": {"decision": "UNAVAILABLE"}},
        {"type": "step/end", "payload": {"stop_reason": "MODEL_COMPLETED"}},
    ]
    log.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )

    summary = load_module().summarize_log(log)

    assert summary["steps"] == 2
    assert summary["tool_calls"] == 1
    assert summary["input_tokens"] == 30
    assert summary["cache_read_tokens"] == 100
    assert summary["output_tokens"] == 13
    assert summary["peak_context"] == 110
    assert summary["compaction_count"] == 1
    assert summary["tokens_saved"] == 300
    assert summary["approval_unavailable"] == 1
    assert summary["stop_reason"] == "MODEL_COMPLETED"
    assert summary["final_answer"] == "最终答复：done"
    assert summary["provider_cost_usd"] == 0.10003


def test_task_config_reads_resource_defaults(tmp_path: Path) -> None:
    module = load_module()
    config = module.task_config(write_task(tmp_path))

    assert config["base_cpu"] == 1.0
    assert config["base_memory_mb"] == 2048
    assert module.resource_limits(config, "1x") == (1.0, "2048m")


def test_resource_limits_and_run_args_scale_3x(tmp_path: Path) -> None:
    module = load_module()
    task = write_task(tmp_path, cpus=2, memory_mb=1024)
    config = module.task_config(task)

    assert config["base_cpu"] == 2.0
    assert config["base_memory_mb"] == 1024
    cpu, mem_limit = module.resource_limits(config, "3x")
    assert cpu == 6.0
    assert mem_limit == "3072m"

    run_args = module.container_run_args("c", task, "/app", "example/demo:1", cpu, mem_limit)

    assert run_args[run_args.index("--cpus") + 1] == "6.0"
    assert run_args[run_args.index("--memory") + 1] == "3072m"


def _fake_docker(
    calls: list[tuple[str, ...]],
    *,
    run_rc: int = 0,
    inspect_rc: int = 0,
    inspect_stdout: str = "sha256:deadbeef\n",
):
    def fake(binary: str, *call: str, timeout: float | None = None):
        calls.append(call)

        def done(returncode: int = 0, stdout: str = "", stderr: str = ""):
            return subprocess.CompletedProcess([binary, *call], returncode, stdout, stderr)

        if call[0] == "version":
            return done(0, "Docker version")
        if call[0] == "run":
            return done(run_rc, "", "" if run_rc == 0 else "unable to find image")
        if call[:2] == ("image", "inspect"):
            return done(inspect_rc, inspect_stdout if inspect_rc == 0 else "")
        if call[0] in {"cp", "rm"}:
            return done(0)
        if call[0] == "exec":
            if "python3 -m pip --version" in call:
                return done(0)
            if "cat /logs/agent/*.jsonl" in call:
                return done(0, '{"type":"step/start","payload":{}}\n')
            if call[-1] == "/tests/test.sh":
                return done(0, "ok\n")
            if any("reward.txt" in part for part in call):
                return done(0, "1\n")
            if "minihns" in call:
                return done(0, "agent done\n")
            if "pip" in call:
                return done(0)
            if "mkdir" in call:
                return done(0)
        return done(0)

    return fake


def _run_main(module, tmp_path: Path, monkeypatch, extra: list[str]) -> int:
    monkeypatch.setenv("TEST_API_KEY", "k")
    task = write_task(tmp_path)
    return module.main(
        [
            "--task-dir",
            str(task),
            "--out",
            str(tmp_path / "out"),
            "--wheel",
            str(tmp_path / "dummy.whl"),
            "--api-key-env",
            "TEST_API_KEY",
            "--docker-binary",
            "fake-docker",
            *extra,
        ]
    )


def test_main_reports_env_and_digest_on_normal_path(tmp_path: Path, monkeypatch) -> None:
    module = load_module()
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(module, "docker", _fake_docker(calls))

    code = _run_main(module, tmp_path, monkeypatch, [])

    assert code == 0
    report = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
    env = report["env"]
    assert set(env) == {"backend", "cpu", "mem_limit", "timeout_s", "image_digest"}
    assert env["backend"] == "docker"
    assert env["cpu"] == 1.0
    assert env["mem_limit"] == "2048m"
    assert env["timeout_s"] == 120.0
    assert env["image_digest"] == "sha256:deadbeef"
    assert report["resources"] == "1x"
    assert report["infra_error"] == 0
    assert report["infra_red"] is False
    assert report["success"] is True

    run_call = next(call for call in calls if call[0] == "run")
    assert run_call[run_call.index("--cpus") + 1] == "1.0"
    assert run_call[run_call.index("--memory") + 1] == "2048m"


def test_main_marks_missing_docker_as_infra(tmp_path: Path, monkeypatch) -> None:
    module = load_module()

    monkeypatch.setenv("TEST_API_KEY", "k")
    task = write_task(tmp_path)
    code = module.main(
        [
            "--task-dir",
            str(task),
            "--out",
            str(tmp_path / "out"),
            "--wheel",
            str(tmp_path / "dummy.whl"),
            "--api-key-env",
            "TEST_API_KEY",
            "--docker-binary",
            "/bin/false",
        ]
    )

    assert code == 3
    report = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
    assert report["success"] is False
    assert report["infra_error"] == 1
    assert report["infra_reason"] == "docker_unavailable"
    assert report["infra_red"] is True
    assert report["agent_exit"] == -1
    assert report["verifier_exit"] == -1
    assert report["env"]["image_digest"] is None
    for key in (
        "steps",
        "tool_calls",
        "input_tokens",
        "cache_read_tokens",
        "cache_write_tokens",
        "output_tokens",
        "peak_context",
        "compaction_count",
        "tokens_saved",
        "approvals",
        "denials",
        "approval_unavailable",
    ):
        assert report[key] == 0


def test_main_marks_image_unavailable_as_infra(tmp_path: Path, monkeypatch) -> None:
    module = load_module()
    monkeypatch.setattr(module, "docker", _fake_docker([], run_rc=1))

    code = _run_main(module, tmp_path, monkeypatch, [])

    assert code == 3
    report = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
    assert report["infra_error"] == 1
    assert report["infra_reason"] == "image_unavailable"
    assert report["success"] is False


def test_main_marks_digest_unavailable_as_infra(tmp_path: Path, monkeypatch) -> None:
    module = load_module()
    monkeypatch.setattr(module, "docker", _fake_docker([], inspect_rc=1))

    code = _run_main(module, tmp_path, monkeypatch, [])

    assert code == 3
    report = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
    assert report["infra_error"] == 1
    assert report["infra_reason"] == "digest_unavailable"
    assert report["success"] is False
    assert report["env"]["image_digest"] is None


def test_aggregate_reports_counts_infra_errors() -> None:
    module = load_module()
    trial = {
        "task": "demo",
        "commit": "abc1234",
        "model": "m",
        "success": True,
        "steps": 3,
        "cost_usd": 0.001,
        "stop_reason": "MODEL_COMPLETED",
        "infra_error": 0,
        "infra_red": False,
    }
    infra = {
        "task": "demo",
        "commit": "abc1234",
        "model": "m",
        "success": False,
        "steps": 0,
        "cost_usd": None,
        "stop_reason": None,
        "infra_error": 1,
        "infra_reason": "docker_unavailable",
        "infra_red": True,
    }

    summary = module.aggregate_reports([trial, infra])

    assert summary["infra_errors"] == 1
    assert summary["infra_red"] is True

    clean = module.aggregate_reports([trial])

    assert clean["infra_errors"] == 0
    assert clean["infra_red"] is False
