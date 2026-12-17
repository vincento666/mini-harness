# app-auto-update 变异测试一轮

**日期**：2026-12-17 · **工具**：`cd desktop && npm test`（node:test）· **基线**：48 tests / 47 pass / 1 skip / 0 fail

改坏一处实现 → 跑全量 desktop 单测 → 记录哪些测试变红 → 还原后确认回到基线（还原用运行前 `cp` 的副本，未用 `git checkout`，避免误伤未提交改动）。

| # | 变异 / 改法 | 变红的测试 | 结论 |
|---|---|---|---|
| M1 | `updater-core.mjs`：`compareVersions` 只比较主次版本（循环 `3` → `2`） | `版本比较按 semver`、`检查到更高版本 → available`、`macOS 降级通道` | 杀死 |
| M2 | `updater.mjs`：`install()` 先 `quitAndInstall` 再 `await beforeInstall()` | `安装：先停服务再 quitAndInstall(false, true)`、`停服务失败则放弃安装` | 杀死 |
| M3 | `manual-update.mjs`：sha512 校验条件改成 `if (false && ...)` | `downloadFile 校验失败删掉半成品并给 ERR_UPDATER_CHECKSUM` | 杀死 |
| M4 | `build-feed.mjs`：AppImage 不读尾部 blockMapSize（`blockMapSize: external`） | `buildFeeds 为 AppImage 从尾部 4 字节取 blockMapSize` | 杀死 |

- **dud mutant 排除**：没有用「改注释 / 改日志文案」这类不改变可观察行为的改法。
- **存活变异**：0。
- **还原确认**：还原后 `npm test` 回到 48 / 47 pass / 0 fail（`git status` 只含本轮预期改动）。
- **未覆盖**：真机差分与 NSIS 更新只能由 E2E/CI 证；单测覆盖的是「状态与顺序」而不是传输层。
