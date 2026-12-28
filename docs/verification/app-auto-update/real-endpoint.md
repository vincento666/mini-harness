# app-auto-update 真实端点验收（Linux / Windows 实测；macOS 降级未签名未验证）

**日期**：2026-12-17 · **分支**：`change/app-auto-update` · **基线**：`649dd2e9` · **验收提交**：`ad97877`
**环境**：Linux 沙箱 x64（无 `/dev/fuse`，`APPIMAGE_EXTRACT_AND_RUN=1` + `DISPLAY=:99`）；Windows 由 CI `windows-latest` 真跑；macOS 由 CI `macos-15` 出包与冒烟。

标注：**【measured】** 本次实测；**【inferred】** 由实测推出；**【unverified】** 未验证。

---

## 0. 交互与渠道（人裁后落地）

- **【measured】** `autoDownload = false`、`autoInstallOnAppQuit = false`：启动后静默检查，不弹窗、不自动下载。
- **【measured】** 用户确认后才下载：`updater.download()` → `download-progress`；下载校验完成后再确认一次重启（界面与对话框都提示「正在运行的任务会被中断」），确认后 `quitAndInstall(true, true)`：NSIS `/S` 静默安装并自动重启。
- **【measured】** 更新源：GitHub tag release（`provider: github`、`channel: latest`、正式 release）。GitHub 的 `releases/latest` 跳过 prerelease，所以发正式 release 而不是开 `allowPrerelease`；客户端 `allowPrerelease` 保持 `false`。与 DSH 的 generic 不同，这是产品选择。
- **【measured】** Windows 产物三样：`setup.exe`（唯一热更新通道）、portable exe、zip 压缩包；portable 与 zip 标注不参与自动更新（zip 内写 `resources/install-channel=zip`）。
- **【measured，源码层】** NSIS `perMachine: false` + `allowElevation: false`：按用户装到 `%LOCALAPPDATA%\Programs`。CI 的静默安装/更新全程没有 UAC 交互（无交互桌面也成功），**据此推断**真实 per-user 安装不需要提权；`【inferred】` 不是逐点击观测。
- **【unverified，用户可见】** 未签名安装包首次运行会被 SmartScreen 拦：安装说明写「点『更多信息』→『仍要运行』」。**公开发布前必须先定 publisher 身份再签名并保持稳定**，否则既有更新链可能因 `publisherName` 校验对不上而断掉。

## 1. 本地 Linux 构包与 feed（measured）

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
- **【measured】** feed 生成器只收当前版本（文件名含 `-${version}-`）的产物。本地重跑时 `release/` 会残留旧版本；混进 `files[]` 会让 electron-updater 选到旧文件名并 404（本轮首次真跑就踩到，已加单测与变异 M5 锁住）。
- **【measured】** 本沙箱构建 deb 失败：`Need executable 'ar'`（无 binutils/fakeroot/sudo）；CI 的 `ubuntu-latest` 装依赖后构建成功，见 §6。

| 文件 | 字节数 | sha256 |
|---|---|---|
| `mini-harness-0.1.0-linux-x86_64-unsigned.AppImage` | 162606684 | `e92fe3b24bf7fd15a231471579f2dba6c63c77704bdd1476078e86e867acc34b` |
| `mini-harness-0.1.1-linux-x86_64-unsigned.AppImage` | 162606676 | `78182a26cffdaf630a40ecf5f1b6f69daa755ef5c37aedf2a74ac3bff171452e` |

## 2. 本地 0.1.0 → 0.1.1 真机更新（measured）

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

## 3. Windows NSIS 真机更新（CI `windows-latest`，measured）

运行页：<https://github.com/vincento666/mini-harness/actions/runs/49971682406> · job `真机更新一次（windows-latest）` **success**。

annotation 原文（运行页匿名可读）：

```
WINDOWS_E2E installed 0.1.0
WINDOWS_E2E old app exited code=0
WINDOWS_E2E installer relaunch missed; installed exe version=0.1.1
WINDOWS_E2E manual restart exited code=0
update-result {"version":"0.1.1","index":200,"health":200,"root":"C:\\Users\\runneradmin\\AppData\\Roaming\\mini-harness-desktop\\runtime\\0.1.1","url":"http://127.0.0.1:19420"}
UPDATE E2E windows PASS old=0.1.0 new=0.1.1
```

