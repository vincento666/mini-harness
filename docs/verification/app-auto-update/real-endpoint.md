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
- `npx playwright test`（shell 主 E2E）：47 passed（1.3m）。
- `UV_FROZEN=1 uv run ruff format --diff src tests`（0 处待格式化）、`ruff check`、`mypy --strict`：全绿。
- pytest + 覆盖率见同目录 `pytest.log`（`src/` 仅版本常量变化）。

## 6. 三端产物与元数据（CI run 49956879639，tag `nightly-20261217-52a10c7`，measured）

来源：release 上的 `SHA256SUMS-*.txt` 原文（每份都含 `::notice::` 行，可直接在运行页读到）。

| 文件 | 字节数 | sha256 |
|---|---|---|
| `mini-harness-0.1.0-linux-x86_64-unsigned.AppImage` | 162586207 | `8dd291e47a5f327ef20a077d0ce84f26f7193de80fc07c3deb30f823225819bf` |
| `mini-harness-0.1.0-linux-amd64-unsigned.deb` | 129530952 | `e23de5ce84efa85d6e8922a4b977b1a6f19655e95a004c6bda16d5e2a47b955f` |
| `mini-harness-0.1.0-mac-arm64-unsigned.dmg` | 145238995 | `5bc337d21963455b8d247c4e7b7f1c4f30b6f9e5b0ff849fbfcf9426fef3975d` |
| `mini-harness-0.1.0-mac-arm64-unsigned.zip` | 141441898 | `ea4c25e43464a1f09813bc9a4721f0360f34ca6c6f837941f292dd033034fc11` |
| `mini-harness-0.1.0-win-x64-setup-unsigned.exe` | 133639460 | `d9317e0edce4698082c2209f96a2c7c65afcb500e5551e0dbcf5e197e0801eb2` |
| `mini-harness-0.1.0-win-x64-portable-unsigned.exe` | 120445159 | `0d8b1375a9da1facc5cde1c20ac61ad35855af2d9f38c57302f04f8a4c2d96c9` |
| `latest-linux.yml` | 420 | `b978fcd551ff1ef7bacb8b067b025c476929b57d9b3f97404c2924e44429e7af` |
| `latest.yml` | 412 | `f9d09f0831c293b379bf641e00665c49078f8992a3e33ceb5e11dad6d583ba83` |
| `latest-mac.yml` | 404 | `c5b7c3060f3ce3860f883a4828e93880c1422215999b07143ef3c1d2b7205881` |
| `mini-harness-0.1.0-win-x64-setup-unsigned.exe.blockmap` | 140879 | `04cdc0b9ca36af0e19aa8b90feeee7b815850d6d5781acf3229ca3ee2f52cd9e` |
| `mini-harness-0.1.0-mac-arm64-unsigned.zip.blockmap` | 150579 | `dc616ac1fd405d282b5bf2041ecc195e390283ee460f659d78cf63c61400e12e` |
| `mini-harness-0.1.0-mac-arm64-unsigned.dmg.blockmap` | 152573 | `4db30bc464fe9a7f4ba247d47330a69c5230607b8a1af545033c8cc0e6777418` |

- **【measured】** 固定 feed `update-feed` 的三份 `latest*.yml` 已把 `path` / `files[].url` 改写成 `.../releases/download/nightly-20261217-52a10c7/...` 的绝对 URL，安装包与 blockmap 不复制到 feed release。
- **【measured】** AppImage 没有独立 `.blockmap` 文件：blockmap 嵌在 AppImage 尾部（`blockMapSize: 167539`），差分由 `FileWithEmbeddedBlockMapDifferentialDownloader` 读取。
- **【measured】** deb 与 portable 不在 `latest*.yml` 的 `files[]` 里（生成器只收 setup / AppImage / zip），与「这两类不支持自更新」一致。

