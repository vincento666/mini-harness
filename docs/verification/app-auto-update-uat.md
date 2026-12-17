# app-auto-update UAT 场次（独立执行与判决）

**执行者 / 判决者**：测试工程师（独立代理，非实现者；未参与实现，未改产品代码）
**日期**：2026-12-17
**被测**：`change/app-auto-update` @ `2117b10`（三端产物来自 release `nightly-20261217-ad97877` @ `ad97877`）
**判决适用版本**：**0.1.1**（正式 release `nightly-20261217-b24c189`）——本轮在 0.1.1 上执行；0.1.0 只当更新起点
**基线**：`integration/nightly-2026-12-17` @ `649dd2e9`
**环境**：Linux 沙箱 x64；无 `/dev/fuse` → `APPIMAGE_EXTRACT_AND_RUN=1`；X11 `:99`
**被测应用**：0.1.0 取 GitHub release 的 `mini-harness-0.1.0-linux-x86_64-unsigned.AppImage`；0.1.1 用同一源码本地构建（与 `real-endpoint.md` §1 同路径）；deb 形态用 release 的 deb 解包树（`resources/package-type=deb`）
**方法**：Electron `--remote-debugging-port` + CDP 操作真实「关于 mini-harness」弹窗（点击、读 DOM、截图），每场次独立进程与独立 `--user-data-dir`；更新请求由本地静态 feed（`uat/tools/devfeed.mjs`）逐条记录到 `feed-u*.log`。首开的 provider 引导在观察前关闭（不属于更新交互）。
**判决口径**：只对可自动化、可复核的观察点判 PASS / FAIL；需要人眼、Windows 桌面或 macOS 主机的场次一律标「未判」，不写 PASS。

## 结果总览

| 场次 | 内容 | 判决 |
|---|---|---|
| U1 | 启动后静默检查、不弹窗、不自动下载 | **PASS** |
| U2 | 手动检查：状态文字与按钮禁用态、无更新文案、无下载进度 | **FAIL**（`up-to-date` 后「检查更新」永久禁用，违反 design §2；其余观察项通过） |
| U3 | 更新源不可达：网络文案、应用可用、可重试 | **PASS** |
| U4 | 确认后才下载、进度单调、下载完成出现「重启并安装」 | **PASS** |
| U5 | 点「重启并安装」→ 原生二次确认对话框 | **未判**（原生对话框，需人眼/桌面；不判 PASS） |
| U6 | 更新重启后：版本 0.1.1、`runtime/0.1.1`、`--smoke` 200/200 | **PASS** |
| U7 | portable / zip / deb 形态显示不支持且不发请求 | **PASS（有范围）**：deb、未打包、portable（env 模拟）通过；zip 为 Windows 专有分支，未覆盖 |
| U8 | Windows 首次运行未签名安装包 SmartScreen 放行 | **未判**（需 Windows 桌面与人眼；不判 PASS） |
| U9 | macOS 降级通道：检查 → 下载 dmg → 打开安装包 | **未判**（无 macOS 主机；不判 PASS） |

## 逐场次证据

### U1 启动后静默检查（PASS）

- 操作：0.1.0 AppImage + 本地 feed（0.1.1），关闭首开引导后静置 13 秒（自动检查在窗口打开后 10 秒触发），再看「关于 mini-harness」。
- 实测（`uat/u1.json`）：
  - 13 秒后 `about-dialog` 未自动打开，`[role="dialog"]` 计数 0 → 不弹窗；
  - `发现新版本 0.1.1`、`当前版本 0.1.0`，按钮只有 `updater-download-update`（无 `updater-install`），无进度条；
  - feed 日志只有 `GET /latest-linux.yml 200 420`，没有任何安装包请求 → 未自动下载。
- 截图：[u1-available.png](app-auto-update/uat/u1-available.png)（可见「发现新版本 0.1.1」+「下载更新」，无进度）
- 判决：**PASS**。
- 备注：`updater-check` 在 `available` 状态下为禁用（见 U2 的问题 P1，属同一根因）。

