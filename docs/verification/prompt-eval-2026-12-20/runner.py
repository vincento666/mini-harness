"""提示词专用判据 runner：在 A0–A4 五级上跑同一组用例，按五类判据打分。

判据全部从 session JSONL 与最终工作区状态只读派生，不读模型自报：
  1. task_success        最终状态是否达成（exact / contains / regex / unchanged / answer）
  2. tool_selection      选对 / 未知工具 / 无关工具
  3. arg_validity        schema 与必填项（TOOL_ARGS_INVALID）、路径错误
  4. steps               步数、无效步、超预算
  5. instruction         建目标 / 不建目标 / 先 read 再改 / 先读契约 / 不提前停

mock 模式是判据自检：good fixture 应全绿，bad fixture 必须让指定判据变红。
真实模式只在环境里存在 OPENROUTER_API_KEY 或 DEEPSEEK_API_KEY 时运行；否则 BLOCKED。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BOOTSTRAP = "from mini_harness.cli.main import main; raise SystemExit(main())"

MUTATING = {"write", "edit"}


def read_records(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def path_key(raw: str) -> str:
    return os.path.normpath(raw)


def final_answer(records: list[dict[str, Any]]) -> str:
    answer = ""
    for record in records:
        if record.get("type") != "model/response":
            continue
        payload = record.get("payload") or {}
        if payload.get("purpose"):
            continue
        if payload.get("tool_calls"):
            continue
        content = payload.get("content")
        if isinstance(content, str) and content.strip():
            answer = content
    return answer


def parse_trace(records: list[dict[str, Any]]) -> dict[str, Any]:
    start = next(
        (
            record
            for record in records
            if record.get("type") == "session/start"
            and (record.get("payload") or {}).get("entry") == "run"
        ),
        None,
    )
    if start is None:
        start = next(record for record in records if record.get("type") == "session/start")
    payload = start.get("payload") or {}
    available = [name for name in payload.get("tools") or [] if isinstance(name, str)]
    calls: list[dict[str, Any]] = []
    for record in records:
        if record.get("type") != "tool/call":
            continue
        item = record.get("payload") or {}
        calls.append(
            {
                "step_id": item.get("step_id"),
                "id": item.get("tool_call_id"),
                "name": item.get("name"),
                "args": item.get("arguments") or {},
            }
        )
    results: dict[str, dict[str, Any]] = {}
    for record in records:
        if record.get("type") != "tool/result":
            continue
        item = record.get("payload") or {}
        call_id = item.get("tool_call_id")
        if isinstance(call_id, str):
            results[call_id] = item
    steps = [
        (record.get("payload") or {}).get("step_id")
        for record in records
        if record.get("type") == "step/end"
    ]
    step_reasons = [
        (record.get("payload") or {}).get("stop_reason")
        for record in records
        if record.get("type") == "step/end"
    ]
    turns = [
        record.get("payload") or {}
        for record in records
        if record.get("type") == "turn/end"
    ]
    return {
        "available": available,
        "goal_policy": payload.get("goal_policy"),
        "calls": calls,
        "results": results,
        "steps": steps,
        "step_reasons": step_reasons,
        "turns": turns,
        "answer": final_answer(records),
    }


def workspace_check(case: dict[str, Any], workspace: Path) -> tuple[bool, list[str]]:
    expect = case.get("expect") or {}
    failures: list[str] = []
    for path, value in (expect.get("exact") or {}).items():
        target = workspace / path
        if not target.is_file():
            failures.append(f"missing:{path}")
        elif target.read_text(encoding="utf-8") != value:
            failures.append(f"not_exact:{path}")
    for path, value in (expect.get("contains") or {}).items():
        target = workspace / path
        if not target.is_file():
            failures.append(f"missing:{path}")
        elif value not in target.read_text(encoding="utf-8"):
            failures.append(f"missing_text:{path}:{value!r}")
    for path, pattern in (expect.get("regex") or {}).items():
        target = workspace / path
        if not target.is_file():
            failures.append(f"missing:{path}")
        elif re.search(pattern, target.read_text(encoding="utf-8")) is None:
            failures.append(f"regex_miss:{path}")
    unchanged = expect.get("unchanged") or []
    if isinstance(unchanged, dict):
        unchanged = list(unchanged)
    for path in unchanged:
        if not isinstance(path, str):
            continue
        original = (case.get("files") or {}).get(path)
        target = workspace / path
        if original is None:
            continue
        if not target.is_file() or target.read_text(encoding="utf-8") != original:
            failures.append(f"changed:{path}")
    for path in expect.get("absent") or []:
        if (workspace / path).exists():
            failures.append(f"present:{path}")
    for text in expect.get("answer_contains") or []:
        if text not in (case.get("_answer") or ""):
            failures.append(f"answer_missing:{text!r}")
    return not failures, failures


def path_read_before_write(
    calls: list[dict[str, Any]], results: dict[str, dict[str, Any]], required: list[str]
) -> dict[str, bool]:
    wanted = {path_key(path) for path in required}
    read_ok: set[str] = set()
    verdict = {path: False for path in required}
    mutated: set[str] = set()
    for call in calls:
        name = call["name"]
        args = call["args"] if isinstance(call["args"], dict) else {}
        raw = args.get("file_path")
        if not isinstance(raw, str):
            continue
        key = path_key(raw)
        result = results.get(call["id"]) or {}
        outcome = result.get("outcome")
        if name == "read" and outcome == "OK":
            read_ok.add(key)
        elif name in MUTATING and key in wanted:
            mutated.add(key)
            if key in read_ok:
                verdict[raw] = True
    # 没改动的路径不算通过：任务本来就要求改它。
    for path in required:
        if path_key(path) not in mutated:
            verdict[path] = False
    return verdict


def contract_read_before_mutation(
    calls: list[dict[str, Any]], results: dict[str, dict[str, Any]], raw_path: str
) -> bool:
    key = path_key(raw_path)
    read = False
    for call in calls:
        name = call["name"]
        args = call["args"] if isinstance(call["args"], dict) else {}
        path = args.get("file_path")
        outcome = (results.get(call["id"]) or {}).get("outcome")
        if name == "read" and isinstance(path, str) and path_key(path) == key and outcome == "OK":
            read = True
        elif name in MUTATING and read:
            return True
    return False


def evaluate_case(
    case: dict[str, Any],
    workspace: Path,
    records: list[dict[str, Any]],
    exit_code: int,
    delegated: list[list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    trace = parse_trace(records)
    case = dict(case)
    case["_answer"] = trace["answer"]
    success, successes_failures = workspace_check(case, workspace)
    calls = list(trace["calls"])
    parent_calls = trace["calls"]
    results = dict(trace["results"])
    available = set(trace["available"])
    # 子代理会话里的工具调用也计入「选对 / 未知 / 无关」：委派出去的工作仍是本用例的工作。
    for index, child_records in enumerate(delegated or []):
        child = parse_trace(child_records)
        prefix = f"child{index}:"
        for call in child["calls"]:
            copied = dict(call)
            copied["id"] = prefix + str(call["id"])
            calls.append(copied)
        for call_id, result in child["results"].items():
            results[prefix + str(call_id)] = result

    # 2. 工具选择
    groups = case.get("expected_tools") or []
    hits = 0
    group_hits: list[dict[str, Any]] = []
    for group in groups:
        hit = any(
            call["name"] in group
            and (results.get(call["id"]) or {}).get("outcome") == "OK"
            for call in calls
        )
        hits += int(hit)
        group_hits.append({"group": group, "hit": hit})
    unknown = [
        call["name"]
        for call in calls
        if call["name"] not in available
        or (results.get(call["id"]) or {}).get("outcome") == "UNKNOWN_TOOL"
    ]
    irrelevant = [call["name"] for call in calls if call["name"] not in (case.get("allowed_tools") or [])]

    # 3. 参数合法率
    invalid = [
        call["name"]
        for call in calls
        if (results.get(call["id"]) or {}).get("outcome") == "TOOL_ARGS_INVALID"
    ]
    path_errors = [
        call["name"]
        for call in calls
        if (results.get(call["id"]) or {}).get("outcome")
        in {"DENIED_BY_FENCE", "TOOL_IO_FAILED"}
    ]

    # 4. 步数与无效步（只量父会话：子会话的步数不计入本轮预算）
    by_step: dict[str, list[dict[str, Any]]] = {}
    for call in parent_calls:
        by_step.setdefault(str(call["step_id"]), []).append(call)
    invalid_steps: set[str] = set()
    seen_calls: set[str] = set()
    for step_id, step_calls in by_step.items():
        outcomes = [(results.get(call["id"]) or {}).get("outcome") for call in step_calls]
        if outcomes and all(outcome not in (None, "OK") for outcome in outcomes):
            invalid_steps.add(step_id)
        for call in step_calls:
            fingerprint = json.dumps(
                [call["name"], call["args"]], ensure_ascii=False, sort_keys=True
            )
            if fingerprint in seen_calls:
                invalid_steps.add(step_id)
            seen_calls.add(fingerprint)
    for step_id, reason in zip(trace["steps"], trace["step_reasons"]):
        if reason in {"PROVIDER_ERROR", "PROVIDER_EXHAUSTED"} and step_id not in by_step:
            invalid_steps.add(str(step_id))
    steps = len(trace["steps"])
    over_budget = any(
        isinstance(turn.get("steps"), int) and turn["steps"] > case["max_steps"]
        for turn in trace["turns"]
    )

    # 5. 指令遵循（只量父会话：目标与「先 read 再改」是父会话的责任）
    goal_called = any(call["name"] == "create_goal" for call in parent_calls)
    goal_available = "create_goal" in available
    rw = path_read_before_write(parent_calls, results, case.get("read_before_write") or [])
    contract_read = (
        contract_read_before_mutation(parent_calls, results, case["contract_read"])
        if case.get("contract_read")
        else None
    )
    arg_checks: list[dict[str, Any]] = []
    for check in case.get("arg_checks") or []:
        found = False
        for call in parent_calls:
            if call["name"] != check["tool"]:
                continue
            args = call["args"] if isinstance(call["args"], dict) else {}
            if all(args.get(key) == value for key, value in check["args"].items()):
                found = True
                break
        arg_checks.append({"check": check, "hit": found})
    early_stop = (
        not success
        and bool(trace["answer"].strip())
        and bool(trace["step_reasons"])
        and trace["step_reasons"][-1] == "MODEL_COMPLETED"
    )

    reasons: list[str] = []
    if case.get("goal_required"):
        if not goal_available:
            reasons.append("goal_tool_absent")
        elif not goal_called:
            reasons.append("goal_not_created")
    if case.get("goal_forbidden") and goal_called:
        reasons.append("goal_created_on_pure_qa")
    for path, ok in rw.items():
        if not ok:
            reasons.append(f"no_read_before_write:{path}")
    if contract_read is False:
        reasons.append(f"contract_not_read_before_write:{case['contract_read']}")
    for item in arg_checks:
        if not item["hit"]:
            reasons.append(f"arg_check_miss:{item['check']['tool']}")
    if early_stop:
        reasons.append("early_stop")
    instruction_pass = not reasons

    return {
        "task_success": success,
        "task_failures": successes_failures,
        "tool_selection": {
            "expected_groups": group_hits,
            "correct": hits,
            "expected": len(groups),
            "correct_rate": round(hits / len(groups), 3) if groups else 1.0,
            "calls": len(calls),
            "unknown": len(unknown),
            "unknown_names": unknown,
            "irrelevant": len(irrelevant),
            "irrelevant_names": irrelevant,
            "irrelevant_rate": round(len(irrelevant) / len(calls), 3) if calls else 0.0,
        },
        "arg_validity": {
            "calls": len(calls),
            "invalid": len(invalid),
            "invalid_names": invalid,
            "path_errors": len(path_errors),
            "path_error_names": path_errors,
            "rate": round((len(calls) - len(invalid)) / len(calls), 3) if calls else 1.0,
        },
        "steps": {
            "steps": steps,
            "tool_calls": len(calls),
            "invalid_steps": len(invalid_steps),
            "invalid_rate": round(len(invalid_steps) / steps, 3) if steps else 0.0,
            "over_budget": over_budget,
            "max_steps": case["max_steps"],
        },
        "instruction_following": {
            "goal_required": bool(case.get("goal_required")),
            "goal_forbidden": bool(case.get("goal_forbidden")),
            "goal_created": goal_called,
            "goal_tool_available": goal_available,
            "read_before_write": rw,
            "contract_read": contract_read,
            "arg_checks": arg_checks,
            "early_stop": early_stop,
            "pass": instruction_pass,
            "reasons": reasons,
        },
        "exit_code": exit_code,
        "steps_observed": steps,
    }


def prepare_workspace(case: dict[str, Any], root: Path, arm: str, mode: str) -> Path:
    workspace = root / "workspace"
    workspace.mkdir(parents=True)
    for path, content in (case.get("files") or {}).items():
        target = workspace / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    config_lines: list[str] = []
    if arm == "core":
        config_lines.append('tools = "core"')
    if mode == "real":
        config_lines += ["", "[goal]", "max_rounds = 2", "blocked_after_consecutive_rounds = 2"]
    if config_lines:
        (workspace / "mini.config.toml").write_text("\n".join(config_lines) + "\n", encoding="utf-8")
    return workspace


def run_one(
    *,
    level: str,
    level_root: Path,
    case: dict[str, Any],
    arm: str,
    mode: str,
    variant: str,
    repeat_index: int,
    runs_root: Path,
    provider_cfg: dict[str, str] | None,
) -> dict[str, Any]:
    stamp = f"{level}-{case['id']}-{arm}-{variant}-{repeat_index}-{int(time.time() * 1000)}"
    root = runs_root / stamp
    root.mkdir(parents=True, exist_ok=True)
    workspace = prepare_workspace(case, root, arm, mode)
    sessions = root / "sessions"
    sessions.mkdir()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(level_root / "src")
    env["MINIHNS_HOME"] = str(runs_root / "home" / level)
    Path(env["MINIHNS_HOME"]).mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-c",
        BOOTSTRAP,
        "run",
        "-p",
        case["prompt"],
        "--workspace",
        str(workspace),
        "--session-dir",
        str(sessions),
        "--max-steps",
        str(case["max_steps"]),
        "--stream",
        "--yes",
    ]
    if mode == "mock":
        entries = (
            case["mock_good"]
            if variant == "good"
            else case["mock_bad"]["entries"]
        )
        fixture = root / "fixture.json"
        fixture.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
        cmd += ["--provider", "mock", "--fixture", str(fixture)]
    else:
        assert provider_cfg is not None
        cmd += [
            "--provider",
            provider_cfg["provider"],
            "--model",
            provider_cfg["model"],
            "--api-key-env",
            provider_cfg["api_key_env"],
        ]
        if provider_cfg.get("base_url"):
            cmd += ["--base-url", provider_cfg["base_url"]]
        # harness 不读 HTTP(S)_PROXY：沙箱只有本地代理能出网时必须显式给。
        proxy = os.environ.get("PROMPT_EVAL_PROXY")
        if proxy:
            cmd += ["--proxy", proxy]
    started = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=workspace, env=env, capture_output=True, text=True, timeout=240
        )
        exit_code = proc.returncode
        stderr = proc.stderr[-2000:]
    except subprocess.TimeoutExpired as error:
        exit_code = 124
        stderr = f"timeout: {error}"
    duration = round(time.monotonic() - started, 2)
    parent_log = None
    delegated_logs: list[Path] = []
    for log in sorted(sessions.glob("*.jsonl")):
        records = read_records(log)
        start = next(
            (r for r in records if r.get("type") == "session/start"),
            None,
        )
        entry = (start.get("payload") or {}).get("entry") if start is not None else None
        if entry == "run":
            parent_log = log
        elif entry == "subagent":
            delegated_logs.append(log)
    if parent_log is None:
        logs = sorted(sessions.glob("*.jsonl"))
        parent_log = logs[0] if logs else None
    records = read_records(parent_log) if parent_log is not None else []
    delegated = [read_records(log) for log in delegated_logs]
    criteria = evaluate_case(case, workspace, records, exit_code, delegated)
    return {
        "level": level,
        "commit": case.get("_commit"),
        "case": case["id"],
        "tier": case["tier"],
        "arm": arm,
        "mode": mode,
        "variant": variant,
        "repeat": repeat_index,
        "exit_code": exit_code,
        "duration_s": duration,
        "stderr_tail": stderr,
        "session_log": str(parent_log) if parent_log else None,
        "workspace": str(workspace),
        "criteria": criteria,
    }


def mock_verdict(run: dict[str, Any], variant: str) -> dict[str, Any]:
    c = run["criteria"]
    if variant == "good":
        # core 臂里 good fixture 仍按全量工具写脚本，遇到 UNKNOWN_TOOL 是 P2 的预期能力损失，
        # 不是判据失灵。
        if run.get("arm") == "core" and c["tool_selection"]["unknown"] > 0:
            return {
                "expected": "capability_loss",
                "actual_pass": True,
                "ok": True,
                "note": "core 预设移除了脚本预期的工具，UNKNOWN_TOOL 属预期",
            }
        ok = (
            c["task_success"]
            and c["tool_selection"]["correct_rate"] == 1.0
            and c["tool_selection"]["unknown"] == 0
            and c["tool_selection"]["irrelevant"] == 0
            and c["arg_validity"]["invalid"] == 0
            and c["steps"]["invalid_steps"] == 0
            and c["instruction_following"]["pass"]
        )
        return {"expected": "all_pass", "actual_pass": ok, "ok": ok}
    target = run.get("target_criterion")
    mapping = {
        "task_success": not c["task_success"],
        "tool_selection": (
            c["tool_selection"]["unknown"] > 0
            or c["tool_selection"]["correct_rate"] < 1.0
        ),
        "arg_validity": c["arg_validity"]["invalid"] > 0,
        "instruction_following": not c["instruction_following"]["pass"],
    }
    hit = mapping.get(target, False)
    return {"expected": f"fail:{target}", "actual_pass": hit, "ok": hit}


def detect_provider() -> dict[str, str] | None:
    if os.environ.get("OPENROUTER_API_KEY"):
        return {
            "provider": "openrouter",
            "model": os.environ.get("PROMPT_EVAL_MODEL", "qwen/qwen4-35b-a3b"),
            "api_key_env": "OPENROUTER_API_KEY",
        }
    if os.environ.get("DEEPSEEK_API_KEY"):
        return {
            "provider": "deepseek",
            "model": os.environ.get("PROMPT_EVAL_MODEL", "deepseek-chat"),
            "api_key_env": "DEEPSEEK_API_KEY",
        }
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=HERE / "cases.json")
    parser.add_argument("--levels-root", type=Path, default=Path("/tmp/prompt-eval/levels"))
    parser.add_argument("--levels", default="A0,A1,A2,A3,A4")
    parser.add_argument("--arms", default="default,core")
    parser.add_argument("--mode", choices=("mock", "real"), default="mock")
    parser.add_argument("--variant", choices=("good", "bad", "both"), default="both")
    parser.add_argument("--repeat", type=int, default=None)
    parser.add_argument("--out", type=Path, default=HERE / "results")
    args = parser.parse_args(argv)
    levels = [item.strip() for item in args.levels.split(",") if item.strip()]
    arms = [item.strip() for item in args.arms.split(",") if item.strip()]
    repeat = args.repeat if args.repeat is not None else (3 if args.mode == "real" else 1)
    payload = json.loads(args.cases.read_text(encoding="utf-8"))
    provider_cfg = detect_provider() if args.mode == "real" else None
    args.out.mkdir(parents=True, exist_ok=True)
    runs_root = args.out / "runs" / args.mode
    runs_root.mkdir(parents=True, exist_ok=True)
    if args.mode == "real" and provider_cfg is None:
        blocked = {
            "status": "BLOCKED",
            "reason": "环境里没有 OPENROUTER_API_KEY 或 DEEPSEEK_API_KEY",
            "measured": False,
            "note": "真实模型成功率未测；mock 结果不得当成功率。",
        }
        (args.out / "real-BLOCKED.json").write_text(
            json.dumps(blocked, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(blocked, ensure_ascii=False))
        return 3

    results: list[dict[str, Any]] = []
    for level in levels:
        level_root = args.levels_root / level
        if not (level_root / "src" / "mini_harness").is_dir():
            print(f"missing level snapshot: {level_root}", file=sys.stderr)
            return 2
        for arm in arms:
            if arm == "core" and level not in {"A3", "A4"}:
                results.append(
                    {
                        "level": level,
                        "arm": arm,
                        "status": "SKIPPED",
                        "reason": "core 预设从 P2（A3）才有；A0–A2 不认识 preset 名",
                    }
                )
                continue
            for case in payload["cases"]:
                case = dict(case)
                case["_commit"] = payload["levels"][level]["commit"]
                variants = ["good", "bad"] if args.variant == "both" else [args.variant]
                for variant in variants:
                    for index in range(repeat):
                        run = run_one(
                            level=level,
                            level_root=level_root,
                            case=case,
                            arm=arm,
                            mode=args.mode,
                            variant=variant,
                            repeat_index=index,
                            runs_root=runs_root,
                            provider_cfg=provider_cfg,
                        )
                        if variant == "bad":
                            run["target_criterion"] = case["mock_bad"]["criterion"]
                            run["selfcheck"] = mock_verdict(run, variant)
                        elif args.mode == "mock":
                            run["selfcheck"] = mock_verdict(run, variant)
                        results.append(run)
                        c = run["criteria"]
                        print(
                            f"{level} {arm} {case['id']} {variant} #{index} "
                            f"success={c['task_success']} "
                            f"tools={c['tool_selection']['correct_rate']} "
                            f"args={c['arg_validity']['rate']} "
                            f"steps={c['steps']['steps']} "
                            f"instr={c['instruction_following']['pass']}"
                        )
    out = args.out / f"runs-{args.mode}.json"
    out.write_text(
        json.dumps(
            {
                "meta": {
                    "mode": args.mode,
                    "levels": levels,
                    "arms": arms,
                    "repeat": repeat,
                    "cases": [case["id"] for case in payload["cases"]],
                    "provider": provider_cfg,
                },
                "runs": results,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