- **【measured】** NSIS 0.1.0 静默安装成功；旧版本按新交互走完检查 → 确认下载 → 退出（code 0）。
- **【measured】** 安装后 exe 的 `FileVersion` 与 `update-result.version` 都是 `0.1.1`，runtime 目录末段也是 `0.1.1`（`...\runtime\0.1.1` 存在），`index/health` 均 200 —— 用户要求的两条断言都成立。
- **【measured，限制】** CI 没有交互桌面，NSIS 用 `ExecShellAsUser` 拉起新版本这一步**静默失败**（`installer relaunch missed`）；job 于是手动重启已安装的 exe 完成冒烟。也就是说：**文件替换与版本切换已实测；「安装器自动重启」在 CI 无桌面环境下未观测到**。真实桌面上 `quitAndInstall(true, true)` 会带 `--force-run`，但本环境无法证明，标注 `【unverified】`。
- **【measured】** 静默安装/更新全程无 UAC 弹窗阻塞（无交互桌面仍成功）；per-user 路径为 `%LOCALAPPDATA%\Programs\mini-harness`。
- **【measured】** 未签名：secrets 为空，产物名带 `-unsigned`，`Get-AuthenticodeSignature` 校验步骤跳过。首次安装需在 SmartScreen 点「更多信息 → 仍要运行」；公开发布前先定 publisher 身份再签名。

## 4. macOS（降级通道，未签名/未公证，自动安装未验证）

- **【measured】** 按人裁，macOS 不走 Squirrel 自动替换：`check` 读 `latest-mac.yml` 只进入 `available`；确认后下载 dmg（sha512 校验）；`install` = `shell.openPath` 打开安装包，提示拖进「应用程序」并在「系统设置 → 隐私与安全性」放行；单测断言 `quitAndInstall` 零调用。
- **【measured】** CI `macos-15` 产出 dmg + zip 与 blockmap，dmg 冒烟通过（`SMOKE macos dmg PASS`）。
- **【unverified】** 无 macOS 主机、无证书：「打开 dmg 后人工覆盖安装」、Gatekeeper 放行、Squirrel 路径均未在真机跑过。
- 证据必须按「降级、未签名、自动安装未验证」记录，不得与 Windows/Linux 的全自动混写。

## 5. 门禁（measured）

- `cd desktop && npm test`：48 tests，47 pass / 1 skip（packaged-runtime 需打包环境）/ 0 fail。
- `cd shell && npx tsc --noEmit`：0 错；`UV_FROZEN=1 npx vitest run`：78 files / 575 tests 全绿。
- `npx playwright test`（shell 主 E2E）：47 passed（1.3m）。
- `UV_FROZEN=1 uv run ruff format --diff src tests`（165 files already formatted）、`ruff check`（All checks passed）、`mypy --strict src`（61 files，0 错）：全绿。
- `UV_FROZEN=1 coverage erase/run/combine/report`：**1527 passed / 29 skipped，TOTAL 94.14%**（地板 94%），原文见同目录 `pytest.txt`。
- **环境注记**：本沙箱 `uv run` 重新解析依赖时因 aiohttp 4.0.0a0 被 yank 而失败（`kernel-diff.test.ts` 会调用 `uv run --project ..`），加 `UV_FROZEN=1` 用锁文件即恢复；与本次改动无关。

## 6. 三端产物与更新源（CI run 49971682406，tag `nightly-20261217-ad97877`，measured）

来源：运行页 annotation 里的 `::notice::ARTIFACT <文件名> <字节数> bytes sha256=<hash>` 原文（匿名可读），逐行抄录如下。

