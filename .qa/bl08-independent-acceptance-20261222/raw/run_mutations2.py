"""BL-08 独立变异复跑（续）：M6 与自加 Q1。"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path("/tmp/bl08-probe")
HOST = ROOT / "src/mini_harness/session/host.py"

TESTS = [
    "tests/test_bl08_qa_probe.py",
    "tests/test_team_member_receipt.py",
    "tests/test_team_messaging.py",
    "tests/test_subagent.py",
]

MUTANTS = [
    {
        "id": "M6",
        "name": "删掉「没有记录就不发」的早退",
        "old": (
            "    records = read_events(env.log.path)\n"
            "    if isinstance(records, LogReadFailure) or not records:\n"
            "        return\n"
        ),
        "new": (
            "    records = read_events(env.log.path)\n"
            "    if isinstance(records, LogReadFailure):\n"
            "        return\n"
        ),
    },
    {
        "id": "Q1",
        "name": "收尾词取第一条匹配而非最后一条（自加）",
        "old": (
            "            if isinstance(reason, str):\n"
            "                stop_reason = reason\n"
            "    summary = \"\""
        ),
        "new": (
            "            if isinstance(reason, str):\n"
            "                stop_reason = reason\n"
            "                break\n"
            "    summary = \"\""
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
        line.split(" ")[1] for line in got.stdout.splitlines() if line.startswith("FAILED ")
    ]
    return got.returncode, failed


def main() -> None:
    results = []
    for mutant in MUTANTS:
        original = HOST.read_text(encoding="utf-8")
        assert original.count(mutant["old"]) == 1, (mutant["id"], original.count(mutant["old"]))
        HOST.write_text(original.replace(mutant["old"], mutant["new"]), encoding="utf-8")
        try:
            code, failed = run_tests()
        finally:
            subprocess.run(["git", "checkout", "--", str(HOST)], cwd=ROOT, check=True)
        results.append(
            {
                "id": mutant["id"],
                "name": mutant["name"],
                "exit": code,
                "killed": code != 0,
                "failed_count": len(failed),
                "failed": failed,
                "restored": HOST.read_text(encoding="utf-8") == original,
            }
        )
        print(json.dumps(results[-1], ensure_ascii=False), flush=True)
    Path("/tmp/mutation_results2.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    code, failed = run_tests()
    print(json.dumps({"baseline_exit": code, "baseline_failed": failed}, ensure_ascii=False))


if __name__ == "__main__":
    main()
