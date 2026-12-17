#!/bin/sh
# 构建 mini-harness 便携包（POSIX：Linux 出 tar.gz，macOS 出 tar.gz 并 ad-hoc 签名）。
# 只做「裁剪运行时 + 拷贝依赖」，不重打包解释器；运行时不依赖系统 Python / uv / npm。
#
# 用法：
#   ./scripts/portable/build.sh                    # 用 PATH 上的 python3
#   PYTHON=/opt/python/bin/python3.13 ./scripts/portable/build.sh
#   OUT_DIR=/tmp/out SKIP_UI=1 ./scripts/portable/build.sh
#
# 构建期需要：python（>=3.12，与目标平台同架构）、uv、npm（除非 SKIP_UI=1 且 shell/dist 已存在）。
# 产物：$OUT_DIR/mini-harness-<version>-<os>-<arch>.tar.gz
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO=$(CDPATH= cd -- "$SCRIPT_DIR/../.." && pwd)
OUT_DIR=${OUT_DIR:-"$REPO/dist"}
PYTHON=${PYTHON:-python3}
SKIP_UI=${SKIP_UI:-0}

die() { printf '错误：%s\n' "$*" >&2; exit 1; }
say() { printf '%s\n' "$*"; }

"$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' \
    || die "需要 Python >= 3.12：$PYTHON"
command -v uv >/dev/null 2>&1 || die "构建期需要 uv（只用于下载依赖，不进产物）"

VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' "$REPO/pyproject.toml" | head -n 1)
[ -n "$VERSION" ] || die "读不到 pyproject.toml 里的 version"
PY_VERSION=$("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])')
PY_EXE=$("$PYTHON" -c 'import sys; print(sys.executable)')
STDLIB=$("$PYTHON" -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')
LIBDIR=$("$PYTHON" -c 'import sysconfig; print(sysconfig.get_config_var("LIBDIR") or "")')
OS_NAME=$(uname -s | tr 'A-Z' 'a-z')
ARCH=$(uname -m)
NAME="mini-harness-$VERSION-$OS_NAME-$ARCH"

[ -d "$STDLIB" ] || die "找不到 stdlib：$STDLIB"
[ -x "$PY_EXE" ] || die "找不到解释器可执行文件：$PY_EXE"

WORK=$(mktemp -d "${TMPDIR:-/tmp}/minihns-bundle.XXXXXX")
trap 'rm -rf "$WORK"' EXIT INT TERM
STAGE="$WORK/$NAME"
LIB_DST="$STAGE/lib/python$PY_VERSION"
SITE_DST="$LIB_DST/site-packages"

say "解释器：${PY_EXE}（Python ${PY_VERSION}）"
say "stdlib：$STDLIB"
say "产物名：$NAME"

mkdir -p "$STAGE/bin" "$STAGE/lib" "$STAGE/config" "$STAGE/run" "$STAGE/data" "$SITE_DST"

# 1) 解释器本体。用 -L 跟随符号链接，产物里不放指向系统路径的链接。
cp -L "$PY_EXE" "$STAGE/bin/python$PY_VERSION"
chmod 755 "$STAGE/bin/python$PY_VERSION"

# 2) stdlib + lib-dynload。lib-dynload 里是 _ssl / _hashlib / _socket 等二进制模块，必须保留。
cp -a "$STDLIB/." "$LIB_DST/"

# 3) 裁剪：只删运行 Web 控制面用不到的标准库与缓存。
for dir in test tests idlelib tkinter turtledemo ensurepip lib2to3 pydoc_data venv; do
    rm -rf "$LIB_DST/$dir"
done
rm -rf "$LIB_DST"/config-*
rm -rf "$LIB_DST/site-packages"
# Debian/Ubuntu 的 sitecustomize.py 是指向 /etc 的绝对符号链接，会把系统路径带进产物。
rm -f "$LIB_DST/sitecustomize.py" "$LIB_DST/usercustomize.py"
mkdir -p "$SITE_DST"
find "$LIB_DST" -name __pycache__ -type d -prune -exec rm -rf {} +

# 4) 第三方依赖：按 uv.lock 同步到构建期 venv，再整份拷进包内 site-packages。
#    不用 `uv pip install --target`：那会重新解析索引，锁文件里固定的版本在镜像上未必有。
(cd "$REPO" && uv sync --frozen --no-dev --python "$PY_EXE" --quiet)
VENV_SITE="$REPO/.venv/lib/python$PY_VERSION/site-packages"
[ -d "$VENV_SITE" ] || die "uv sync 后找不到 $VENV_SITE"
cp -a "$VENV_SITE/." "$SITE_DST/"
# 项目自身由下一步拷源码；editable 的 .pth 指向构建机路径，不能进产物。
rm -rf "$SITE_DST"/mini_harness "$SITE_DST"/mini_harness-*.dist-info
rm -f "$SITE_DST"/_editable_impl_mini_harness.pth "$SITE_DST"/__editable__*.pth
find "$SITE_DST" -name __pycache__ -type d -prune -exec rm -rf {} +

# 5) 项目自身：直接拷包，不经过 wheel 构建（运行期只需要 import 路径）。
cp -a "$REPO/src/mini_harness" "$SITE_DST/mini_harness"
find "$SITE_DST/mini_harness" -name __pycache__ -type d -prune -exec rm -rf {} +

# 6) 共享 libpython：静态链接的解释器没有这一项；动态链接的必须随包带走。
if [ -n "$LIBDIR" ] && [ -d "$LIBDIR" ]; then
    for lib in "$LIBDIR"/libpython"$PY_VERSION"*.so* "$LIBDIR"/libpython"$PY_VERSION"*.dylib; do
        if [ -e "$lib" ]; then
            cp -a "$lib" "$STAGE/lib/"
        fi
    done
    # macOS 的 _ssl 等扩展可能引用同目录的其它 dylib；整份拷走才是可迁移的。
    if [ "$OS_NAME" = darwin ]; then
        for lib in "$LIBDIR"/*.dylib; do
            if [ -e "$lib" ]; then
                cp -a "$lib" "$STAGE/lib/"
            fi
        done
    fi
fi

# 7) UI 构建产物。
UI_SRC="$REPO/shell/dist"
if [ ! -f "$UI_SRC/index.html" ]; then
    if [ "$SKIP_UI" = 1 ]; then
        die "shell/dist 不存在且 SKIP_UI=1；先跑 npm --prefix shell ci && npm --prefix shell run build"
    fi
    command -v npm >/dev/null 2>&1 || die "shell/dist 不存在且没有 npm"
    say "构建 UI（构建期一次性，运行期不需要 npm）…"
    (cd "$REPO/shell" && npm ci --no-audit --no-fund && npm run build)
fi
cp -a "$UI_SRC" "$STAGE/ui"

# 8) 启停脚本（Unix 一套）。
cp "$SCRIPT_DIR/start.sh" "$STAGE/start.sh"
cp "$SCRIPT_DIR/stop.sh" "$STAGE/stop.sh"
chmod 755 "$STAGE/start.sh" "$STAGE/stop.sh"

# 9) macOS：arm64 上未签名二进制会被内核拒绝，逐文件签名。
#    有 Developer ID 时用 MINIHNS_MAC_SIGN_IDENTITY 指定身份（与 Electron 壳同证书），
#    没配置就 ad-hoc（`-`），产物仍会被 Gatekeeper 拦，属于未签名内测。
if [ "$OS_NAME" = darwin ]; then
    command -v codesign >/dev/null 2>&1 || die "macOS 构建需要 codesign"
    # 去掉可能随 cp -a 带进来的扩展属性，否则 codesign 会报 resource fork 残留。
    xattr -cr "$STAGE" 2>/dev/null || true
    IDENTITY=${MINIHNS_MAC_SIGN_IDENTITY:--}
    if [ "$IDENTITY" = "-" ]; then
        say "ad-hoc 签名 …"
    else
        say "使用 Developer ID 签名嵌套运行时：$IDENTITY"
    fi
    find "$STAGE" -type f \( -name '*.so' -o -name '*.dylib' -o -path "$STAGE/bin/*" \) -print0 \
        | xargs -0 -n 1 codesign --force --sign "$IDENTITY" >/dev/null 2>&1 || die "codesign 失败"
    # 解释器若仍指向系统 Framework，产物不可迁移：只提示，交给构建者换可重定位解释器。
    if otool -L "$STAGE/bin/python$PY_VERSION" 2>/dev/null | grep -q 'Python.framework'; then
        say "警告：解释器仍链接 Python.framework，换 python-build-standalone 等可重定位构建后重打。"
    fi
fi

# 10) 自举校验：产物解释器必须能只靠包内 lib/python + lib-dynload 起来。
say "校验产物解释器自举 …"
if ! PYTHONHOME="$STAGE" PYTHONNOUSERSITE=1 \
    LD_LIBRARY_PATH="$STAGE/lib" DYLD_LIBRARY_PATH="$STAGE/lib" \
    "$STAGE/bin/python$PY_VERSION" -c 'import json, ssl, sqlite3, ctypes' >/dev/null 2>&1; then
    die "产物解释器无法自举（缺 libpython / dylib / lib-dynload）"
fi

# 11) 打包：tar.gz 保留可执行位与符号链接；zip 会把链接实体化，所以 Unix 不用 zip。
mkdir -p "$OUT_DIR"
ARTIFACT="$OUT_DIR/$NAME.tar.gz"
tar -czf "$ARTIFACT" -C "$WORK" "$NAME"

FILES=$(find "$STAGE" -type f | wc -l | tr -d ' ')
SIZE=$(du -h "$ARTIFACT" | cut -f1)
say "完成：$ARTIFACT"
say "压缩后 ${SIZE}；解压后 ${FILES} 个文件；解压后体积 $(du -sh "$STAGE" | cut -f1)"
say "用法：tar -xzf $(basename "$ARTIFACT") && cd $NAME && ./start.sh"
