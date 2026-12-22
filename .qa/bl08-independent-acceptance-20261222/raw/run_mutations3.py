"""探针 v2：M2 / M3 / M5 复跑（补上我自己的独立判据后看能否也杀死）。"""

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
]

MUTANTS = [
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
]


def run() -> tuple[int, list[str]]:
    got = subprocess.run(
        ["uv", "run", "--frozen", "pytest", *TESTS, "-q", "--tb=no", "-rf"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    failed = [line.split(" ")[1] for line in got.stdout.splitlines() if line.startswith("FAILED ")]
    return got.returncode, failed


def main() -> None:
    out = []
    for mutant in MUTANTS:
        path: Path = mutant["path"]  # type: ignore[assignment]
        original = path.read_text(encoding="utf-8")
        assert original.count(str(mutant["old"])) == 1
        path.write_text(original.replace(str(mutant["old"]), str(mutant["new"])), encoding="utf-8")
        try:
            code, failed = run()
        finally:
            subprocess.run(["git", "checkout", "--", str(path)], cwd=ROOT, check=True)
        out.append(
            {
                "id": mutant["id"],
                "killed": code != 0,
                "failed_count": len(failed),
                "failed": failed,
            }
        )
        print(json.dumps(out[-1], ensure_ascii=False), flush=True)
    Path("/tmp/mutation_results_v2.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    code, failed = run()
    print(json.dumps({"baseline_exit": code, "baseline_failed": failed}, ensure_ascii=False))


if __name__ == "__main__":
    main()
