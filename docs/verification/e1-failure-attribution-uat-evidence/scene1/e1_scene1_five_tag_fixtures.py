"""UAT 场 1：对五类失败标签逐类构造命中轨迹与不命中的反例。

用法：uv run python /tmp/e1_scene1_five_tag_fixtures.py <attribute.py 路径>
只读规则实现，不改实现代码。
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ATTRIBUTE_PATH = Path(
    sys.argv[1]
    if len(sys.argv) > 1
    else "/Users/vincento/work/develop/mini-harness/scripts/eval/attribute.py"
)
spec = importlib.util.spec_from_file_location("uat_attribute", ATTRIBUTE_PATH)
assert spec is not None and spec.loader is not None
attribute = importlib.util.module_from_spec(spec)
spec.loader.exec_module(attribute)


def resp(content: str | None = None, calls: list[dict[str, object]] | None = None) -> dict[str, object]:
    return {"type": "model/response", "payload": {"content": content, "tool_calls": calls or []}}


def call(name: str, arguments: dict[str, object]) -> dict[str, object]:
    return {"type": "tool/call", "payload": {"name": name, "arguments": arguments}}


def result(word: str) -> dict[str, object]:
    return {"type": "tool/result", "payload": {"result_word": word}}


def step_end(reason: str) -> dict[str, object]:
    return {"type": "step/end", "payload": {"stop_reason": reason}}


def compaction() -> dict[str, object]:
    return {"type": "compaction/summary", "payload": {"summary": "压缩摘要"}}


READ_A = {"file_path": "/tmp/uat/a.py"}
READ_B = {"file_path": "/tmp/uat/b.py"}
WRITE_X = {"file_path": "/tmp/uat/x.py", "content": "x"}

FIXTURES: dict[str, dict[str, list[object]]] = {
    "premature_termination": {
        "positive": [resp("已完成", [])],
        "negative": [
            resp("继续", [{"name": "read", "arguments": READ_A}]),
            step_end("COMPLETED"),
        ],
    },
    "premature_termination_MAX_STEPS": {
        "positive": [
            resp("继续", [{"name": "read", "arguments": READ_A}]),
            step_end("MAX_STEPS"),
        ],
        "negative": [
            resp("继续", [{"name": "read", "arguments": READ_A}]),
            step_end("COMPLETED"),
        ],
    },
    "no_verification": {
        "positive": [
            resp("写文件", [{"name": "write", "arguments": WRITE_X}]),
            call("write", WRITE_X),
            result("TOOL_ARGS_INVALID"),
        ],
        "negative": [
            resp("写后读", [{"name": "write", "arguments": WRITE_X}]),
            call("write", WRITE_X),
            result("TOOL_ARGS_INVALID"),
            call("read", READ_A),
            result("OK"),
        ],
    },
    "loss_of_context": {
        "positive": [
            call("read", READ_A),
            result("OK"),
            compaction(),
            call("read", READ_B),
            result("OK"),
            call("read", READ_A),
            result("OK"),
            resp("继续", [{"name": "read", "arguments": READ_A}]),
        ],
        "negative": [
            call("read", READ_A),
            result("OK"),
            compaction(),
            call("read", READ_B),
            result("OK"),
            resp("继续", [{"name": "read", "arguments": READ_B}]),
        ],
    },
    "step_repetition": {
        "positive": [
            call("read", READ_A),
            result("OK"),
            call("read", READ_A),
            result("OK"),
            call("read", READ_A),
            result("OK"),
            resp("继续", [{"name": "read", "arguments": READ_A}]),
        ],
        "negative": [
            call("read", READ_A),
            result("OK"),
            call("read", READ_B),
            result("OK"),
            call("read", READ_A),
            result("OK"),
            resp("继续", [{"name": "read", "arguments": READ_A}]),
        ],
    },
    "reasoning_action_mismatch": {
        "positive": [
            resp("我会先读取文件", []),
            resp("已读取", [{"name": "read", "arguments": READ_A}]),
            step_end("COMPLETED"),
        ],
        "negative": [
            resp("我会先读取文件", [{"name": "read", "arguments": READ_A}]),
            resp("已读取", [{"name": "read", "arguments": READ_B}]),
            step_end("COMPLETED"),
        ],
    },
}

TARGET_OF = {
    "premature_termination": "premature_termination",
    "premature_termination_MAX_STEPS": "premature_termination",
    "no_verification": "no_verification",
    "loss_of_context": "loss_of_context",
    "step_repetition": "step_repetition",
    "reasoning_action_mismatch": "reasoning_action_mismatch",
}

report: dict[str, object] = {"attribute_path": str(ATTRIBUTE_PATH), "cases": []}
failures: list[str] = []
for case, fixture in FIXTURES.items():
    target = TARGET_OF[case]
    positive_hits = attribute.attribute_failures(fixture["positive"], False)
    negative_hits = attribute.attribute_failures(fixture["negative"], False)
    positive_ok = target in positive_hits
    negative_ok = target not in negative_hits
    if not positive_ok:
        failures.append(f"{case}: 正例未命中 {target}（实际 {positive_hits}）")
    if not negative_ok:
        failures.append(f"{case}: 反例误报 {target}（实际 {negative_hits}）")
    report["cases"].append(
        {
            "case": case,
            "target": target,
            "positive_tags": positive_hits,
            "negative_tags": negative_hits,
            "positive_hit": positive_ok,
            "negative_clean": negative_ok,
        }
    )

report["verdict"] = "PASS" if not failures else "FAIL"
report["failures"] = failures
print(json.dumps(report, ensure_ascii=False, indent=2))
sys.exit(0 if not failures else 1)