### U2 手动检查（FAIL）

- 操作：0.1.0 AppImage + 本地 feed（`latest-linux.yml` 为 0.1.0，响应延时 3 秒），先让自动检查落在失败态，再点「检查更新」。
- 实测（`uat/u2.json`）：
  - 检查中：`正在检查更新…`、`checkDisabled=true`、无进度条、无安装按钮 → 符合；
  - 完成后：`已是最新版本`、无进度 → 文案符合；
  - **完成后 `checkDisabled=true` 依旧禁用** → 不符合。
- 截图：[u2-checking.png](app-auto-update/uat/u2-checking.png)、[u2-up-to-date.png](app-auto-update/uat/u2-up-to-date.png)（「检查更新」为灰色不可点）。
- 判决：**FAIL**。
- 违反的规格：`openspec/changes/app-auto-update/design.md` §2「`up-to-date` 与 `unsupported` 都允许再点『检查更新』；`checking` / `downloading` / `installing` 期间按钮禁用」。
- 根因（代码定位）：
  - `desktop/src/updater.mjs` `check()` 在发起检查时把 `canCheck` 置 `false`（自动通道第 222 行）；
  - `onAvailable`（第 102 行）与 `onNotAvailable`（第 106 行）都没有把它复位，只有 `onError`（第 132 行）与 macOS 降级通道的 `up-to-date`（第 163 行）复位；
  - `shell/src/components/UpdatePanel.tsx` 第 101 行 `disabled={!canCheck || busy}` → 按钮永久禁用。
- 影响：启动 10 秒的自动检查一旦成功（无更新），用户再也无法手动重查，只能重启应用；发现新版本后同样无法重查（次要）。
- 复现：0.1.0 AppImage + 任意可达 feed（版本 ≤ 当前）→ 打开「关于 mini-harness」→ 等自动检查结束或手动点一次 → 观察「检查更新」保持禁用。

#### U2 复验（0.1.2 修复后，2026-12-17）

- 修复位置：`desktop/src/updater.mjs` —— `onAvailable` 的两个出口（有新版本 / feed 版本不高于当前）与
  `onNotAvailable` 都置 `canCheck: true`（提交 `11d506f`）。
- 机器判据（PASS）：`cd desktop && node --test test/updater.test.mjs` 15/15 通过，其中新增
  「自动通道 up-to-date 后『检查更新』复位（UAT U2）」：同一进程连点两次都真的发出请求，
  第二次仍落 `up-to-date` 且 `canCheck=true`；`available` 用例也补了同一条断言。
- UI 复验（未完成，**不判 PASS**）：本沙箱用 0.1.2 的 AppImage 重跑本场次时，壳停在令牌闸门/空页
  （`APPIMAGE_EXTRACT_AND_RUN=1` + 全新 `--user-data-dir` 下 `[data-testid="profile-menu"]` 一直不出现），
  拿不到可复核的 DOM。按 2026-12-17 起的发布纪律，这一步并入 0.1.2 prerelease 的 UAT 轮次：
  在同一份产物上重跑 U2，脚本与 feed 都在本目录 `uat/tools/`。

### U3 更新源不可达（PASS）

- 操作：`MINIHNS_UPDATE_URL=http://127.0.0.1:8199`（无监听），打开关于弹窗后点「检查更新」，关闭弹窗后再次打开并重试。
- 实测（`uat/u3.json`）：
  - `检查更新失败：网络不可达`，`checkDisabled=false`（可重试），无安装按钮；
  - 关闭弹窗后侧栏 `profile-menu` 仍在、无残留弹窗 → 应用其它功能正常；
  - 重试后仍给出同一失败文案（连接被拒是即时的，未采到 `checking` 瞬间）。
- 截图：[u3-network-error.png](app-auto-update/uat/u3-network-error.png)
- 判决：**PASS**。

### U4 确认后下载与进度（PASS）

