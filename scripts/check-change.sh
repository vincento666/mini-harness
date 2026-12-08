#!/usr/bin/env bash
# 归档前校验：契约、任务、UAT、变异、规格结构。任一缺失即非零退出。
# 用法：scripts/check-change.sh <change-id>
set -euo pipefail
cd "$(dirname "$0")/.."

id="${1:?用法: scripts/check-change.sh <change-id>}"
dir="openspec/changes/$id"
fail=0

check_file() {
  if [ ! -s "$1" ]; then
    echo "缺：$1" >&2
    fail=1
  fi
}

if [ -s "$dir/verification-contract.md" ]; then
  :
else
  check_file "docs/verification/$id-contract.md"
fi
uat="docs/verification/$id-uat.md"
check_file "$uat"
check_file "docs/verification/$id-mutation.md"

# ADR-0050：观察表必须分「原始证据」与「判决」两栏。这里只查结构是否填完；
# 执行者与判决者是否为独立代理，机器无法验证，仍由评审人核对。
if [ -s "$uat" ]; then
  if ! grep -q '原始证据' "$uat"; then
    echo "UAT 缺「原始证据」栏：$uat" >&2
    fail=1
  fi
  if ! grep -Eq '\|[[:space:]]*(PASS( WITH FINDINGS)?|FAIL)[[:space:]]*\|' "$uat"; then
    echo "UAT 表没有判决（PASS / PASS WITH FINDINGS / FAIL）：$uat" >&2
    fail=1
  fi
fi

if grep -q '^- \[ \]' "$dir/tasks.md" 2>/dev/null; then
  echo "tasks 还有未勾项：" >&2
  grep -n '^- \[ \]' "$dir/tasks.md" >&2
  fail=1
fi

uv run openspec validate "$id" --strict || fail=1

if [ "$fail" -ne 0 ]; then
  echo "归档检查未通过" >&2
  exit 1
fi
echo "归档检查通过：$id"
