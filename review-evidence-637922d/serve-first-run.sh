#!/usr/bin/env bash
# 复核用「首开」环境：空会话目录 + 干净 config，host 19416 / web 19426 / OpenAI 兼容桩 19431。
set -u
cd /workspace/mini-harness-j871rqkz/review-637922d/shell || exit 1
rm -rf .e2e-start && mkdir -p .e2e-start/ws-default .e2e-start/sessions

UV_FROZEN=1 MINIHNS_HOST_TOKEN=e2e-host-token-0123456789abcdef0123 MINIHNS_E2E_KEY=e2e-stub-key \
  MINIHNS_CONFIG_DIR=.e2e-start/config \
  uv run --frozen --project .. minihns host --http --port 19416 \
  --allow-auto-approval --workspace .e2e-start/ws-default --session-dir .e2e-start/sessions > .e2e-start/host.log 2>&1 &
HOST_PID=$!

node e2e/stub-openai.mjs 19431 > .e2e-start/stub.log 2>&1 &
STUB_PID=$!

UV_FROZEN=1 MINIHNS_HOST_TOKEN=e2e-host-token-0123456789abcdef0123 MINIHNS_WEB_TOKEN=e2e-web-token-0123456789abcdef0123 \
  uv run --frozen --project .. minihns web --port 19426 --upstream http://127.0.0.1:19416 \
  --static-dir dist > .e2e-start/web.log 2>&1 &
WEB_PID=$!

echo "host=$HOST_PID stub=$STUB_PID web=$WEB_PID"
wait
