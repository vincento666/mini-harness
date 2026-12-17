# 验证契约：app-auto-update

**日期**：2026-12-17。人审的这一页；通过后进入 apply。

## 目标

桌面壳能自己发现新版本、后台下载、重启完成安装；三端都能出包，未签名时如实标注。

## 可观察行为

1. 关于弹窗里「检查更新」给出版本状态与进度（desktop 单测 + shell vitest）
2. Linux AppImage 从 0.1.0 升到 0.1.1 后 `app.getVersion() === "0.1.1"`、`userData/runtime/0.1.1` 存在、`--smoke` index/health 200（真机）
3. Windows NSIS 从 0.1.0 升到 0.1.1 一次（CI）
4. 每个安装包与 `latest*.yml` / `*.blockmap` 有文件名、字节数、sha256（CI annotation + 证据）
5. macOS 走降级通道（下载 dmg、人工覆盖），未配置 secrets 时产物标「降级、未签名/未公证、自动安装未验证」，不与 Windows/Linux 混写

## 判据（seam 映射 + 证据等级）

| 行为 | 判据 | 证据等级 |
|---|---|---|
| 1 | desktop：`npm test` 全绿，覆盖 `0.1.0 < 0.1.1`、`0.1.1-beta.1 < 0.1.1`、feed 缺 `version` 报错、404 归「更新源没有可用版本」、unsupported 时 `check()` 零请求；shell：`UpdatePanel` 断言「正在下载 55%」「更新包校验失败，已放弃安装」「重启并安装」调用 install | 跑到 |
| 2 | AppImage `--check-update` 输出 `feed=0.1.1 current=0.1.0 available=true`；更新后子进程写出 `{"version":"0.1.1",...}`；`ls ~/.config/mini-harness/runtime` 含 `0.1.1`；对更新后的 AppImage 再跑 `--smoke` 得 `smoke: index=200 health=200` | 真实应用复现 |
| 3 | CI `update-e2e (windows-latest)` job 绿，日志含安装 0.1.0 → 更新 → `version=0.1.1` | 真实应用复现 |
| 4 | `release/SHA256SUMS-*.txt` 与 annotation 覆盖 6 个安装包 + 3 个 `latest*.yml` + blockmap；证据文档逐行抄录 | 跑到 |
| 5 | CI macOS 日志无 codesign 调用；macOS 更新走「打开安装包」而非重启安装（单测断言 `quitAndInstall` 零调用）；证据写「降级、未签名/未公证、自动安装未验证」 | 跑到 |

## 坏法清单（变异种子）

1. 检查更新但 `autoDownload = false`，只提示不下载
2. 下载完不校验版本，回退/同版本也装
3. `install()` 先 `quitAndInstall` 再停服务（新进程抢端口）
4. 校验失败仍允许「重启并安装」
5. portable / deb 也去请求 feed 并尝试安装
6. 把 `latest*.yml` 的 `path` 抄成相对路径后发布到 feed tag（下载 404）
7. 版本只改 `desktop/package.json`，Python 侧仍是 0.1.0

## 不验什么

- Windows 代码签名与 SmartScreen（仍无证书）
- macOS 有证书路径（无证书，只验降级分支与配置钩子）
- 灰度、多通道、回滚、强制更新
- deb 的静默安装（明确不做）

## 待裁决

- 无。签名证书属用户提供的外部依赖，缺失时按「未验证」降级，不阻塞。
