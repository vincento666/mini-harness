- **跨 provider 未验**：只跑过 DeepSeek 兼容端点；OpenAI / Anthropic 等其它 provider 的流式与错误码未逐个验。
- **旧数据迁移未验**：0.1.x 之间会话目录从 `~/.config/mini-harness-desktop/runtime/<version>` 改到 `~/.mini-harness`，
  老版本留下的会话/设置没有自动迁移脚本，需要用户手动搬。
- **产物未签名未公证**：Windows 会弹 SmartScreen，macOS 首次打开会提示「无法验证开发者」（已不是「已损坏」），
  需到系统设置里放行一次。
- **portable exe 与 zip 不参与自动更新**：只有 NSIS 安装器、dmg/zip（macOS 手动覆盖）、AppImage、deb 走更新通道；
  portable 与 zip 是「下载即用」，不检查更新。
- **macOS 更新是降级通道**：只提示有新版并下载 dmg，安装由用户拖进「应用程序」，`quitAndInstall` 不调用。
- **`gates` 的 Windows 腿**：历史上红在既有 seam ⑥ 用例（`test_cli_chat` 计时、`test_cli_host_artifacts` 的 CRLF），
  与出包和本版改动无关，未为发版放宽门禁。
- **prerelease 不参与自动更新**：`releases/latest` 才喂客户端；prerelease 需要 UAT 通过后 promote。
