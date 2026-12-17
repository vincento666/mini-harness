# app-auto-update 真实端点验收（Linux 实测；Windows 待 CI；macOS 降级未验证）

**日期**：2026-12-17 · **分支**：`change/app-auto-update` · **基线**：`649dd2e9`
**环境**：本沙箱 Linux x64，无 `/dev/fuse`，用 `APPIMAGE_EXTRACT_AND_RUN=1` + `DISPLAY=:99` 运行。

标注：**【measured】** 本次实测；**【inferred】** 由实测推出；**【unverified】** 未验证。

---

## 0. 本次交互（按 DSH 官方版收敛，人裁）

- **【measured】** `autoDownload = false`、`autoInstallOnAppQuit = false`：启动后静默检查，不弹窗、不自动下载。
- **【measured】** 用户确认后才下载：E2E 里由 `updater.download()` 模拟「下载更新」按钮，`download-progress` 驱动进度。
- **【measured】** 下载校验完成后再确认一次重启（界面文案「正在运行的任务会被中断」），确认后 `quitAndInstall(true, true)`：NSIS `/S` 静默安装并自动重启。
- **【measured】** Windows 产物三样：`setup.exe`（唯一热更新通道）、portable exe、zip 压缩包；portable 与 zip 标注不参与自动更新（zip 内写 `resources/install-channel=zip`）。
- **【measured】** NSIS `perMachine: false` + `allowElevation: false`：按用户装到 `%LOCALAPPDATA%\Programs`，静默更新不需要 UAC（**未在 Windows 真机验证**，见 §3）。
- **【measured】** 更新源：GitHub tag release（`provider: github`、`channel: latest`、正式 release）。GitHub 的 `releases/latest` 跳过 prerelease，所以发正式 release 而不是开 `allowPrerelease`；客户端 `allowPrerelease` 保持 `false`。与 DSH 的 generic 不同，这是产品选择。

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

- **【measured】** `--publish never` 下 electron-builder **不写** `latest*.yml`（`PublishManager` 里 `if (this.isPublish)` 才写），所以由 `desktop/scripts/build-feed.mjs` 按同一格式生成；原文见同目录 `latest-linux.yml`。
- **【measured】** AppImage 的 blockmap 追加在文件尾部（末尾 4 字节为压缩块长度），feed 必须写 `blockMapSize`，否则差分因 `size=NaN` 退化为全量；生成器按尾部 4 字节取值（`blockMapSize: 167528`）。
- **【measured】** feed 生成器只收当前版本（文件名含 `-${version}-`）的产物。本地重跑时 `release/` 会残留旧版本；混进 `files[]` 会让 electron-updater 选到旧文件名并 404（本轮首次真跑就踩到，已加单测锁住）。
- **【measured】** Linux deb 在本沙箱构建失败：`Need executable 'ar' to convert dir to deb`（无 binutils/fakeroot/sudo）；CI 的 `ubuntu-latest` 装 `fakeroot dpkg rpm` 后构建。

| 文件 | 字节数 | sha256 |
|---|---|---|
| `mini-harness-0.1.0-linux-x86_64-unsigned.AppImage` | 162606684 | `e92fe3b24bf7fd15a231471579f2dba6c63c77704bdd1476078e86e867acc34b` |
| `mini-harness-0.1.1-linux-x86_64-unsigned.AppImage` | 162606676 | `78182a26cffdaf630a40ecf5f1b6f69daa755ef5c37aedf2a74ac3bff171452e` |

## 2. 0.1.0 → 0.1.1 真机更新（measured）

```bash
# 本地静态 feed（支持 Range；不支持时差分只会退化成全量）
node desktop/scripts/serve-feed.mjs /tmp/update-e2e/new 8130
# 旧版本：静默检查 → 确认下载 → 下载完成 → 确认安装 → 重启
DISPLAY=:99 \
MINIHNS_UPDATE_URL=http://127.0.0.1:8130 \
MINIHNS_UPDATE_E2E_FROM=0.1.0 \
MINIHNS_UPDATE_E2E_RESULT=/tmp/update-e2e/result.json \
MINIHNS_NO_SANDBOX=1 APPIMAGE_EXTRACT_AND_RUN=1 \
APPIMAGE=/tmp/update-e2e/run/mini-harness-0.1.0-linux-x86_64-unsigned.AppImage \
  /tmp/update-e2e/run/mini-harness-0.1.0-linux-x86_64-unsigned.AppImage
```

旧进程日志原文（`linux-update-old.txt`，节选状态行）：

```
updater: checking
updater: available 0.1.1
update-e2e: check phase=available version=0.1.1 message=发现新版本 0.1.1
updater: downloading 0.1.1
updater: downloaded 0.1.1
update-e2e: download phase=downloaded message=新版本 0.1.1 已下载，重启后安装
updater: installing 0.1.1
Executing: /tmp/update-e2e/run/mini-harness-0.1.1-linux-x86_64-unsigned.AppImage with args:
```

feed 请求原文（`linux-feed.txt`）：

```
GET /latest-linux.yml 420 bytes
GET /mini-harness-0.1.1-linux-x86_64-unsigned.AppImage range 162439144-162606675/162606676
GET /mini-harness-0.1.1-linux-x86_64-unsigned.AppImage ranges=12 bytes=1065345
```

