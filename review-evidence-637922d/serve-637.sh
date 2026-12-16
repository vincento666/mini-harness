#!/usr/bin/env bash
# 复核用本地服务：宿主 19411 + web 19421（静态 dist），只在本沙箱里跑判据。
set -u
cd /workspace/mini-harness-j871rqkz/review-637922d/shell || exit 1
rm -rf .e2e && mkdir -p .e2e/ws-default .e2e/sessions
cp e2e/fixtures/0123456789abcdef0123456789abcdef.jsonl .e2e/sessions/0123456789abcdef0123456789abcdef.jsonl
cp e2e/fixtures/accounting.jsonl .e2e/sessions/fedcba9876543210fedcba9876543210.jsonl
cp e2e/fixtures/v1-attempt.jsonl .e2e/sessions/feedfacefeedfacefeedfacefeedface.jsonl

UV_FROZEN=1 MINIHNS_HOST_TOKEN=e2e-host-token-0123456789abcdef0123 MINIHNS_E2E_KEY=e2e-stub-key \
  MINIHNS_CONFIG_DIR=.e2e/config \
  uv run --frozen --project .. minihns host --http --port 19411 --fixture e2e/fixtures/turns.json \
  --allow-auto-approval --workspace .e2e/ws-default --session-dir .e2e/sessions > .e2e/host.log 2>&1 &
HOST_PID=$!

UV_FROZEN=1 MINIHNS_HOST_TOKEN=e2e-host-token-0123456789abcdef0123 MINIHNS_WEB_TOKEN=e2e-web-token-0123456789abcdef0123 \
  uv run --frozen --project .. minihns web --port 19421 --upstream http://127.0.0.1:19411 \
  --static-dir dist > .e2e/web.log 2>&1 &
WEB_PID=$!

echo "host=$HOST_PID web=$WEB_PID"
wait
