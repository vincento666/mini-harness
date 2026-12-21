#!/bin/sh
# mini-harness 便携包：按 pidfile 优雅停止，清理 pidfile 与残留监听端口。
# 没在跑时也返回 0（幂等）。
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
RUN_DIR="$ROOT/run"
HOST_PORT=${MINIHNS_HOST_PORT:-19410}
WEB_PORT=${MINIHNS_WEB_PORT:-19420}

say() { printf '%s\n' "$*"; }

pid_of() { [ -f "$1" ] && cat "$1" 2>/dev/null || true; }
is_alive() {
    pid=$(pid_of "$1")
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

stop_pidfile() {
    pidfile=$1
    pid=$(pid_of "$pidfile")
    if [ -z "$pid" ]; then
        rm -f "$pidfile"
        return 0
    fi
    if ! kill -0 "$pid" 2>/dev/null; then
        say "pidfile 已过期（pid $pid 不在）：$(basename "$pidfile")"
        rm -f "$pidfile"
        return 0
    fi
    kill -TERM "$pid" 2>/dev/null || true
    n=0
    while kill -0 "$pid" 2>/dev/null && [ "$n" -lt 100 ]; do
        sleep 0.1
        n=$((n + 1))
    done
    if kill -0 "$pid" 2>/dev/null; then
        say "进程 $pid 未在 10s 内退出，发送 SIGKILL。"
        kill -KILL "$pid" 2>/dev/null || true
    fi
    rm -f "$pidfile"
    say "已停止 $(basename "$pidfile" .pid)（pid ${pid}）。"
}

# 残留端口：pidfile 丢了、或子进程另起时，按端口兜底清理。这两个端口由本包独占。
clean_port() {
    port=$1
    command -v lsof >/dev/null 2>&1 || return 0
    pids=$(lsof -ti "tcp:$port" -sTCP:LISTEN 2>/dev/null || true)
    [ -n "$pids" ] || return 0
    say "清理残留监听端口 ${port}（pid: ${pids}）。"
    kill -TERM $pids 2>/dev/null || true
    sleep 0.5
    pids=$(lsof -ti "tcp:$port" -sTCP:LISTEN 2>/dev/null || true)
    [ -n "$pids" ] && kill -KILL $pids 2>/dev/null || true
    return 0
}

# 先停 web（浏览器入口），再停 host（数据面）。
stop_pidfile "$RUN_DIR/web.pid"
stop_pidfile "$RUN_DIR/host.pid"
clean_port "$WEB_PORT"
clean_port "$HOST_PORT"

say "mini-harness 已停止。"
