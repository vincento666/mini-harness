#!/usr/bin/env bash
# sidecar 门禁：TS 类型 + 契约与冻结基线测试 + vendored 副本漂移对账。
# 钉住 1 条已知失败（2026-12-31 人审裁）：stage-wip-limit.test.ts 的
# "013.2 the delete / undo restore …" 要读冻结源 web/app/prototype/workspace.tsx，
# 按 ADR-0082 §4 不在副本范围内；其余任何失败都算门禁红。
set -euo pipefail
cd "$(dirname "$0")/.."

npx tsc --noEmit

report="$(mktemp "${TMPDIR:-/tmp}/schedule-adapter-gate.XXXXXX")"
trap 'rm -f "$report"' EXIT
npx vitest run --reporter=json --outputFile="$report" || true
python3 - "$report" <<'PY'
import json
import sys

PINNED = (
    "stage-wip-limit.test.ts::013.2 the delete / undo restore sends the "
    "recorded stage's limit, and addStage keeps it"
)
# 通过数下限：冻结基线 92 条 + 本轮契约用例，减去钉住的 1 条；用例被删或被跳过会跌破。
# 2027-01-02（F2）：基线 135 → 本轮新增 3 条 canonical 端点面／单条目读用例，下限同步抬到 138。
# 2027-01-02（CAS）：新增 11 条用例（副本 CAS 4 条 + 适配层 A1–A5／D-5／并发 7 条），实测通过数 149，下限抬到 149。
MIN_PASSED = 149
data = json.load(open(sys.argv[1]))
failed = [
    f"{suite['name'].rsplit('/', 1)[-1]}::{case['title']}"
    for suite in data["testResults"]
    for case in suite["assertionResults"]
    if case["status"] == "failed"
]
print(
    f"vitest：{data['numPassedTests']} passed / {data['numFailedTests']} failed"
    f"（钉住的已知失败 {failed.count(PINNED)} 条）"
)
unexpected = [name for name in failed if name != PINNED]
if unexpected:
    sys.exit("门禁红：出现钉住清单之外的失败\n" + "\n".join(unexpected))
if data["numPassedTests"] < MIN_PASSED:
    sys.exit(f"门禁红：通过数 {data['numPassedTests']} 低于下限 {MIN_PASSED}（用例被删或被跳过）")
PY

python3 ../../scripts/check-vendored-core-drift.py
