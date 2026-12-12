#!/usr/bin/env bash
# 归档前校验：契约、任务、UAT、变异、证据审计、规则表、规格结构。任一缺失即非零退出。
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

contract="$dir/verification-contract.md"
if [ ! -s "$contract" ]; then
  contract="docs/verification/$id-contract.md"
fi
check_file "$contract"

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

# 2026-12-10：交付前证据审计的 Attention 段必须落在归档文档里。
# 优先看独立的 -audit.md；没有再退到 UAT / 契约。
attention=""
for candidate in "docs/verification/$id-audit.md" "$uat" "$contract"; do
  if [ -s "$candidate" ] && grep -Eiq '^#{1,6}[[:space:]]+.*Attention' "$candidate"; then
    attention="$candidate"
    break
  fi
done
if [ -z "$attention" ]; then
  echo "缺「Attention」段：在 docs/verification/$id-audit.md、$uat 或 $contract 里补交付前证据审计结论" >&2
  fail=1
fi

# 2026-12-10：判据必须标证据等级（读到 / 推到 / 跑到 / 真实应用复现）。
if [ -s "$contract" ]; then
  if ! grep -q '证据等级' "$contract"; then
    echo "契约缺「证据等级」列：$contract" >&2
    fail=1
  fi
  if ! grep -Eq '读到|推到|跑到|真实应用复现' "$contract"; then
    echo "契约没有证据等级读数（读到 / 推到 / 跑到 / 真实应用复现）：$contract" >&2
    fail=1
  fi
fi

if grep -q '^- \[ \]' "$dir/tasks.md" 2>/dev/null; then
  echo "tasks 还有未勾项：" >&2
  grep -n '^- \[ \]' "$dir/tasks.md" >&2
  fail=1
fi

# 规则表、收件箱寿命、续期证据与退役证明；baseline 拦住静默删除。
uv run python scripts/check-lessons.py --today "$(date +%F)" --baseline docs/lessons-rules.lock || fail=1

# 内层模块不得依赖 cli；events / provider / context 只依赖 events / contracts。
uv run python scripts/check-import-boundaries.py || fail=1

uv run openspec validate "$id" --strict || fail=1

if [ "$fail" -ne 0 ]; then
  echo "归档检查未通过" >&2
  exit 1
fi
echo "归档检查通过：$id"
