#!/usr/bin/env bash
# 1.1 文档入口：scripts/real-endpoint-verify.py（宿主先起，脚本跑真实端点探针）
set -uo pipefail
ROOT=/tmp/qa/reg
RUN=/tmp/qa/runs/reg/script
TOKEN="qa-host-token-$(printf '0%.0s' {1..30})"
mkdir -p "$RUN/sessions" "$RUN/ws"
export MINIHNS_HOST_TOKEN="$TOKEN"
"$ROOT/.venv/bin/minihns" host --port 19530 \
  --session-dir "$RUN/sessions" --workspace "$RUN/ws" \
  --allow-auto-approval --provider openrouter --proxy "$HTTPS_PROXY" \
  > "$RUN/host.log" 2>&1 &
HOST_PID=$!
for _ in $(seq 1 100); do
  if curl -s -o /dev/null -H "Authorization: Bearer $TOKEN" http://127.0.0.1:19530/health; then break; fi
  sleep 0.3
done
python3 "$ROOT/scripts/real-endpoint-verify.py" \
  --host-url http://127.0.0.1:19530 \
  --provider openrouter \
  --base-url https://openrouter.ai/api/v1 \
  --token-env OPENROUTER_API_KEY \
  --model qwen/qwen4-35b-a3b \
  --evidence-out "$RUN/script-evidence.json" \
  > "$RUN/script-stdout.txt" 2> "$RUN/script-stderr.txt"
CODE=$?
kill $HOST_PID 2>/dev/null
wait $HOST_PID 2>/dev/null
echo "exit=$CODE"
echo "--- stdout ---"; cat "$RUN/script-stdout.txt"
echo "--- stderr ---"; cat "$RUN/script-stderr.txt"
echo "--- evidence ---"; head -c 1200 "$RUN/script-evidence.json" 2>/dev/null
