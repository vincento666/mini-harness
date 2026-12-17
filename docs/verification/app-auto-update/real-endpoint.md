# app-auto-update 真实端点验收（Linux 实测；Windows 待 CI；macOS 降级未验证）

**日期**：2026-12-17 · **分支**：`change/app-auto-update` · **基线**：`649dd2e9`
**环境**：本沙箱 Linux x64，无 `/dev/fuse`、无 Xvfb 二进制但已有 `DISPLAY=:99`。AppImage 用 `APPIMAGE_EXTRACT_AND_RUN=1` 运行。

标注：**【measured】** 本次实测；**【inferred】** 由实测推出；**【unverified】** 未验证。

---

## 1. 构包与 feed（measured）

```bash
# 0.1.0
node scripts/version.mjs 0.1.0
PYTHON=$(uv python find --managed-python 3.13.5) PYTHON="$PYTHON" ./scripts/portable/build.sh
mkdir -p desktop/build && tar -xzf dist/mini-harness-0.1.0-linux-x86_64.tar.gz -C desktop/build
mv desktop/build/mini-harness-* desktop/build/runtime
cd desktop && npx electron-builder --config electron-builder.config.cjs --linux AppImage --x64 --publish never
node scripts/build-feed.mjs release
```

- **【measured】** `--publish never` 下 electron-builder **不写** `latest*.yml`（`PublishManager` 里 `if (this.isPublish)` 才写），所以由 `desktop/scripts/build-feed.mjs` 按同一格式生成；`latest-linux.yml` 见同目录 `latest-linux.yml`。
- **【measured】** AppImage 的 blockmap 是追加在文件尾部的（末尾 4 字节为压缩块长度），feed 里必须写 `blockMapSize`，否则差分下载因 `size=NaN` 退化为全量；生成器已按尾部 4 字节取值（`blockMapSize: 167499`）。
- **【measured】** Linux deb 在本沙箱构建失败：`Need executable 'ar' to convert dir to deb`（本机无 binutils/fakeroot，且无 sudo）。CI 的 `ubuntu-latest` 装 `fakeroot dpkg rpm` 后构建，见 package job。

| 文件 | 字节数 | sha256 |
|---|---|---|
| `mini-harness-0.1.0-linux-x86_64-unsigned.AppImage` | 162606690 | `1b5e57077d87f06385b91d874974e7ad1050f0653fca2bd0629b5045cb0e7f1f` |
| `mini-harness-0.1.1-linux-x86_64-unsigned.AppImage` | 162606647 | `33a432e1b1355b8ddcbb6817038cf4ce29256a4f45558c3bdae25825a7b54725` |

## 2. 0.1.0 → 0.1.1 真机更新（measured）

```bash
# 本地静态 feed（支持 Range；不支持时差分只会退化成全量）
node desktop/scripts/serve-feed.mjs /tmp/update-e2e/new 8129
# 旧版本
DISPLAY=:99 \
MINIHNS_UPDATE_URL=http://127.0.0.1:8129 \
MINIHNS_UPDATE_E2E_FROM=0.1.0 \
MINIHNS_UPDATE_E2E_RESULT=/tmp/update-e2e/result.json \
MINIHNS_NO_SANDBOX=1 APPIMAGE_EXTRACT_AND_RUN=1 \
APPIMAGE=/tmp/update-e2e/run/mini-harness-0.1.0-linux-x86_64-unsigned.AppImage \
  /tmp/update-e2e/run/mini-harness-0.1.0-linux-x86_64-unsigned.AppImage
```

feed 请求原文（`linux-feed.txt`）：

```
GET /latest-linux.yml 420 bytes
GET /mini-harness-0.1.1-linux-x86_64-unsigned.AppImage range 162439144-162606646/162606647
GET /mini-harness-0.1.1-linux-x86_64-unsigned.AppImage ranges=13 bytes=953042
```

- **【measured】** 差分生效：全量包 162,606,647 B，实际只取 167,503 B（尾段 blockmap）+ 953,042 B（13 个变更块）= **1,120,545 B（0.69%）**，没有整包下载。
- **【measured】** 旧进程日志（`linux-update-old.txt`）：`available 0.1.1` → `downloading` → `downloaded` → `installing` → 执行 `/tmp/update-e2e/run/mini-harness-0.1.1-linux-x86_64-unsigned.AppImage`；原地替换后文件名变为 0.1.1 版本名，旧文件被删除。
- **【measured】** 新版本自写结果（`linux-update-result.json`）：

```json
{"version":"0.1.1","index":200,"health":200,"root":"/home/trae/.config/mini-harness-desktop/runtime/0.1.1","url":"http://127.0.0.1:19420"}
```

- **【measured】** `~/.config/mini-harness-desktop/runtime/0.1.1` 存在（按 `app.getVersion()` 分目录）。
- **【measured】** 对更新后的 AppImage 再跑 `--smoke`（`linux-smoke-updated.txt`）：

```
smoke: version=0.1.1
smoke: index=200 health=200
smoke: PASS
```

## 3. Windows NSIS（待 CI，unverified）

- **【unverified】** 本沙箱无 Windows 环境；workflow 新增 `update-e2e (windows-latest)`：取 package job 的 0.1.0 NSIS 静默安装 → 起静态 feed → 旧版本检查/下载/退出 → NSIS `--updated --force-run` 静默覆盖并重启 → 新版本写 `version=0.1.1` 结果。
- 判据：`update-result.json` 的 `version === "0.1.1"`、`index/health === 200`、`root` 末段为 `0.1.1`；日志见该 job 运行页。**在 CI 跑绿之前不得写成已通过。**

## 4. macOS（降级通道，未签名/未公证，自动安装未验证）

- **【measured】** 按人裁，macOS 不走 Squirrel 自动替换：`check` 读 `latest-mac.yml`、下载 dmg（sha512 校验）、`shell.openPath` 打开安装包，提示拖进「应用程序」并在「系统设置 → 隐私与安全性」放行；单测覆盖该分支并断言 `quitAndInstall` 零调用。
- **【unverified】** 本环境无 macOS 主机、无证书：dmg/zip 产出由 CI 的 `macos-15` job 验；「打开 dmg 后人工覆盖安装」与 Gatekeeper 放行未在真机跑过。
- 证据必须按「降级、未签名、自动安装未验证」记录，不得与 Windows/Linux 的全自动混写。

## 5. 门禁（measured）

- `cd desktop && npm test`：48 tests，47 pass / 1 skip（packaged-runtime 需打包环境）/ 0 fail。
- `cd shell && npx tsc --noEmit`：0 错；`UV_FROZEN=1 npx vitest run`：78 files / 574 tests 全绿。
  - **环境注记**：本沙箱 `uv run` 重新解析依赖时因 aiohttp 4.0.0a0 被 yank 而失败（`kernel-diff.test.ts` 会调用 `uv run --project ..`），加 `UV_FROZEN=1` 用锁文件即恢复；与本次改动无关。
- `UV_FROZEN=1 uv run ruff format --diff src tests`（0 处待格式化）、`ruff check`、`mypy --strict`：全绿。
- pytest + 覆盖率见同目录 `pytest.log`（`src/` 仅版本常量变化）。