- 操作：0.1.0 AppImage + 本地 feed 0.1.1（为让进度可观测，feed 关闭 Range 支持并按 1 MiB / 25 ms 限速），先读「下载前」状态，再点「下载更新」，页面侧每 50 ms 采样状态与进度。
- 实测（`uat/u4.json`）：
  - 下载前：`发现新版本 0.1.1`，只有「下载更新」，无进度；feed 日志此前只有 `GET /latest-linux.yml` → 未点不下载；
  - 下载中：152 个百分比采样，单调不减，出现 `0 / 28 / 55 / 83 / 100`；
  - 下载完成：`新版本 0.1.1 已下载，重启后安装`，按钮 `重启并安装`（`updater-install`）出现。
- 截图：[u4-available.png](app-auto-update/uat/u4-available.png)、[u4-downloading.png](app-auto-update/uat/u4-downloading.png)、[u4-downloaded.png](app-auto-update/uat/u4-downloaded.png)
- feed 原文：[feed-u4.log](app-auto-update/uat/feed-u4.log)
- 判决：**PASS**。
- 备注：本轮 feed 故意不支持 Range（限速以放大进度），所以日志是两次整包 GET（探测 + 全量）；真实 Range/差分链路由 `real-endpoint.md` §2 的真机差分（0.758%）覆盖，二者不互相替代。

### U5 原生二次确认对话框（未判）

- 点「重启并安装」会走 `main.mjs` 的 `updater:install` IPC，弹 `dialog.showMessageBox`（「正在运行的任务会被中断」）。原生对话框无法用 CDP 点击，本轮不判。
- 需要：Windows/Linux 桌面人眼确认文案与「取消不退出、确认后重启」。
- 判决：**未判**（不写 PASS）。

### U6 更新重启后的状态（PASS）

- 操作：运行更新后的 0.1.1 AppImage（进程内 `app.getVersion()=0.1.1`），打开关于弹窗；并单独跑 `--smoke`。
- 实测：
  - `uat/u6.json`：`当前版本 0.1.1`、状态 `尚未检查更新`；
  - `~/.config/mini-harness-desktop/runtime/0.1.1` 存在；
  - `uat/u6-smoke.log`：`smoke: version=0.1.1`、`index=200 health=200`、`smoke: PASS`。
- 截图：[u6-updated.png](app-auto-update/uat/u6-updated.png)
- 判决：**PASS**。
- 备注：「退出 → 安装器重启」这一步本轮改由 E2E 同路径（`update-e2e` 模式）实测：`Install: isSilent: true, isForceRunAfter: true` 后新进程写出 `version=0.1.1`；桌面点对话框的那一步属 U5，未判。

### U7 不支持自动更新的形态（PASS，有范围）

| 形态 | 实测状态文案 | 检查按钮 | feed 请求 | 证据 |
|---|---|---|---|---|
| deb（release deb 解包树，`resources/package-type=deb`） | `当前版本（deb）不支持自动更新，请手动下载` | 禁用 | 0（日志只有启动行） | [u7.json](app-auto-update/uat/u7.json)、[feed-u7.log](app-auto-update/uat/feed-u7.log) |
| 未打包/解压运行（AppImage 解包后的 `AppRun`，无 `APPIMAGE`） | `当前版本（开发模式/解压运行）不支持自动更新，请手动下载` | 禁用 | 0 | [u7b.json](app-auto-update/uat/u7b.json)、[feed-u7b.log](app-auto-update/uat/feed-u7b.log) |
| portable（`PORTABLE_EXECUTABLE_DIR` env 模拟，非真实 portable exe） | `当前版本（便携版）不支持自动更新，请手动下载` | 禁用 | 0 | [u7c.json](app-auto-update/uat/u7c.json)、[feed-u7c.log](app-auto-update/uat/feed-u7c.log) |

