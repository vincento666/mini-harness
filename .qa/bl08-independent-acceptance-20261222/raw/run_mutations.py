"""BL-08 独立变异复跑：逐颗改坏、跑同一组判据、还原、记账。"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path("/tmp/bl08-probe")
COMP = ROOT / "src/mini_harness/components.py"
HOST = ROOT / "src/mini_harness/session/host.py"

TESTS = [
    "tests/test_bl08_qa_probe.py",
    "tests/test_team_member_receipt.py",
    "tests/test_team_messaging.py",
    "tests/test_subagent.py",
    "tests/test_cli_subagent.py",
]

MUTANTS: list[dict[str, object]] = [
    {
        "id": "M1",
        "name": "ABORTED 表项改回 ok",
        "path": COMP,
        "old": '    "ABORTED": "io_failed",',
        "new": '    "ABORTED": "ok",',
    },
    {
        "id": "M2",
        "name": "表外词兜底改 ok",
        "path": COMP,
        "old": 'return _STOP_REASON_STATUS.get(stop_reason, "io_failed")',
        "new": 'return _STOP_REASON_STATUS.get(stop_reason, "ok")',
    },
    {
        "id": "M3",
        "name": "只扫 turn/end，丢 session/end",
        "path": HOST,
        "old": '        if record.type in {"turn/end", "session/end"}:',
        "new": '        if record.type == "turn/end":',
    },
    {
        "id": "M4",
        "name": "正文模板删掉 status= 前缀",
        "path": HOST,
        "old": 'content=f"成员 {name} 收尾：status={status}；stop_reason={stop_reason}；{text}"',
        "new": 'content=f"成员 {name} 收尾：{status}；stop_reason={stop_reason}；{text}"',
    },
    {
        "id": "M5",
        "name": "通知顺手往子日志补 failure_code 键",
        "path": HOST,
        "old": "    status, stop_reason, summary = _member_receipt(records)",
        "new": (
            "    status, stop_reason, summary = _member_receipt(records)\n"
            '    env.log.append("session/end", {"stop_reason": stop_reason, "steps": 0,'
            ' "failure_code": None})'
        ),
    },
    {
        "id": "M6",
        "name": "删掉「没有记录就不发」的早退",
        "path": HOST,
        "old": "    if isinstance(records, LogReadFailure) or not records:",
        "new": "    if isinstance(records, LogReadFailure):",
    },
    {
        "id": "Q1",
        "name": "收尾词取第一条匹配而非最后一条（自加，查「最后一条胜出」有没有判据）",
        "path": HOST,
        "old": "            if isinstance(reason, str):\n                stop_reason = reason",
        "new": (
            "            if isinstance(reason, str):\n"
            "                stop_reason = reason\n"
            "                break"
        ),
    },
]


def run_tests() -> tuple[int, list[str]]:
    got = subprocess.run(
        ["uv", "run", "--frozen", "pytest", *TESTS, "-q", "--tb=no", "-rf"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    failed = [
        line.split(" ")[1]
        for line in got.stdout.splitlines()
        if line.startswith("FAILED ")
    ]
    return got.returncode, failed


def main() -> None:
    results = []
    for mutant in MUTANTS:
        path: Path = mutant["path"]  # type: ignore[assignment]
        original = path.read_text(encoding="utf-8")
        old = str(mutant["old"])
        assert original.count(old) == 1, (mutant["id"], original.count(old))
        path.write_text(original.replace(old, str(mutant["new"])), encoding="utf-8")
        try:
            code, failed = run_tests()
        finally:
            subprocess.run(["git", "checkout", "--", str(path)], cwd=ROOT, check=True)
        restored = path.read_text(encoding="utf-8") == original
        results.append(
            {
                "id": mutant["id"],
                "name": mutant["name"],
                "exit": code,
                "killed": code != 0,
                "failed_count": len(failed),
                "failed": failed,
                "restored": restored,
            }
        )
        print(json.dumps(results[-1], ensure_ascii=False), flush=True)
    Path("/tmp/mutation_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    code, failed = run_tests()
    print(json.dumps({"baseline_exit": code, "baseline_failed": failed}, ensure_ascii=False))


if __name__ == "__main__":
    main()
