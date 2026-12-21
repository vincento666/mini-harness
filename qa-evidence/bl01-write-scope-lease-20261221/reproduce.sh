#!/usr/bin/env bash
# BL-01（team-write-scope-lease）独立验收复现脚本（只读仓库，不推送、不改产品代码）。
# 用法：bash reproduce.sh <证据目录>
set -euo pipefail

REPO=/workspace/mini-harness-xxh9e7vg
SH=/trae/shared/agv2_dc7d3d02ebdd6693d52c04b674c427764ef2f6e8/team-write-scope-lease-impl-20261221
PROP=/trae/shared/agv2_8c6f8ab060a70bc54314483a66a8e38301d9685b/team-write-scope-lease-propose-20261221/team-write-scope-lease-propose.patch
OUT=${1:?证据目录}
WT=/tmp/bl01-repro
G="git -c user.name=verify -c user.email=verify@local"

mkdir -p "$OUT"
cd "$REPO"
git fetch --no-tags origin exp/agent-team-0.1.5
rm -rf "$WT"
git worktree add --detach "$WT" 7df16aa
cd "$WT"

{
  echo "### 基线：$(git rev-parse HEAD)  $(git log -1 --format=%s)"
  echo "### 校验和"
  (cd "$SH" && sha256sum -c SHA256SUMS)
  (cd "$(dirname "$PROP")" && sha256sum -c SHA256SUMS)
  echo "### 1) propose（git am）"
  $G am "$PROP"
  echo "### 2) S1（git apply --check + apply）"
  git apply --check -v "$SH/S1-table-and-dispatch.patch"
  git apply "$SH/S1-table-and-dispatch.patch"
  echo "### 3) S2"
  git apply --check -v "$SH/S2-tree-and-host.patch"
  git apply "$SH/S2-tree-and-host.patch"
  echo "### 4) docs 重锚"
  git apply --check -v "$SH/apply-docs-reanchor.patch"
  git apply "$SH/apply-docs-reanchor.patch"
  echo "### 应用后工作区状态"
  git status --short
  git add -A
  echo "### 最终树（A/B/C 三条导出路径应同为 3cb1c88…）"
  git write-tree
  echo "### 内核零 diff（loop/ + file_tools.py + registry.py）"
  git diff --stat 7df16aa -- src/mini_harness/loop/ src/mini_harness/tools/file_tools.py src/mini_harness/tools/registry.py
  echo "字节数：$(git diff 7df16aa -- src/mini_harness/loop/ src/mini_harness/tools/file_tools.py src/mini_harness/tools/registry.py | wc -c)"
} 2>&1 | tee "$OUT/01-apply.txt"

# 门禁（本轮实测；pytest 全量约 12 分钟）
cd "$WT"
UV_FROZEN=1 uv sync --frozen --default-index https://pypi.org/simple
{
  echo "### ruff format --check src tests"; UV_FROZEN=1 uv run --frozen ruff format --check src tests; echo "EXIT=$?"
  echo "### ruff check src tests"; UV_FROZEN=1 uv run --frozen ruff check src tests; echo "EXIT=$?"
  echo "### mypy --strict src"; UV_FROZEN=1 uv run --frozen mypy --strict src; echo "EXIT=$?"
  echo "### openspec validate team-write-scope-lease --strict"
  UV_FROZEN=1 uv run --frozen openspec validate team-write-scope-lease --strict; echo "EXIT=$?"
} 2>&1 | tee "$OUT/02-gates.txt"

{
  echo "### coverage erase"; UV_FROZEN=1 uv run --frozen coverage erase
  echo "### coverage run -m pytest -q"; UV_FROZEN=1 uv run --frozen coverage run -m pytest -q; echo "EXIT=$?"
  echo "### coverage combine"; UV_FROZEN=1 uv run --frozen coverage combine
  echo "### coverage report"; UV_FROZEN=1 uv run --frozen coverage report --fail-under=94 --show-missing; echo "EXIT=$?"
} 2>&1 | tee "$OUT/03-coverage.txt"

# 独立验收用例（QA 自写，跑完即删；文件留在证据目录里可复跑）
cp "$OUT/test_zz_bl01_independent.py" "$WT/tests/test_zz_bl01_independent.py"
UV_FROZEN=1 uv run --frozen pytest tests/test_zz_bl01_independent.py -q -s 2>&1 | tee "$OUT/04-independent-tests.txt"
rm -f "$WT/tests/test_zz_bl01_independent.py"

cd "$REPO" && git worktree remove --force "$WT"
echo "完成：证据在 $OUT"
