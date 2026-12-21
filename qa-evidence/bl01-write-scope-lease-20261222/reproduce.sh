#!/usr/bin/env bash
# BL-01 返修窄口径复验复现脚本（只读仓库，不推送、不改产品代码）。
# 用法：bash reproduce.sh <证据目录>
set -euo pipefail

REPO=/workspace/mini-harness-xxh9e7vg
SH=/trae/shared/agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8/team-write-scope-lease-impl-20261221
PROP=/trae/shared/agv2_8c6f8ab060a70bc54314483a66a8e38301d9685b/team-write-scope-lease-propose-20261221/team-write-scope-lease-propose.patch
TARGET=7cf90697a6fa6a676a5c57af9a8cbd1d4fd50a15
OLD=5da6977c2a39d3e987b037d62037acc05bb3b754
OUT=${1:?证据目录}
NEW_WT=/tmp/bl01-e
OLD_WT=/tmp/bl01-old
G="git -c user.name=verify -c user.email=verify@local"

mkdir -p "$OUT"
cd "$REPO"
git fetch --no-tags origin change/team-write-scope-lease-impl
git worktree remove --force "$NEW_WT" 2>/dev/null || true
git worktree remove --force "$OLD_WT" 2>/dev/null || true
git worktree add --detach "$NEW_WT" 7df16aa >/dev/null
git worktree add --detach "$OLD_WT" "$OLD" >/dev/null

cd "$NEW_WT"
{
  echo "### 基线 $(git rev-parse HEAD)"
  (cd "$SH" && sha256sum -c SHA256SUMS)
  echo "### 1) propose"; $G am "$PROP"
  echo "### 2) S1"; git apply "$SH/S1-table-and-dispatch.patch"
  echo "### 3) S2"; git apply "$SH/S2-tree-and-host.patch"
  echo "### 4) docs"; git apply "$SH/apply-docs-reanchor.patch"
  echo "### S1/S2 规模"; cat "$SH/diffstat-S1.txt" "$SH/diffstat-S2.txt"
  git add -A
  echo "### 重建树 $(git write-tree)"
  echo "### 目标树 $(git rev-parse "$TARGET^{tree}")"
  echo "### diff 行数：$(git diff "$TARGET" "$(git write-tree)" | wc -l)"
  echo "### 内核 0 字节：$(git diff 7df16aa -- src/mini_harness/loop/ src/mini_harness/tools/file_tools.py src/mini_harness/tools/registry.py | wc -c)"
} 2>&1 | tee "$OUT/01-apply-and-tree.txt"

cd "$NEW_WT" && UV_FROZEN=1 uv sync --frozen --default-index https://pypi.org/simple
cd "$OLD_WT" && UV_FROZEN=1 uv sync --frozen --default-index https://pypi.org/simple

{
  echo "===== 新实现 $TARGET ====="
  cd "$NEW_WT" && .venv/bin/python "$OUT/f2_probe.py" fast && .venv/bin/python "$OUT/f2_probe.py" real
  echo "===== 旧实现 $OLD（对照） ====="
  cd "$OLD_WT" && .venv/bin/python "$OUT/f2_probe.py" fast && .venv/bin/python "$OUT/f2_probe.py" real
} 2>&1 | tee "$OUT/02-f2-expiry.txt"

cd "$NEW_WT" && PYTHONPATH=$NEW_WT/tests:$NEW_WT/src .venv/bin/python "$OUT/obs_defaults.py" 2>&1 | tee "$OUT/03-ac1-defaults-recheck.txt"

cd "$NEW_WT"
{
  echo "### ruff format --check src tests"; UV_FROZEN=1 uv run --frozen ruff format --check src tests; echo "EXIT=$?"
  echo "### ruff check src tests"; UV_FROZEN=1 uv run --frozen ruff check src tests; echo "EXIT=$?"
  echo "### mypy --strict src"; UV_FROZEN=1 uv run --frozen mypy --strict src; echo "EXIT=$?"
  echo "### openspec validate team-write-scope-lease --strict"; UV_FROZEN=1 uv run --frozen openspec validate team-write-scope-lease --strict; echo "EXIT=$?"
} 2>&1 | tee "$OUT/04-gates-static.txt"

{
  echo "### coverage erase"; UV_FROZEN=1 uv run --frozen coverage erase
  echo "### coverage run -m pytest -q"; UV_FROZEN=1 uv run --frozen coverage run -m pytest -q; echo "EXIT=$?"
  echo "### coverage combine"; UV_FROZEN=1 uv run --frozen coverage combine
  echo "### coverage report"; UV_FROZEN=1 uv run --frozen coverage report --fail-under=94 --show-missing; echo "EXIT=$?"
} 2>&1 | tee "$OUT/05-coverage.txt"

cd "$REPO" && git worktree remove --force "$NEW_WT" && git worktree remove --force "$OLD_WT"
echo "完成：证据在 $OUT"
