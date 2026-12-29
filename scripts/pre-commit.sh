#!/usr/bin/env bash
# 提交前快检：格式 / 风格 / 类型；全量测试留给 CI。
set -euo pipefail
cd "$(dirname "$0")/.."

# 必须 frozen：`aiohttp>=3.14.5` 无上界，uv 在 Python 3.13 上会重新解析锁定版本并失败，
# 本脚本随后在 set -e 下半途退出、把提交整个挡下。--frozen 只按 uv.lock 装，不重解析。
UV_FROZEN=1 uv run --frozen ruff format --diff src tests
UV_FROZEN=1 uv run --frozen ruff check src tests
UV_FROZEN=1 uv run --frozen mypy --strict src
