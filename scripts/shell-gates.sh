#!/usr/bin/env bash
# shell-gates.sh — 壳（shell/）门禁
#
# 规则出处：shell/ARCHITECTURE.md；判据出处：
# openspec/changes/shell-s0-skeleton/specs/web-shell/spec.md。
# 顺序：边界扫描（便宜）→ npm ci → typecheck → vitest → build → Playwright。
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/shell/src"
fail=0

# report <规则名> <目录> <ERE>
report() {
  local rule="$1" dir="$2" pattern="$3" hits
  [ -d "$dir" ] || return 0
  hits="$(grep -RInE --include='*.ts' --include='*.tsx' -- "$pattern" "$dir" || true)"
  if [ -n "$hits" ]; then
    printf 'FAIL  %s\n      规则出处：shell/ARCHITECTURE.md\n%s\n' "$rule" "$hits"
    fail=1
  fi
}

UI_IMPORT="(from|import|require)[[:space:]]*\(?[[:space:]]*['\"](react|react-dom|zustand)['\"]"
SIDE_EFFECT="(^|[^[:alnum:]_$])fetch[[:space:]]*\(|(^|[^[:alnum:]_$])EventSource|(^|[^[:alnum:]_$])setTimeout|(^|[^[:alnum:]_$])setInterval"
DOM_GLOBAL="(^|[^[:alnum:]_$])localStorage|(^|[^[:alnum:]_$])window[[:space:].]|(^|[^[:alnum:]_$])document[[:space:].]"

# 1. core 必须是纯 TS：无框架、无 side effect、无 DOM。
report "core 禁止 UI 框架 import" "$SRC/core" "$UI_IMPORT"
report "core 禁止 fetch/EventSource/定时器" "$SRC/core" "$SIDE_EFFECT"
report "core 禁止 localStorage/window/document" "$SRC/core" "$DOM_GLOBAL"
report "core 禁止 import runtime/stores/components" "$SRC/core" \
  "['\"][^'\"]*(runtime/|stores/|components/)"

# 2. runtime 是框架无关的副作用边界。
report "runtime 禁止 UI 框架 import" "$SRC/runtime" "$UI_IMPORT"

# 3. components 只渲染与派发意图。
report "components 禁止 fetch/EventSource/定时器" "$SRC/components" "$SIDE_EFFECT"
report "components 禁止越层 import core/reduce 或 runtime/controller" "$SRC/components" \
  "['\"][^'\"]*(core/reduce|runtime/controller)['\"]"

# 4. stores 只做订阅、选择器与意图转发。
report "stores 禁止 fetch/EventSource/定时器/localStorage" "$SRC/stores" "$SIDE_EFFECT|$DOM_GLOBAL"

# 5. 全树安全渲染：正文走 Markdown 子集但结果必须是 React 节点；其余 payload 一律纯文本。
report "禁止 dangerouslySetInnerHTML/innerHTML" "$SRC" "dangerouslySetInnerHTML|innerHTML"

# 6. 运行时代码不得硬编码宿主/控制面端口。
report "禁止硬编码端口 19410/19420" "$SRC" "19410|19420"

if [ "$fail" -ne 0 ]; then
  echo "shell-gates: 边界扫描失败" >&2
  exit 1
fi

echo "shell-gates: 边界扫描通过"

cd "$ROOT/shell" || exit 1

# 依赖装齐再跑后续步骤；本地反复跑可用 SHELL_GATES_SKIP_INSTALL=1 跳过。
if [ "${SHELL_GATES_SKIP_INSTALL:-0}" != "1" ]; then
  echo "shell-gates: npm ci"
  npm ci || exit 1
fi

echo "shell-gates: typecheck"
npm run typecheck || exit 1

# 判据：`shell/tests/fixtures/mock-turn.jsonl` 经内核 `fold` 与壳 `reduce` 投影出的 user/assistant
# 文本序列逐条相等（且条数 > 1）。单独一步是为了让这条「内核 ↔ 壳」唯一差分判据在门禁日志里可归因。
echo "shell-gates: kernel-diff（内核 fold ↔ 壳 reducer 消息序列逐条相等）"
npx vitest run tests/core/kernel-diff.test.ts --reporter=basic || exit 1

echo "shell-gates: vitest"
npm run test -- --reporter=basic || exit 1

echo "shell-gates: Playwright（webServer 启动前自建 dist）"
npm run e2e -- --reporter=line || exit 1

echo "shell-gates: Playwright P1.5 通知与模型切换（独立 host/web，避免共享限流窗口）"
npx playwright test -c playwright.p15.config.ts --reporter=line || exit 1

echo "shell-gates: Playwright 已结束会话自动恢复（独立 host/web，避免共享限流窗口）"
npx playwright test -c playwright.resume.config.ts --reporter=line || exit 1

echo "shell-gates: Playwright 首次启动 provider 引导（独立空会话宿主）"
npx playwright test -c playwright.start.config.ts --reporter=line || exit 1

echo "shell-gates: 全部门禁通过"
exit 0