- **【measured】** 差分生效：全量包 162,606,676 B，实际只取 167,532 B（尾段 blockmap）+ 1,065,345 B（12 个变更块）= **1,232,877 B（0.758%）**，没有整包下载。
- **【measured】** 旧进程按新交互走完 `available → downloading → downloaded → installing`，安装时执行新版本文件并原地替换（`run/` 下只剩 0.1.1 文件名）。
- **【measured】** 新版本自写结果（`linux-update-result.json`）：

```json
{"version":"0.1.1","index":200,"health":200,"root":"/home/trae/.config/mini-harness-desktop/runtime/0.1.1","url":"http://127.0.0.1:19420"}
```

- **【measured】** `~/.config/mini-harness-desktop/runtime/0.1.1` 存在（按 `app.getVersion()` 分目录）。
- **【measured】** 对更新后的 AppImage 再跑 `--smoke`（`linux-smoke-updated.txt` 末尾）：

```
smoke: root=/home/trae/.config/mini-harness-desktop/runtime/0.1.1
smoke: version=0.1.1
smoke: url=http://127.0.0.1:19420
smoke: index=200 health=200
smoke: PASS
```

## 3. Windows NSIS（待 CI，unverified）

- **【unverified】** 本沙箱无 Windows 环境；workflow 的 `update-e2e (windows-latest)` 取 package job 的 0.1.0 NSIS 静默安装 → 起静态 feed → 旧版本静默检查 / 确认下载 / 退出 → NSIS `/S --force-run` 静默覆盖并重启 → 新版本写 `version=0.1.1` 结果。**在 CI 跑绿之前不得写成已通过。**
- 判据：`update-result.json` 的 `version === "0.1.1"`、`index/health === 200`、`root` 末段为 `0.1.1`。
- **【inferred】** per-user 安装（`perMachine: false`、`allowElevation: false`）意味着静默更新不需要 UAC；CI 无交互桌面，若安装器用 `ExecShellAsUser` 拉起新版本失败，job 会先断言已安装 exe 版本为 `0.1.1`，再手动重启并做冒烟（用户侧等价操作）。
- **【measured，源码层】** 未签名：Windows 签名钩子已接（`WIN_CSC_LINK` / `CSC_LINK` + `WIN_CSC_KEY_PASSWORD` / `CSC_KEY_PASSWORD`），当前 secrets 为空，产物名带 `-unsigned`，`Get-AuthenticodeSignature` 校验步骤跳过。
- **【unverified，用户可见后果】** 未签名安装包首次运行会被 SmartScreen 拦：安装说明必须写「点『更多信息』→『仍要运行』」。
- **【decision】** 公开发布前必须先定 publisher 身份再签名并保持稳定：从「无签名」切到某个签名主体，或在签名主体之间切换，会让 NSIS 的 `publisherName` 校验与既有更新链对不上，存在断链风险；这是一次性迁移，不能等到发版后随手换证书。

## 4. macOS（降级通道，未签名/未公证，自动安装未验证）

- **【measured】** 按人裁，macOS 不走 Squirrel 自动替换：`check` 读 `latest-mac.yml` 只进入 `available`；确认后下载 dmg（sha512 校验）；`install` = `shell.openPath` 打开安装包，提示拖进「应用程序」并在「系统设置 → 隐私与安全性」放行；单测断言 `quitAndInstall` 零调用。
- **【unverified】** 本环境无 macOS 主机、无证书：dmg/zip 产出由 CI 的 `macos-15` job 验；「打开 dmg 后人工覆盖安装」与 Gatekeeper 放行未在真机跑过。
- 证据必须按「降级、未签名、自动安装未验证」记录，不得与 Windows/Linux 的全自动混写。

## 5. 门禁（measured）

- `cd desktop && npm test`：47 tests，46 pass / 1 skip（packaged-runtime 需打包环境）/ 0 fail。
- `cd shell && npx tsc --noEmit`：0 错；`UV_FROZEN=1 npx vitest run`：78 files / 575 tests 全绿。
  - **环境注记**：本沙箱 `uv run` 重新解析依赖时因 aiohttp 4.0.0a0 被 yank 而失败（`kernel-diff.test.ts` 会调用 `uv run --project ..`），加 `UV_FROZEN=1` 用锁文件即恢复；与本次改动无关。
- `npx playwright test`（shell 主 E2E）：47 passed（1.3m）。
- `UV_FROZEN=1 uv run ruff format --diff src tests`（0 处待格式化）、`ruff check`、`mypy --strict`：全绿。
- pytest + 覆盖率见同目录 `pytest.txt`（`src/` 仅版本常量变化；版本已还原 0.1.0）。

## 6. 三端产物与元数据（待第 5 次 CI run，unverified）

- **【unverified】** 本次发布改成「正式 release + `latest*.yml` 与安装包同 release + Windows 三个产物（setup/portable/zip）」，上一轮 run 49956879639 的包与 sha256 是旧方案产物（无 Windows zip、feed 走 `update-feed`），**不作为本次验收证据**。
- 本轮判据：CI 运行页 annotation 里逐行有 `::notice::ARTIFACT <文件名> <字节数> bytes sha256=<hash>`，覆盖 6 个安装包（Windows setup/portable/zip、macOS dmg/zip、Linux AppImage）+ 3 个 `latest*.yml` + blockmap；跑绿后把原文抄进本节。
