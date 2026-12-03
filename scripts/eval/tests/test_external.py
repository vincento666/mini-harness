from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
EVAL = REPO / "scripts" / "eval"
RUN = EVAL / "run.py"
TEMPLATES = EVAL / "external" / "templates"

sys.path.insert(0, str(EVAL))
from external import common  # noqa: E402


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def run_check(check: Path, task_dir: Path, workspace: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["EVAL_TASK_DIR"] = str(task_dir)
    env["EVAL_WORKSPACE"] = str(workspace)
    env.pop("EVAL_SESSION_LOG", None)
    return subprocess.run(
        [sys.executable, str(check)],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def test_consistent_hash_matches_official_shape() -> None:
    value = {"b": 1, "a": [2, 3]}
    expected = hashlib.sha256(str((("a", (2, 3)), ("b", 1))).encode()).hexdigest()
    assert common.consistent_hash(common.to_hashable(value)) == expected


def test_verify_files_detects_tamper(tmp_path: Path) -> None:
    target = tmp_path / "a.txt"
    target.write_text("one", encoding="utf-8")
    manifest = tmp_path / "m.json"
    common.write_manifest(
        manifest,
        {"files": [{"path": "a.txt", "sha256": common.sha256_file(target)}]},
    )
    payload = common.load_manifest(manifest)
    common.verify_files(payload["files"], tmp_path)
    target.write_text("two", encoding="utf-8")
    with pytest.raises(common.ManifestError):
        common.verify_files(payload["files"], tmp_path)


def test_tau_check_terminal_state(tmp_path: Path) -> None:
    task = tmp_path / "task"
    workspace = tmp_path / "ws"
    (task).mkdir()
    workspace.mkdir()
    data = {"orders": {"o1": 1}, "products": {}, "users": {}}
    (workspace / "db.json").write_text(json.dumps(data), encoding="utf-8")
    (task / "expected.json").write_text(
        json.dumps({"db_sha256": common.consistent_hash(common.to_hashable(data))}),
        encoding="utf-8",
    )
    check = TEMPLATES / "tau_check.py"
    assert run_check(check, task, workspace).returncode == 0
    (workspace / "db.json").write_text(json.dumps({"orders": {}, "products": {}, "users": {}}))
    assert run_check(check, task, workspace).returncode == 1
    (workspace / "db.json").unlink()
    assert run_check(check, task, workspace).returncode == 1


def _gaia_case(tmp_path: Path, expected: str, answer: str | None) -> int:
    task = tmp_path / "task"
    workspace = tmp_path / "ws"
    task.mkdir(exist_ok=True)
    workspace.mkdir(exist_ok=True)
    (task / "expected.json").write_text(json.dumps({"answer": expected}), encoding="utf-8")
    if answer is None:
        (workspace / "answer.txt").unlink(missing_ok=True)
    else:
        (workspace / "answer.txt").write_text(answer, encoding="utf-8")
    return run_check(TEMPLATES / "gaia_check.py", task, workspace).returncode


def test_gaia_check_matches_official_normalization(tmp_path: Path) -> None:
    assert _gaia_case(tmp_path, "Fred", "Fred") == 0
    assert _gaia_case(tmp_path, "Fred", "  fred. ") == 0
    assert _gaia_case(tmp_path, "Fred", "Freddy") == 1
    assert _gaia_case(tmp_path, "89706.00", "89,706") == 0
    assert _gaia_case(tmp_path, "3/4,1/4", "3/4, 1/4") == 0
    assert _gaia_case(tmp_path, "3/4,1/4", "3/4") == 1
    assert _gaia_case(tmp_path, "Fred", None) == 1


def test_gaia_check_offline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    task = tmp_path / "task"
    workspace = tmp_path / "ws"
    task.mkdir()
    workspace.mkdir()
    (task / "expected.json").write_text(json.dumps({"answer": "Fred"}), encoding="utf-8")
    (workspace / "answer.txt").write_text("fred", encoding="utf-8")
    module = load_module(TEMPLATES / "gaia_check.py", "gaia_check")
    monkeypatch.setenv("EVAL_TASK_DIR", str(task))
    monkeypatch.setenv("EVAL_WORKSPACE", str(workspace))

    def blocked(*args, **kwargs):
        raise AssertionError("network access attempted")

    import socket

    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    assert module.main() == 0


def test_write_tau_task_layout(tmp_path: Path) -> None:
    from external import fetch_tau

    tools_root = tmp_path / "vendored"
    for rel in ("__init__.py", "envs/__init__.py", "envs/tool.py", "envs/retail/__init__.py"):
        path = tools_root / "tau_bench" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    (tools_root / "tau_bench" / "envs" / "retail" / "tools").mkdir(parents=True)
    (tools_root / "tau_bench" / "envs" / "retail" / "tools" / "__init__.py").write_text(
        "ALL_TOOLS = []\n", encoding="utf-8"
    )
    data = {"orders": {}, "products": {}, "users": {}}
    task_dir = tmp_path / "out"
    fetch_tau.write_tau_task(
        task_dir,
        instruction="Cancel order #1.",
        initial_db=data,
        expected_db_sha256=common.consistent_hash(common.to_hashable(data)),
        policy_text="# policy\n",
        vendored_root=tools_root,
        template_root=TEMPLATES,
        expected_db=data,
    )
    for rel in ("prompt.md", "check.py", "meta.json", "expected.json", "workspace/db.json",
                "workspace/policy.md", "workspace/request.md", "workspace/db.py",
                "workspace/tau_bench/envs/retail/tools/__init__.py", "oracle/solve.py",
                "expected_db.json"):
        assert (task_dir / rel).is_file(), rel
    assert "Cancel order #1." in (task_dir / "prompt.md").read_text(encoding="utf-8")
    assert json.loads((task_dir / "meta.json").read_text(encoding="utf-8"))["split"] == "held-in"


def test_write_gaia_task_layout(tmp_path: Path) -> None:
    from external import fetch_gaia

    attachment = tmp_path / "a.txt"
    attachment.write_text("layout", encoding="utf-8")
    task_dir = tmp_path / "out"
    fetch_gaia.write_gaia_task(
        task_dir,
        task_id="abc",
        question="What is the answer?",
        answer="Fred",
        level="1",
        attachment=attachment,
        template_root=TEMPLATES,
    )
    for rel in ("prompt.md", "check.py", "meta.json", "expected.json", "workspace/a.txt"):
        assert (task_dir / rel).is_file(), rel
    meta = json.loads((task_dir / "meta.json").read_text(encoding="utf-8"))
    assert meta["oracle"] == "absent"
    assert "What is the answer?" in (task_dir / "prompt.md").read_text(encoding="utf-8")


def test_runner_tasks_root(tmp_path: Path) -> None:
    root = tmp_path / "tasks"
    task = root / "t1"
    (task / "workspace").mkdir(parents=True)
    (task / "prompt.md").write_text("do nothing", encoding="utf-8")
    (task / "meta.json").write_text(json.dumps({"split": "held-in", "version": 1}), encoding="utf-8")
    (task / "check.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
    out = tmp_path / "out"
    result = subprocess.run(
        [sys.executable, str(RUN), "--task", "t1", "--mode", "null",
         "--tasks-root", str(root), "--out", str(out)],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["task"] == "t1"
    assert report["success"] is False
    missing = subprocess.run(
        [sys.executable, str(RUN), "--task", "t1", "--mode", "null", "--out", str(out)],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert missing.returncode == 2
    relative = subprocess.run(
        [sys.executable, str(RUN), "--task", "t1", "--mode", "null",
         "--tasks-root", os.path.relpath(root, REPO), "--out", str(out)],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert relative.returncode == 0, relative.stderr


def test_validate_task_oracle_absent(tmp_path: Path) -> None:
    def load_runner():
        spec = importlib.util.spec_from_file_location("eval_run_external", RUN)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    runner = load_runner()
    task = tmp_path / "task"
    (task / "workspace").mkdir(parents=True)
    (task / "prompt.md").write_text("q", encoding="utf-8")
    (task / "check.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
    (task / "meta.json").write_text(
        json.dumps(
            {"split": "held-in", "version": 1, "oracle": "absent", "oracle_reason": "none"}
        ),
        encoding="utf-8",
    )
    entry = runner.validate_task("t", task)
    assert entry["verdict"] == "pass"
    assert entry["oracle_exit"] is None
    assert entry["reason"] is None
