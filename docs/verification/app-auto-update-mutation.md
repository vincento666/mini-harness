# app-auto-update 变异测试一轮

**日期**：2026-12-17（交互收敛后重跑）· **工具**：`cd desktop && npm test`（node:test）· **基线**：48 tests / 47 pass / 1 skip / 0 fail

改坏一处实现 → 跑全量 desktop 单测 → 记录哪些测试变红 → 还原后确认回到基线（还原用运行前 `cp` 的副本，未用 `git checkout`，避免误伤未提交改动）。

| # | 变异 / 改法 | 变红的测试 | 结论 |
|---|---|---|---|
| M1 | `updater-core.mjs`：`compareVersions` 只比较主次版本（循环 `3` → `2`） | `版本比较按 semver`、`检查到更高版本`、`安装：先停服务`、`停服务失败`、`macOS 降级通道` | 杀死 |
| M2 | `updater.mjs`：`install()` 先 `quitAndInstall` 再 `await beforeInstall()` | `安装：先停服务再 quitAndInstall(true, true)`、`停服务失败则放弃安装` | 杀死 |
| M3 | `manual-update.mjs`：sha512 校验条件改成 `if (false && ...)` | `downloadFile 校验失败删掉半成品并给 ERR_UPDATER_CHECKSUM` | 杀死 |
| M4 | `build-feed.mjs`：AppImage 不读尾部 blockMapSize（`blockMapSize: external`） | `buildFeeds 为 AppImage 从尾部 4 字节取 blockMapSize` | 杀死 |
| M5 | `build-feed.mjs`：去掉「只收当前版本」过滤（`const current = names`） | `buildFeeds 只收当前版本的产物，旧版本残留不进 feed` | 杀死 |
| M6 | `updater.mjs`：`download()` 去掉 `state.phase !== 'available'` 守卫 | `没有可用版本时 download 不发请求` | 杀死 |
| M7 | `updater.mjs`：`autoDownload = true`（检查完直接下载） | `autoDownload / autoInstallOnAppQuit 恒为 false` | 杀死 |
| M8 | `updater.mjs`：`quitAndInstall(true, true)` → `(false, true)`（NSIS 交互安装） | `安装：先停服务再 quitAndInstall(true, true)` | 杀死 |

- **dud mutant 排除**：没有用「改注释 / 改日志文案」这类不改变可观察行为的改法；M7 改的是 `autoDownload` 赋值，可由假 autoUpdater 的属性直接观察。
- **存活变异**：0。
- **还原确认**：还原后 `npm test` 回到 48 / 47 pass / 0 fail（`git status` 只含本轮预期改动）。
- **本轮新捕获的缺口**：feed 过滤（M5）与 `download()` 守卫（M6）是上一轮没有的判据；它们分别对应「本地残留旧包导致 404」与「无可用版本仍发下载请求」两个真实坏法。
- **未覆盖**：真机差分与 NSIS 更新只能由 E2E/CI 证；单测覆盖的是「状态与顺序」而不是传输层。