| 文件 | 字节数 | sha256 |
|---|---|---|
| `mini-harness-0.1.0-linux-x86_64-unsigned.AppImage` | 162590370 | `a23ecbb63feb6a0c4e54e87aafe11df4f8e631b730e1e7c0ad72f28d183c3558` |
| `mini-harness-0.1.0-linux-amd64-unsigned.deb` | 129531632 | `b3092c770d5a45a921fbc50e803639f9eb96f3151f4d3818697c0e6c7e953fa6` |
| `mini-harness-0.1.0-mac-arm64-unsigned.dmg` | 145240651 | `1c370acfe589539ee1cf8e56e86e6193ae0f82eecb85675bcc25faecd4ad4946` |
| `mini-harness-0.1.0-mac-arm64-unsigned.zip` | 141443264 | `56e707dd850211e2a204ec16e4e490237dd6a1789dd63443512cc06e9ad31e46` |
| `mini-harness-0.1.0-win-x64-setup-unsigned.exe` | 133640656 | `91cb1a3142dae01af82cb213202ce8a626a85cb40d3b193e85e89253f96c19aa` |
| `mini-harness-0.1.0-win-x64-portable-unsigned.exe` | 120448201 | `927bf3be2045a1d11a480a992693a4e05cd57a0e0fc8f5621179ed78146be91d` |
| `mini-harness-0.1.0-win-x64-unsigned.zip` | 169566080 | `98e12f74e69d151e5b01b2a00379c3100b1923c6c4d56932bce1b87b85b14951` |
| `latest.yml` | 412 | `156ead10f5290bccbb95ba9f6b943f38c2dbb7c6e3f18f2a60ee9c17e2d10060` |
| `latest-linux.yml` | 420 | `dc36d6850ff864baae1a44a8b0db0753c937e7fdccc792cf1648b0f7d625e1dd` |
| `latest-mac.yml` | 601 | `5e1d8826b9f2eb3f28f45de45f00fa5437ae71c8347ecbe0ef2fffdf168ed449` |
| `mini-harness-0.1.0-win-x64-setup-unsigned.exe.blockmap` | 140924 | `99782908fa4991bb69790859143a705c717f9860f2494735bb6c655bb0ff36cd` |
| `mini-harness-0.1.0-mac-arm64-unsigned.zip.blockmap` | 150710 | `6a9bf135d3dad2b660974865af2b7845139cc546ea0e93a37e6b99a4d226f6df` |
| `mini-harness-0.1.0-mac-arm64-unsigned.dmg.blockmap` | 151771 | `a0205a37ec045fad9b8db4e82a6471f1574d7cd362e33ee331f2c4d715fdc059` |

- **【measured】** 正式 release：<https://github.com/vincento666/mini-harness/releases/tag/nightly-20261217-ad97877>（非 prerelease，`--latest`），`latest*.yml` 与安装包、blockmap 同一 release。
- **【measured】** 更新源 `https://github.com/vincento666/mini-harness/releases/latest/download` 匿名可取到三份 feed（原文 `github-feed.txt`）：`latest.yml` 只列 NSIS setup；`latest-linux.yml` 列 AppImage 且带 `blockMapSize`；`latest-mac.yml` 以 zip 为 `path`，同时列 dmg 供降级通道。
- **【measured】** AppImage 没有独立 `.blockmap` 文件：blockmap 嵌在 AppImage 尾部（`blockMapSize: 167606`），差分由 `FileWithEmbeddedBlockMapDifferentialDownloader` 读取。
- **【measured】** portable 与 Windows zip 不在 `latest*.yml` 的 `files[]` 里；zip 内写 `resources/install-channel=zip`，启动时判为 `unsupported`，与「这两类不支持自更新」一致。
- **【measured】** 用 0.1.0 AppImage 对真实 GitHub feed 跑 `--check-update`（`github-check-update.txt`）：

```
updater: checking
updater: up-to-date
check-update: current=0.1.0 phase=up-to-date version=- message=已是最新版本
```

  GitHub provider 能匿名解析 `releases/latest/download/latest-linux.yml` 并完成版本比较；**「发现新版本 → 下载 → 安装」对真实 GitHub release 未跑**（要跑需要一个更高的正式 release，本 change 不发布 0.1.1），该链路由本地静态 feed 的 0.1.0→0.1.1 真机验证覆盖，标注 `【measured，静态 feed】` + `【unverified，GitHub 下载】`。
- **【measured】** CI `update-e2e` 的 Linux 端同样跑通：`UPDATE E2E linux PASS old=mini-harness-0.1.0-linux-x86_64-unsigned.AppImage new=mini-harness-0.1.1-linux-x86_64-unsigned.AppImage`。
