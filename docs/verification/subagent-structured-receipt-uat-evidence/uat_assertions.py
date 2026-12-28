"""独立断言：把 UAT 六场的观察点逐条钉在证据 JSON 上（不读实现代码）。"""

from __future__ import annotations

import json
from pathlib import Path

BASE = Path("/tmp/uat-evidence")
EIGHT = {
    "receipt",
    "child_session_id",
    "status",
    "stop_reason",
    "turns",
    "steps",
    "duration_ms",
    "failure_code",
}
lines: list[str] = []
failures = 0


def check(name: str, ok: bool, detail: str) -> None:
    global failures
    if not ok:
        failures += 1
    lines.append(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def load(name: str) -> dict:
    return json.loads((BASE / f"{name}.json").read_text(encoding="utf-8"))


def result_of(data: dict) -> dict:
    results = data["subagent_tool_results"]
    assert len(results) == 1, results
    return results[0]


def child_log_counts(data: dict) -> tuple[int, int]:
    path = Path(data["child"]["log"])
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return (
        sum(1 for r in records if r["type"] == "turn/start"),
        sum(1 for r in records if r["type"] == "step/start"),
    )


u1 = load("U1")
r1 = result_of(u1)
receipt1 = r1["subagent"]
child1 = u1["child"]
check("U1 八键", set(receipt1) == EIGHT, str(sorted(receipt1)))
check("U1 receipt==1", receipt1["receipt"] == 1, repr(receipt1["receipt"]))
check(
    "U1 子 id 三处一致",
    receipt1["child_session_id"]
    == child1["child_session_id"]
    == child1["log_record_session_id"],
    receipt1["child_session_id"],
)
check("U1 stop_reason==子日志 turn/end", receipt1["stop_reason"] == child1["last_turn_end_stop_reason"], receipt1["stop_reason"])
check(
    "U1 turns/steps==子日志计数",
    (receipt1["turns"], receipt1["steps"]) == child_log_counts(u1),
    f"{receipt1['turns']}/{receipt1['steps']}",
)
check("U1 content 三行", len(r1["content"].split("\n")) == 3, repr(r1["content"].split("\n")))
check("U1 duration_ms 整数且非负", isinstance(receipt1["duration_ms"], int) and receipt1["duration_ms"] >= 0, repr(receipt1["duration_ms"]))
check("U1 failure_code 为 null", receipt1["failure_code"] is None, repr(receipt1["failure_code"]))
check("U1 子会话 ended/depth1", child1["listed"]["status"] == "ended" and child1["listed"]["depth"] == 1, str(child1["listed"]))
history1 = json.loads((BASE / "U1-history.json").read_text(encoding="utf-8"))
check("U1 父历史只有根归属", {r["session_id"] for r in history1} == {u1["root_session_id"]}, str({r["session_id"] for r in history1}))
check("U1 父 start 只有 host", [r["payload"]["entry"] for r in history1 if r["type"] == "session/start"] == ["host"], "ok")

u2 = load("U2")
r2 = result_of(u2)["subagent"]
check("U2 两计数不相等（有区分力）", r2["turns"] != r2["steps"], f"{r2['turns']}/{r2['steps']}")
check("U2 两计数==子日志", (r2["turns"], r2["steps"]) == child_log_counts(u2), f"{r2['turns']}/{r2['steps']}")

u3 = load("U3")
r3 = result_of(u3)
receipt3 = r3["subagent"]
content3 = r3["content"].split("\n")
check("U3 outcome 保持既有失败词", r3["outcome"] == "TOOL_IO_FAILED", r3["outcome"])
check("U3 stop_reason 非空且==子日志", receipt3["stop_reason"] and receipt3["stop_reason"] == u3["child"]["last_turn_end_stop_reason"], receipt3["stop_reason"])
check("U3 failure_code 是 induce 的码", receipt3["failure_code"] == "PROVIDER_EXHAUSTED", repr(receipt3["failure_code"]))
check("U3 content 三行且诊断独占一行", len(content3) == 3 and "PROVIDER_EXHAUSTED" in content3[2], repr(content3))

u4 = load("U4")
r4 = result_of(u4)
receipt4 = r4["subagent"]
check("U4 outcome 是 TOOL_ARGS_INVALID", r4["outcome"] == "TOOL_ARGS_INVALID", r4["outcome"])
check("U4 child_session_id 空串", receipt4["child_session_id"] == "", repr(receipt4["child_session_id"]))
check("U4 stop_reason 为 null", receipt4["stop_reason"] is None, repr(receipt4["stop_reason"]))
check("U4 计数为 -1", (receipt4["turns"], receipt4["steps"]) == (-1, -1), f"{receipt4['turns']}/{receipt4['steps']}")
check("U4 无子会话条目", u4["child"] is None and len(u4["sessions"]) == 1, f"sessions={len(u4['sessions'])}")
check("U4 content 首行说明没派出", r4["content"].split("\n")[0] == "子会话没有派出（invalid_args）", r4["content"].split("\n")[0])

u5 = load("U5")
r5 = result_of(u5)
receipt5 = r5["subagent"]
lines5 = r5["content"].split("\n")
check("U5 固定句", lines5[-1] == "它没有留下收尾文本。" and len(lines5) == 2, repr(lines5))
check("U5 turns>=1 且==子日志", receipt5["turns"] >= 1 and receipt5["turns"] == child_log_counts(u5)[0], repr(receipt5["turns"]))

u6 = load("U6")
check("U6 两次读面哈希一致", u6["hashes"]["first"] == u6["hashes"]["second"], u6["hashes"]["first"])
first6 = json.loads((BASE / "U6-history.json").read_text(encoding="utf-8"))
second6 = json.loads((BASE / "U6-second-history.json").read_text(encoding="utf-8"))
check("U6 两次回执逐字段一致", [r for r in first6 if r["type"] == "tool/result"] == [r for r in second6 if r["type"] == "tool/result"], "ok")

for check_line in lines:
    print(check_line)
print(f"\n{'ALL PASS' if failures == 0 else f'{failures} FAIL'}")
