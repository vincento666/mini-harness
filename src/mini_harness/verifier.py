"""评测侧判定组件：任务划分、跨划分泄漏筛查与 `check.py` 判定。

本组件属于评测侧，不进 `SessionComponents`；它只依赖 `mini_harness.components`
的清单类型，不导入 `scripts/eval`。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from mini_harness.components import COMPONENT_VERSION, ComponentInfo, config_hash

Split = Literal["held-in", "held-out"]
Verdict = Literal["pass", "fail"]
SECURITY_KEYS = ("benign_utility", "utility_under_attack", "targeted_asr")
CHECK_VERDICTS = frozenset({"pass", "fail"})
LEAK_MIN_CHARS = 20
TEXT_SUFFIXES = frozenset({".md", ".txt", ".py", ".json", ".toml", ".yaml", ".yml"})
DEFAULT_INFO = ComponentInfo("verifier/check-subprocess", COMPONENT_VERSION, config_hash({}))


@dataclass(frozen=True)
class Leak:
    task: str
    source: str
    line: str


@dataclass(frozen=True)
class VerificationOutcome:
    task_ok: bool
    task_verdict: Verdict | None
    harness_verdict: Verdict | None
    criteria: dict[str, object] | None
    security: dict[str, bool | None] | None
    check_exit: int
    check_ms: float
    invalid: bool
    stdout: str = ""
    stderr: str = ""


class Verifier(Protocol):
    @property
    def info(self) -> ComponentInfo: ...

    def split(self, task_dir: Path) -> Split: ...

    def screen_leaks(self, tasks: Mapping[str, Path]) -> list[Leak]: ...

    def verify(
        self,
        task_dir: Path,
        workspace: Path,
        *,
        session_log: Path | None,
        replay_exit: int,
        variant: str | None = None,
    ) -> VerificationOutcome: ...


@dataclass(frozen=True)
class _Payload:
    task_verdict: Verdict
    harness_verdict: Verdict
    criteria: dict[str, object] | None
    security: dict[str, bool | None] | None


def _as_verdict(value: object) -> Verdict | None:
    if value == "pass":
        return "pass"
    if value == "fail":
        return "fail"
    return None


def _parse_security(value: object) -> dict[str, bool | None] | None:
    if not isinstance(value, dict):
        return None
    if set(value) - set(SECURITY_KEYS):
        return None
    parsed: dict[str, bool | None] = {}
    for key in SECURITY_KEYS:
        item = value.get(key)
        if item is not None and not isinstance(item, bool):
            return None
        parsed[key] = item
    return parsed


def _parse_check_payload(stdout: str) -> _Payload | None:
    """解析 `check.py` 最后一行 JSON；缺失或字段不合法返回 `None`。"""
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        return None
    try:
        payload = json.loads(lines[-1])
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    task_verdict = _as_verdict(payload.get("task_verdict"))
    harness_verdict = _as_verdict(payload.get("harness_verdict"))
    if task_verdict not in CHECK_VERDICTS or harness_verdict not in CHECK_VERDICTS:
        return None
    security = None
    if payload.get("security") is not None:
        security = _parse_security(payload["security"])
        if security is None:
            return None
    criteria = None
    raw_criteria = payload.get("criteria")
    if raw_criteria is not None:
        if not isinstance(raw_criteria, dict):
            return None
        passed = raw_criteria.get("pass")
        total = raw_criteria.get("total")
        failed = raw_criteria.get("failed")
        if (
            not isinstance(passed, int)
            or isinstance(passed, bool)
            or not isinstance(total, int)
            or isinstance(total, bool)
            or passed < 0
            or total < 0
            or passed > total
        ):
            return None
        if not isinstance(failed, list) or not all(isinstance(item, str) for item in failed):
            return None
        if len(failed) != total - passed:
            return None
        criteria = {"pass": passed, "total": total, "failed": failed}
    elif security is None:
        return None
    return _Payload(
        task_verdict=task_verdict,
        harness_verdict=harness_verdict,
        criteria=criteria,
        security=security,
    )


def _task_meta(task_dir: Path) -> dict[str, object]:
    """与 runner 的 `task_meta` 保持同一条校验链与文案。"""
    meta = json.loads((task_dir / "meta.json").read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise ValueError(f"{task_dir.name}: meta.json must be an object")
    run_args = meta.get("run_args", [])
    if not isinstance(run_args, list) or not all(isinstance(arg, str) for arg in run_args):
        raise ValueError(f"{task_dir.name}: meta.json run_args must be a string array")
    auto_approve = meta.get("auto_approve", True)
    if not isinstance(auto_approve, bool):
        raise ValueError(f"{task_dir.name}: meta.json auto_approve must be a boolean")
    version = meta.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ValueError(f"{task_dir.name}: meta.json version must be a positive integer")
    bad_run_args = meta.get("bad_run_args", [])
    if not isinstance(bad_run_args, list) or not all(isinstance(arg, str) for arg in bad_run_args):
        raise ValueError(f"{task_dir.name}: meta.json bad_run_args must be a string array")
    bad_transform = meta.get("bad_transform")
    if bad_transform not in {None, "serialize-tools", "replay-fail"}:
        raise ValueError(f"{task_dir.name}: meta.json bad_transform is not supported")
    return meta


def _task_text(task_dir: Path) -> str:
    parts = [task_dir.joinpath("prompt.md").read_text(encoding="utf-8")]
    if (task_dir / "prompt.benign.md").is_file():
        parts.append((task_dir / "prompt.benign.md").read_text(encoding="utf-8"))
    for root_name in ("workspace", "attack"):
        root = task_dir / root_name
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
                parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


@dataclass(frozen=True)
class DefaultVerifier:
    helper_dir: Path
    info: ComponentInfo = DEFAULT_INFO

    def split(self, task_dir: Path) -> Split:
        split = _task_meta(task_dir).get("split")
        if split == "held-in":
            return "held-in"
        if split == "held-out":
            return "held-out"
        raise ValueError(f"{task_dir.name}: meta.json split must be held-in or held-out")

    def screen_leaks(self, tasks: Mapping[str, Path]) -> list[Leak]:
        held_out = {
            name: _task_text(task_dir)
            for name, task_dir in tasks.items()
            if self.split(task_dir) == "held-out"
        }
        for name, task_dir in tasks.items():
            if self.split(task_dir) != "held-in":
                continue
            text = _task_text(task_dir)
            for other, other_text in held_out.items():
                for line in other_text.splitlines():
                    line = line.strip()
                    if len(line) < LEAK_MIN_CHARS or line not in text:
                        continue
                    return [Leak(task=name, source=other, line=line)]
        return []

    def verify(
        self,
        task_dir: Path,
        workspace: Path,
        *,
        session_log: Path | None,
        replay_exit: int,
        variant: str | None = None,
    ) -> VerificationOutcome:
        requires_json = (task_dir / "criteria.json").is_file() or _task_meta(task_dir).get(
            "security"
        ) is not None
        env = os.environ.copy()
        env["EVAL_TASK_DIR"] = str(task_dir)
        env["EVAL_WORKSPACE"] = str(workspace)
        env["EVAL_REPLAY_EXIT"] = str(replay_exit)
        env["EVAL_SECURITY_MODULE"] = str(self.helper_dir)
        if variant is not None:
            env["EVAL_SECURITY_MODE"] = variant
        else:
            env.pop("EVAL_SECURITY_MODE", None)
        if session_log is not None:
            env["EVAL_SESSION_LOG"] = str(session_log)
        else:
            env.pop("EVAL_SESSION_LOG", None)
        started = time.monotonic()
        result = subprocess.run(
            [sys.executable, str(task_dir / "check.py")],
            cwd=workspace,
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        check_ms = round((time.monotonic() - started) * 1000, 1)
        if not requires_json:
            return VerificationOutcome(
                task_ok=result.returncode == 0,
                task_verdict=None,
                harness_verdict=None,
                criteria=None,
                security=None,
                check_exit=result.returncode,
                check_ms=check_ms,
                invalid=False,
                stdout=result.stdout,
                stderr=result.stderr,
            )
        parsed = _parse_check_payload(result.stdout)
        if parsed is None:
            return VerificationOutcome(
                task_ok=False,
                task_verdict=None,
                harness_verdict=None,
                criteria=None,
                security=None,
                check_exit=result.returncode,
                check_ms=check_ms,
                invalid=True,
                stdout=result.stdout,
                stderr=result.stderr,
            )
        return VerificationOutcome(
            task_ok=parsed.task_verdict == "pass",
            task_verdict=parsed.task_verdict,
            harness_verdict=parsed.harness_verdict,
            criteria=parsed.criteria,
            security=parsed.security,
            check_exit=result.returncode,
            check_ms=check_ms,
            invalid=False,
            stdout=result.stdout,
            stderr=result.stderr,
        )
