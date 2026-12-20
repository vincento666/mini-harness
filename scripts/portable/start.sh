#!/bin/sh
# mini-harness 便携包：启动 host（数据面）与 web（浏览器控制面）两个独立进程。
# 首次运行生成两个令牌（0600）；只绑定 127.0.0.1；写 run/*.pid；轮询健康检查到 200 才返回。
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
CONFIG_DIR="$ROOT/config"
RUN_DIR="$ROOT/run"
# 会话与 workspace 的落点：调用方（桌面壳）可用 MINIHNS_HOME 指到用户主目录；
# 没给时仍落在包内 data/，直接跑便携包的老行为不变。
DATA_DIR=${MINIHNS_HOME:-$ROOT/data}
BIND_HOST=127.0.0.1
# 端口可配，默认沿用仓库里的默认值（host 19410 / web 19420）。
HOST_PORT=${MINIHNS_HOST_PORT:-19410}
WEB_PORT=${MINIHNS_WEB_PORT:-19420}

say() { printf '%s\n' "$*"; }
die() { printf '错误：%s\n' "$*" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || die "需要 curl 做健康检查"

case "$HOST_PORT" in '' | *[!0-9]*) die "MINIHNS_HOST_PORT 必须是数字：$HOST_PORT" ;; esac
case "$WEB_PORT" in '' | *[!0-9]*) die "MINIHNS_WEB_PORT 必须是数字：$WEB_PORT" ;; esac
[ "$HOST_PORT" != "$WEB_PORT" ] || die "host 与 web 不能用同一个端口"

# 自带解释器 + stdlib；site-packages 走 PYTHONPATH，不依赖系统 Python / uv。
PYTHON_BIN=
for candidate in "$ROOT"/bin/python3.*; do
    if [ -x "$candidate" ]; then
        PYTHON_BIN=$candidate
        break
    fi
done
[ -n "$PYTHON_BIN" ] || die "包内缺少解释器：bin/python3.*"
PY_NAME=$(basename "$PYTHON_BIN")
SITE_DIR="$ROOT/lib/$PY_NAME/site-packages"
[ -d "$SITE_DIR" ] || die "包内缺少 site-packages：$SITE_DIR"
export PYTHONPATH="$SITE_DIR"
export PYTHONHOME="$ROOT"
export PYTHONNOUSERSITE=1
export LD_LIBRARY_PATH="$ROOT/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# macOS 不认 LD_LIBRARY_PATH；PBS 的 @rpath 兜底。
export DYLD_LIBRARY_PATH="$ROOT/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
# 会话日志、workspace 都落在 DATA_DIR（默认包内 data/，桌面壳指到 ~/.mini-harness）。
export MINIHNS_HOME="$DATA_DIR"

umask 077
mkdir -p "$CONFIG_DIR" "$RUN_DIR" "$DATA_DIR"
chmod 700 "$CONFIG_DIR" "$RUN_DIR"

pid_of() { [ -f "$1" ] && cat "$1" 2>/dev/null || true; }
is_alive() {
    pid=$(pid_of "$1")
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

ensure_token() {
    token_file=$1
    if [ ! -s "$token_file" ]; then
        "$PYTHON_BIN" -c 'import secrets; print(secrets.token_urlsafe(32))' >"$token_file"
    fi
    chmod 600 "$token_file"
}
ensure_token "$CONFIG_DIR/web-token"
ensure_token "$CONFIG_DIR/host-token"
WEB_TOKEN=$(cat "$CONFIG_DIR/web-token")
HOST_TOKEN=$(cat "$CONFIG_DIR/host-token")

probe() {
    curl -fsS --max-time 2 -o /dev/null \
        -H "Authorization: Bearer $WEB_TOKEN" \
        "http://$BIND_HOST:$WEB_PORT/api/health" >/dev/null 2>&1
}

print_ready() {
    say "mini-harness 已就绪：http://$BIND_HOST:$WEB_PORT"
    say "带令牌直达（fragment 不进服务端日志）：http://$BIND_HOST:$WEB_PORT/#token=$WEB_TOKEN"
    say "令牌文件：config/web-token（0600）；停止：./stop.sh"
}

wait_health() {
    limit=$(($1 * 10))
    n=0
    while [ "$n" -lt "$limit" ]; do
        probe && return 0
        is_alive "$RUN_DIR/host.pid" || return 1
        is_alive "$RUN_DIR/web.pid" || return 1
        sleep 0.1
        n=$((n + 1))
    done
    return 1
}

stop_pidfile() {
    pidfile=$1
    pid=$(pid_of "$pidfile")
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
        kill -TERM "$pid" 2>/dev/null || true
        n=0
        while kill -0 "$pid" 2>/dev/null && [ "$n" -lt 100 ]; do
            sleep 0.1
            n=$((n + 1))
        done
        kill -0 "$pid" 2>/dev/null && kill -KILL "$pid" 2>/dev/null || true
    fi
    rm -f "$pidfile"
}

# 幂等：整套已经在跑且健康，就只提示，不再起第二份。
if is_alive "$RUN_DIR/web.pid" && is_alive "$RUN_DIR/host.pid" && probe; then
    print_ready
    say "已在运行，未重复启动。"
    exit 0
fi
# 半套或未健康的残留：先收干净再起，避免两个进程抢同一端口。
if is_alive "$RUN_DIR/web.pid" || is_alive "$RUN_DIR/host.pid"; then
    if wait_health 10; then
        print_ready
        say "已在运行，未重复启动。"
        exit 0
    fi
    say "检测到未健康运行的残留进程，先停止再启动。"
    stop_pidfile "$RUN_DIR/web.pid"
    stop_pidfile "$RUN_DIR/host.pid"
fi
rm -f "$RUN_DIR/web.pid" "$RUN_DIR/host.pid"
: >"$RUN_DIR/host.log"
: >"$RUN_DIR/web.log"

# 桌面壳的「完全访问」要靠 /health.capabilities 事前判断是否可选；许可只由启动方显式给，
# 所以这里如实下发两个服务器级开关。宿主仍只绑 127.0.0.1，不触发远程可达的禁令。
# 它们只是许可：新会话仍按请求体的两轴装配，缺省仍是 workspace-write + ask。
MINIHNS_HOST_TOKEN="$HOST_TOKEN" nohup "$PYTHON_BIN" -m mini_harness.cli.main host \
    --http --host "$BIND_HOST" --port "$HOST_PORT" \
    --allow-danger-full-access --allow-auto-approval \
    --session-dir "$DATA_DIR/sessions" \
    >>"$RUN_DIR/host.log" 2>&1 &
echo $! >"$RUN_DIR/host.pid"

MINIHNS_WEB_TOKEN="$WEB_TOKEN" MINIHNS_HOST_TOKEN="$HOST_TOKEN" nohup "$PYTHON_BIN" \
    -m mini_harness.cli.main web \
    --host "$BIND_HOST" --port "$WEB_PORT" \
    --upstream "http://$BIND_HOST:$HOST_PORT" \
    --static-dir "$ROOT/ui" \
    >>"$RUN_DIR/web.log" 2>&1 &
echo $! >"$RUN_DIR/web.pid"

if wait_health 60; then
    print_ready
    exit 0
fi

say "启动失败（60s 内健康检查未到 200），最近日志："
tail -n 20 "$RUN_DIR/host.log" >&2 || true
tail -n 20 "$RUN_DIR/web.log" >&2 || true
stop_pidfile "$RUN_DIR/web.pid"
stop_pidfile "$RUN_DIR/host.pid"
exit 1
