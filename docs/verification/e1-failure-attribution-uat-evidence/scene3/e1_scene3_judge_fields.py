"""UAT 场 3：judge 未校准路径与真实报告字段核验。只读实现，不改代码。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path("/Users/vincento/work/develop/mini-harness")
spec = importlib.util.spec_from_file_location("uat_attribute", ROOT / "scripts/eval/attribute.py")
assert spec is not None and spec.loader is not None
attribute = importlib.util.module_from_spec(spec)
spec.loader.exec_module(attribute)

CALIBRATIONS = [
    ("missing", None, "未校准（无校准产物）"),
    ("kappa_low", (0.5, 60), "未校准（κ=0.5 < 0.7）"),
    ("samples_low", (0.8, 40), "未校准（人标样本 N<50）"),
    ("calibrated_disabled", (0.8, 60), "已校准但 judge 默认关闭"),
]

out: dict[str, object] = {"judge_cases": [], "real_report": {}}
failures: list[str] = []
for name, calibration, expected in CALIBRATIONS:
    tags, reason = attribute.judge_fields(calibration)
    ok = tags is None and reason == expected
    if not ok:
        failures.append(f"{name}: 期望 (None, {expected!r})，实际 ({tags!r}, {reason!r})")
    out["judge_cases"].append(
        {
            "input": list(calibration) if calibration is not None else None,
            "tags": tags,
            "reason": reason,
            "expected_reason": expected,
            "ok": ok,
        }
    )

real = json.loads(
    (ROOT / "docs/verification/e1-failure-attribution-evidence/real/report.json").read_text(
        encoding="utf-8"
    )
)
real_ok = (
    real.get("judge_failure_tags") is None
    and isinstance(real.get("judge_reason"), str)
    and len(real["judge_reason"]) > 0
)
if not real_ok:
    failures.append(f"真实报告 judge 字段异常：{real.get('judge_failure_tags')!r} / {real.get('judge_reason')!r}")
out["real_report"] = {
    "path": "docs/verification/e1-failure-attribution-evidence/real/report.json",
    "success": real.get("success"),
    "failure_tags": real.get("failure_tags"),
    "judge_failure_tags": real.get("judge_failure_tags"),
    "judge_reason": real.get("judge_reason"),
    "ok": real_ok,
}
out["verdict"] = "PASS" if not failures else "FAIL"
out["failures"] = failures
print(json.dumps(out, ensure_ascii=False, indent=2))
raise SystemExit(0 if not failures else 1)
