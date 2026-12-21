---
status: accepted
---

# 0069 桌面更新源改用 GitHub 正式 release，应用内更新随桌面壳交付

## Status

accepted（2026-12-17，人裁：自动更新不再留作后续独立一步，更新源由 `generic` 静态目录改为 GitHub 正式 release）

## Context

ADR-0068 定桌面分发时把更新源写成 `generic` provider 的静态目录，`publish: null`，并把自动更新留作「后续独立一步」。`change/app-auto-update` 按 P5 的新目标把应用内自动更新纳入本次交付，需要一个匿名可读、与产物同源、无需自建托管的更新源。

## Decision

桌面更新源 SHALL 用本仓库的 GitHub 正式 release（`provider: github`、`channel: latest`、`releaseType: release`），`latest*.yml` 与安装包同 release 上传；`change/**` 等分支构建 SHALL 只发 prerelease，只有 `main` / tag / 手动指定才发 `--latest`，避免 `releases/latest` 指针被分支构建挪走。ADR-0068 的其余结论（Electron 壳、三端产物、签名与公证暂缓）不变。

## Consequences

- 正面：更新 feed 与产物同源、匿名可下载、无需自建托管；`releases/latest` 跳过 prerelease，客户端 `allowPrerelease` 保持 `false`。
- 负面：绑定 GitHub release 语义（latest 按创建时间而非版本号移动，靠客户端 semver 复核兜底）；内测期更新可用性依赖 GitHub。
- 可回退性：改回 `generic` 只需换 `publish` 坐标并把 `latest*.yml` 放到静态目录，客户端 `MINIHNS_UPDATE_URL` 已可运行时覆盖。
