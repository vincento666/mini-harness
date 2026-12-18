- **跨 provider 未验**：只跑过 DeepSeek 兼容端点；OpenAI / Anthropic 等其它 provider 的流式与错误码未逐个验。
- **旧数据迁移未验**：0.1.x 之间会话目录从 `~/.config/mini-harness-desktop/runtime/<version>` 改到 `~/.mini-harness`，
  老版本留下的会话/设置没有自动迁移脚本，需要用户手动搬。
- **nightly 的 Windows 产物未签名**：SignPath 只签 RC / stable 通道；nightly 仍是未签名包，SmartScreen 会提示
  「未知发布者」。签名后的 RC/stable 在 UAC 与文件属性里显示的发布者是 **SignPath Foundation**，不是 mini-harness 项目名。
- **生产签名未端到端验证**：Windows 的 SignPath 与 Linux 的 GPG 链路已接入，但仓库还没有对应 secrets，
  本轮只验证了「缺凭据 / 非 RC 通道时明确标注未签名」与单测；签名成功的分支见 `docs/release/signing.md` 的验证步骤。
  Linux 的 `checksums.txt.asc` 只供人工校验，electron-updater 不校验它；AppImage 的 blockmap 内嵌在文件尾部，无旁挂文件。
- **macOS 未签名未公证**：首次打开会提示「无法验证开发者」（已不是「已损坏」），需到系统设置里放行一次；
  Developer ID 与 notarytool 留待下一轮。
- **portable exe 与 zip 不参与自动更新**：只有 NSIS 安装器、dmg/zip（macOS 手动覆盖）、AppImage、deb 走更新通道；
  portable 与 zip 是「下载即用」，不检查更新。
- **macOS 更新是降级通道**：只提示有新版并下载 dmg，安装由用户拖进「应用程序」，`quitAndInstall` 不调用。
- **`gates` 的 Windows 腿**：历史上红在既有 seam ⑥ 用例（`test_cli_chat` 计时、`test_cli_host_artifacts` 的 CRLF），
  与出包和本版改动无关，未为发版放宽门禁。
- **prerelease 不参与自动更新**：`releases/latest` 才喂客户端；prerelease 需要 UAT 通过后 promote。
