#!/bin/bash
# 语义替身：只实现 LinuxBwrapWriteDeny 用到的那部分 bwrap 参数。
# 目的不是替代 bwrap，而是在没有 bubblewrap 的机器上验证「同一 argv」的挂载拓扑：
#   --ro-bind / /  → 每个顶层目录 bind 到自身后 remount,ro
#   --tmpfs /tmp   → 在 /tmp 挂一个新 tmpfs
#   --bind ws ws   → 工作区以 rw bind 盖回来
# 已知差异：/ 自身没有整体 ro；/dev 保持 rw 以便 /dev/null；含嵌套挂载的顶层
# （如 /home）可能 ro 失败；未实现网络隔离。
set -u

if [ "${MINIBWRAP_NS:-}" != "1" ]; then
  exec unshare -m --map-root-user --fork --pid env MINIBWRAP_NS=1 "$0" "$@"
fi

ws_src=""; ws_dst=""; tmpdir=""; declare -a cmd=(); declare -a exports=()
while [ $# -gt 0 ]; do
  case "$1" in
    --ro-bind) shift 3 ;;
    --bind) ws_src="$2"; ws_dst="$3"; shift 3 ;;
    --dev) shift 2 ;;
    --proc) shift 2 ;;
    --tmpfs) tmpdir="$2"; shift 2 ;;
    --setenv) exports+=("$2=$3"); shift 3 ;;
    --unshare-pid|--die-with-parent) shift ;;
    --) shift; cmd=("$@"); break ;;
    *) echo "minibwrap: 不认识的参数 $1" >&2; exit 64 ;;
  esac
done

stage="/home/trae/.minibwrap-stage"
mkdir -p "$stage"
mount --bind "$ws_src" "$stage" || exit 65

for p in /*; do
  [ "$p" = "/dev" ] && continue
  mount --bind "$p" "$p" 2>/dev/null || true
  mount -o remount,ro,bind "$p" 2>/dev/null || true
done

if [ -n "$tmpdir" ]; then
  mount -t tmpfs tmpfs "$tmpdir" || exit 66
fi
mkdir -p "$ws_dst"
mount --bind "$stage" "$ws_dst" || exit 67

for item in "${exports[@]:-}"; do
  [ -n "$item" ] && export "$item"
done

cd "$ws_dst" || exit 68
exec "${cmd[@]}"
