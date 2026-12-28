---
status: partially superseded by ADR-0069（更新源与更新时机：`generic` + `publish` 为 null + 「自动更新后续独立一步」→ GitHub 正式 release + 应用内自动更新；签名与公证仍按本 ADR 暂缓）
---

# 0068 桌面分发走 Electron 壳，先出无签名 NSIS / DMG / AppImage

## Status

accepted（2026-12-16 人裁：按 Electron 路线走，先出三端**未签名**内测包；签名与公证暂缓，等内测包用起来再谈证书）

## 当前阶段：未签名内测

- 三端产物：Windows NSIS 安装器 + portable 单文件 exe、macOS arm64 dmg + zip、Linux AppImage + deb；产物名固定带 `-unsigned`，`publish: null`，壳与打包脚本都不查找任何证书。
- macOS 用 **不签名**（electron-builder `identity: null`、`notarize: false`）：不依赖证书；包内 Python 运行时由 `scripts/portable/build.sh` 逐文件 ad-hoc 签名，保证 arm64 二进制可执行。它与正式签名不是一回事，Gatekeeper 仍会拦首次打开。
- 后续门槛（按顺序）：① Apple Developer Program + Developer ID 公证凭据；② Windows 代码签名证书或云签名服务；③ 自动更新源（`generic` provider 的静态目录）与 stable/develop/nightly 三通道；④ 图标、托盘、深链等系统集成。四项都不属于「能不能打包」，不在本阶段内。

## Context

宿主已经是「本地 HTTP 服务 + 静态前端壳」的两进程形态（`minihns host` 数据面、`minihns web` 控制面，ADR-0061），所以桌面分发只需要一个窗口与进程监督，不需要把内核编进 GUI。对照一手资料：DSH 的桌面层是 Electron 44.11.5 + electron-builder 26.17.0 + electron-updater 6.8.9，Windows 只出 NSIS（`oneClick: false`、`perMachine: false`）、macOS 出 dmg + zip、Linux 出 AppImage，更新走 `generic` provider（详见 `docs/verification/desktop-distribution-spike.md` §1）。另一条路线 Tauri 2 体积小，但要引入 Rust 工具链，且 Linux 侧依赖 WebKitGTK、三端 WebView 行为不一致；解压即用（现有 tar.gz/zip）零新增成本，但没有安装、系统集成与自动更新。

## Decision

选 **Electron 壳**（electron-builder）作为唯一桌面分发形态：Windows 出 **NSIS 安装器**（per-user、非一键、可改目录、不申请管理员）与 **portable exe**（下载即用，与自动更新互斥），macOS 出 **dmg + zip**（zip 是 electron-updater 的更新载荷），Linux 出 **AppImage + deb**；自动更新用 electron-updater 的 `generic` provider，托管在可匿名 GET 的发布源上。**签名与公证先不做**：未签名产物名固定带 `unsigned` 后缀、`publish: null`，签名与更新通道作为后续独立一步启用（ADR 不合并两件事）。

## Considered Options

- **Tauri 2 壳**：安装包小（inferred：Electron 的 1/5 左右），但 Rust + 平台 WebView 依赖使 CI 与本地开发各多一套工具链，Linux 还要处理 WebKitGTK 版本分布；与本仓库「Python 内核 + 静态壳」的分工相比，收益只在体积，否。
- **维持解压即用，只补安装器**：零新增运行时，但 macOS Gatekeeper 与 Windows SmartScreen 对「下载的压缩包 + 启动脚本」摩擦最大，且没有自动更新通道；作为企业内网/CI 场景的旁路保留，不作为 App 分发主形态。
- **Windows 安装器 + portable exe 双出**：portable 与 electron-updater 互斥（更新要写安装目录），产物、测试面与支持面都翻倍；DSH 也只出 NSIS。内测期按本次要求额外产出 portable exe，开启自动更新时该形态关闭。
- **MSI**：DSH 不用；WiX 是另一套工具链，没有收益。

## Consequences

- 正面：壳只做窗口 + 监督两个子进程，内核与协议零改动；与 DSH 同形，排障资料可复用；自动更新、托盘、深链都在既有生态里。
- 负面：安装包体积含 Electron（**inferred**：Windows x64 约 90–120 MB，未实测）；需要 Node 构建链与 Windows/macOS 两台 CI runner；macOS 打包必须在 macOS 上做。
- 未签名分发不是终态：Windows 会触发 SmartScreen、升级校验拿不到发布者签名，macOS 会拦 Gatekeeper；**签名/公证是账号与费用卡点**（Apple Developer Program、Windows 代码签名证书或云签名服务），不是工程决策。
- 可回退性：不合并本 spike 即回到解压即用；已发布的 NSIS 安装器卸载走系统标准卸载项，不写系统级注册表（per-user）。
