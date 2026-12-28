#!/usr/bin/env bash
# 覆盖率读数：合并 partial 并出报告。**必须与 `scripts/gates.sh` 分开跑**——理由见那边
# 的注释（一次全量 pytest 就把删除额度花光，同一条命令里再删东西必被拦）。
set -euo pipefail
cd "$(dirname "$0")/.."

count=$(find . -maxdepth 1 -name '.coverage.*' | wc -l | tr -d ' ')
# 必须 frozen：`aiohttp>=3.14.5` 无上界，uv 在 Python 3.13 上会重新解析依赖并因该版本被 yank 而失败。
if [ "$count" -gt 0 ]; then
  UV_FROZEN=1 uv run --frozen coverage combine --keep
else
  echo "警告：没有 .coverage.* partial，直接读上一次合并的结果（可能陈旧）" >&2
fi

UV_FROZEN=1 uv run --frozen coverage report --fail-under=94 --keep-combined --show-missing
