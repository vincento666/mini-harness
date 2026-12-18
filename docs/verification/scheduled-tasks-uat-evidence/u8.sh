#!/usr/bin/env bash
# U8：建 interval 1m 任务 → 停宿主 190 秒 → 重启 → 会话只多一个。
# 用法：UAT_TOKEN=<host token> bash docs/verification/scheduled-tasks-uat-evidence/u8.sh
set -u
ROOT=${UAT_ROOT:-/workspace/mini-harness-km50jy49}
DIR=${UAT_DIR:-/tmp/uat-sched/u8}
PORT=${UAT_PORT:-19411}
TOKEN=${UAT_TOKEN:?UAT_TOKEN 未设置}
rm -rf "$DIR"
mkdir -p "$DIR/conf" "$DIR/home" "$DIR/ws" "$DIR/sessions"
printf '%s' '[{"content":"好","finish_reason":"stop"}]' > "$DIR/turns.json"

start_host() {
  cd "$ROOT" || exit 1
  MINIHNS_CONFIG_DIR="$DIR/conf" MINIHNS_HOME="$DIR/home" MINIHNS_HOST_TOKEN="$TOKEN" \
    uv run --no-sync minihns host --http --port "$PORT" --provider mock \
    --fixture "$DIR/turns.json" --workspace "$DIR/ws" --session-dir "$DIR/sessions" \
    > "$DIR/host.log" 2>&1 &
  HOST_PID=$!
  for _ in $(seq 1 100); do
    if curl -s -o /dev/null -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:$PORT/health"; then
      return 0
    fi
    sleep 0.2
  done
  echo "host 未就绪" >&2
  return 1
}

stop_host() {
  kill -TERM "$HOST_PID" 2>/dev/null
  wait "$HOST_PID" 2>/dev/null
}

count_sessions() {
  curl -s -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:$PORT/sessions" \
    | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["sessions"]))'
}

start_host || exit 1
echo "created_at=$(date -Is) sessions_before=$(count_sessions)"
curl -s -X POST -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"name\":\"U8 补一次\",\"prompt\":\"补跑验证\",\"kind\":\"interval\",\"expression\":\"1m\",\"timezone\":\"Asia/Shanghai\",\"workspace\":\"$DIR/ws\",\"provider_id\":\"\"}" \
  "http://127.0.0.1:$PORT/schedules"
echo
stop_host
echo "stopped_at=$(date -Is)"
sleep 190
echo "restart_at=$(date -Is)"
start_host || exit 1
sleep 6
echo "sessions_after_restart=$(count_sessions)"
curl -s -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:$PORT/schedules"
echo
sleep 25
echo "sessions_after_next_tick=$(count_sessions)"
echo "session_ids=$(curl -s -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:$PORT/sessions")"
stop_host
echo "DONE"