- 三种形态点「检查更新」（含强制 `click()`）后状态文案不变，均出现「手动下载」外链：[u7-unsupported.png](app-auto-update/uat/u7-unsupported.png)。
- 未覆盖：**zip 解压版**（`resources/install-channel=zip` 只在 `process.platform === 'win32'` 分支读取，需要 Windows）；portable 的 env 模拟不等于真实 portable exe 的启动环境。
- 判决：**PASS（deb / 未打包 / portable 模拟）**；zip 未覆盖。

### U8 / U9（未判）

- U8：未签名 NSIS 首次运行的 SmartScreen 放行、per-user 无 UAC，需 Windows 桌面与人眼。
- U9：macOS 降级通道（下载 dmg → 打开 → 拖进「应用程序」、Gatekeeper 放行），需 macOS 主机。
- 判决：**未判**。

## 本轮发现的问题

### P1「检查更新」在成功检查后永久禁用（U2 FAIL）

- 现象：自动或手动检查成功（`up-to-date`）后，「检查更新」按钮保持禁用；只有 `error` 态能再点。`available` 态同样为禁用（U1 截图可见）。
- 规格：design §2 要求 `up-to-date` / `unsupported` 允许再点。
- 定位：`desktop/src/updater.mjs` 第 102 / 106 行的事件处理未复位 `canCheck`（`check()` 在第 222 行置 false）；`UpdatePanel.tsx` 第 101 行据此禁用。
- 证据：`uat/u2.json`、`uat/u2-up-to-date.png`、`uat/u1.json`。
- 建议（不在本 UAT 内改代码）：在 `onAvailable` / `onNotAvailable` 里补 `canCheck: true`，并补一条单测断言「up-to-date 后 `canCheck===true`」。

## Attention（未覆盖项与风险，不得写成通过）

- U5（原生对话框）、U8（SmartScreen / UAC）、U9（macOS 降级）未判，需人眼/对应平台桌面。
- U7 的 zip 形态未覆盖（Windows 专有分支）；deb 为 release deb 的解包树运行，不是 `dpkg -i` 安装后的形态。
- 0.1.1 为本地构建（非发布资产）；「真实更高版本 release → 发现 → 下载 → 安装」仍未跑，与 `real-endpoint.md` 的标注一致。
- 沙箱稳定性观察：0.1.1 的 `--smoke` 在前台运行时多次（3 次）卡在 `start.sh` 的 120 s supervisor 超时，同一包随后在后台运行 `smoke: PASS`；`start.sh` 属基线代码、不在本 change 内，本轮不作为判决依据，但记录为环境/稳定性风险。
- U4 的进度观测依赖「无 Range + 限速」的 feed；真实差分链路以 `real-endpoint.md` 为准。

## 复现方法

```bash
# 1) 清场（只杀本机 UAT 残留）
sh docs/verification/app-auto-update/uat/tools/clean.sh

# 2) 起本地 feed（0.1.1；U4 用 --no-range --slice=1048576 --slice-delay=25 放大进度）
node docs/verification/app-auto-update/uat/tools/devfeed.mjs <feed 目录> 8126 [--delay=3000] [--no-range]

# 3) 起壳（0.1.0 AppImage；debug 端口避开宿主 Chrome 占用的 9222）
DISPLAY=:99 MINIHNS_NO_SANDBOX=1 APPIMAGE_EXTRACT_AND_RUN=1 \
APPIMAGE=<0.1.0.AppImage> MINIHNS_UPDATE_URL=http://127.0.0.1:8126 \
  setsid <0.1.0.AppImage> --remote-debugging-port=9404 --user-data-dir=/tmp/uat/ud --no-sandbox --disable-gpu &

# 4) 跑场次（u1/u2/u3/u4/u6/u7/u7b）
UAT_DEBUG_PORT=9404 node docs/verification/app-auto-update/uat/tools/uat.mjs u4
```

**证据索引**：`uat/u{1,2,3,4,6,7,7b,7c}.json`（每步时间、DOM 读数、截图路径）、`uat/*.png`、`uat/feed-u*.log`、`uat/u6-smoke.log`；驱动脚本在 `uat/tools/`（仅验收用，不被产品引用）。
