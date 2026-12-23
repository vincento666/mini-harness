#!/usr/bin/env bash
# 提交前快检：格式 / 风格 / 类型；全量测试留给 CI。
set -euo pipefail
cd "$(dirname "$0")/.."

# 必须 frozen：`aiohttp>=3.14.5` 无上界，uv 在 Python 3.13 上会重新解析依赖并因该版本被 yank 而失败。
UV_FROZEN=1 uv run --frozen ruff format --diff src tests
UV_FROZEN=1 uv run --frozen ruff check src tests
UV_FROZEN=1 uv run --frozen mypy --strict src
