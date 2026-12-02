from __future__ import annotations

import argparse
import importlib.util
import json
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


def write_task(tmp_path: Path, name: str = "terminal-bench/demo") -> Path:
    task = tmp_path / "demo"
    task.mkdir()
    (task / "instruction.md").write_text("do the thing\n", encoding="utf-8")
    (task / "tests").mkdir()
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
                "[environment]",
                'docker_image = "example/demo:1"',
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
