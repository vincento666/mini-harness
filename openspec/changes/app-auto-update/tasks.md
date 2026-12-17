# Tasks

## C1 构建与发布层

- [x] 1.1 `desktop/package.json`：`electron-updater@^6.8.9` 进 `dependencies`（ESM 从默认导出取 `autoUpdater`）；`scripts/version.mjs` 同步 `pyproject.toml`、`src/mini_harness/__init__.py`、`desktop/package.json` 三处版本，先红（改一处后校验失败）→ 转绿
- [x] 1.2 `electron-builder.config.cjs`：`publish: github`（正式 release、channel latest）、`nsis.differentialPackage: true`、`perMachine: false` / `allowElevation: false`、Windows 三产物（setup / portable / zip，zip 单独构建写 `install-channel`）、签名条件分支与产物名；Linux 构建后 `latest-linux.yml` 存在且 AppImage 带 `blockMapSize`，先红（无 yml）→ 转绿
- [x] 1.3 `desktop/scripts/build-feed.mjs`：按 electron-builder 格式生成 `latest*.yml`（`--publish never` 下不自动写），AppImage 从尾部 4 字节取 `blockMapSize`，mac 只取 `-mac-` 的 zip/dmg；单测覆盖三种 yml 与「Windows zip 不生成假 mac feed」，先红 → 转绿
- [x] 1.4 `.github/workflows/desktop-package.yml`：上传 `latest*.yml` / `*.blockmap`；身份 tag 改 `nightly-<日期>-<短SHA>` 且 `target_commitish=${GITHUB_SHA}`；改发**正式 release**（`--latest`、非 prerelease）并让 `latest*.yml` 与之同 release；新增 `update-e2e` job（Linux + Windows 真跑 0.1.0→0.1.1）

## C2 客户端与 UI

- [x] 2.1 `desktop/src/updater-core.mjs`：`compareVersions` / `parseLatestYml` / `classifyUpdateError` / `feedFileName`；单测先红 → 转绿（prerelease、缺字段、大小写 sha512、404 分类）
- [x] 2.2 `desktop/src/updater.mjs`：状态机 + 自动检查延迟 + `download()` + `install({ beforeInstall })`；单测用假 autoUpdater 覆盖 available 不自动下载、确认后下载、校验失败、不支持形态不发请求、`quitAndInstall(true, true)`
- [x] 2.3 `desktop/src/main.mjs` + `preload.cjs`：形态判定（portable/zip/deb/未打包）、GitHub latest feed 回退、`MINIHNS_UPDATE_URL`、IPC（state/check/download/install）、安装前停服务与第二次确认对话框、`before-quit` 时序；`--check-update` 与更新 E2E 模式
- [x] 2.4 `desktop/src/manual-update.mjs` + `updater.mjs` 的 `manual` 分支：macOS 读 `latest-mac.yml`、确认后下载 dmg、sha512 校验、打开安装包；单测覆盖校验失败删包、feed 不可达、未配置更新源不发请求
- [x] 2.5 `shell/src/runtime/updater.ts` + `components/UpdatePanel.tsx`：关于弹窗里的版本、检查按钮、`available` 时的「下载更新」、进度、错误、重启安装/打开安装包；vitest 覆盖无桥隐藏、进度文案、download/install 转发、macOS「打开安装包」文案
- [x] 2.6 `tsc --noEmit`、`vitest run`、start E2E、主 E2E 回归
- [x] 2.7 按 DSH 官方交互收敛：`autoDownload = false`、`autoInstallOnAppQuit = false`、两次用户确认、`quitAndInstall(true, true)`；单测与 UI 同步改红转绿

## C3 macOS 签名公证

- [x] 3.1 `electron-builder.config.cjs`：五个 secrets 齐全才启用 `identity` / `hardenedRuntime` / `notarize` / entitlements；缺任一项回退未签名并打印缺项
- [x] 3.2 `desktop/scripts/entitlements.mac.plist` + `scripts/portable/build.sh` 的签名身份透传（`MINIHNS_MAC_SIGN_IDENTITY`），嵌套 runtime 同身份签名
- [x] 3.3 `docs/verification/app-auto-update/` 记录所需 secrets 与未配置时的「降级、未签名/未公证、自动安装未验证」标注（与 Windows/Linux 分开写）
- [x] 3.4 Windows Authenticode 钩子：`WIN_CSC_LINK`（PFX，优先）/ `CSC_LINK` + `WIN_CSC_KEY_PASSWORD` / `CSC_KEY_PASSWORD`；齐全时产物名去掉 `-unsigned`，workflow 用 `Get-AuthenticodeSignature` 断言 `Valid`；缺失时未签名但构建与验证不阻断

## 收尾（change 末尾固定）

- [x] 5.1 真实端点验收：本地静态 feed 的 Linux AppImage 0.1.0→0.1.1（差分 0.758%）；Windows NSIS 更新一次（CI run 49971682406，版本与 runtime 都切到 0.1.1）；真实 GitHub feed 的 `--check-update` 通过；证据在 `docs/verification/app-auto-update/real-endpoint.md`
- [ ] 5.2 UAT 验收：独立代理跑与独立判决（`docs/verification/app-auto-update-uat.md`），实现者不判决
- [x] 5.3 变异测试一轮（`docs/verification/app-auto-update-mutation.md`）
- [x] 5.4 Learning Gate：并入 `docs/lessons.md` 的 L-192（可执行：feed 只收当前版本，执行器 `desktop/test/build-feed.test.mjs`），未新增条目、未超收件箱上限
- [x] 5.5 发布通道收口：`publish` 依赖 `update-e2e`（E2E 红不发 latest）；分支构建只发 prerelease，只有 main/tag/手动指定才发 `--latest`（ADR-0069）
